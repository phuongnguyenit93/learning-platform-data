# Never Trust Old Authorization Results Indefinitely

## 1. Why Can Yesterday's Permit Decision Be Wrong Today?

**Complete mediation** is a secure design principle requiring that **every access to a resource or execution of a protected operation must be checked against active policies**. A prior `ALLOW` decision does not automatically grant permanent access for all future requests, data, or tasks.

Consider a learning platform: at 09:00, instructor A is assigned to grade class L, so the system allows A to view submissions. At 10:00, an administrator revokes the assignment because A moved classes. If the API remembers `can_read_class_L = true` from the morning login session and keeps using it for days, A can still read submissions even though the authorization relationship no longer exists. This is an example of **stale authorization**: an authorization decision has lost real-world validity yet continues to be accepted.

It is not only role changes. Permissions can change when:

- The subject's account is locked, they leave the organization, their contract ends, or their session is revoked.
- The resource changes owner, moves tenants, is marked `private`, or its sharing window expires.
- Workflow state changes: exam locked, grades published, transaction completed.
- Delegation is revoked, assignment group membership changes, or a project closes.
- Policies are updated, authentication requirements are raised, or sensitive actions begin requiring independent approval.
- Keys, tokens, certificates, or capabilities have new expiration/limits.
- Access context changes: a different action, different device/conditions, higher-risk session, or a request exceeding thresholds.

**Core principle:** an allow decision must be bound to **object, action, subject, context, and time/policy version**. Never take a once-correct result and treat it as timeless truth.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish identity authentication (`authentication`) from authorization checks (`authorization`), and understand why a non-expired token does not mean access permissions still hold.
2. Identify where `ALLOW` decisions are stored or reused: sessions, JWTs, caches, service meshes, API Gateways, workers, signed URLs, and queues.
3. Design **re-check conditions** and **limits on how long old permissions may still be used** without relying on unbounded caches.
4. Test race conditions, TOCTOU, owner/tenant changes, role revocations, retries, and asynchronous tasks.
5. Balance security, latency, availability, and operational cost without creating default-`ALLOW` paths on failure.

This is part of secure design: applying **least privilege**, **secure defaults**, **defense in depth**, trust boundaries, and fail-secure error handling to evaluate architectures **before deployment**.

## 2. Understanding Complete Mediation Properly: Check at Every Use

A sensitive operation is only safe when the system has sufficient evidence of permission **at the point where the resource is used**. Checking on a previous screen, at login time, or at another API is insufficient if the current request can reach the resource along an unchecked path.

A conceptual model:

```text
authorize(
    verified_subject,
    requested_action,
    resolved_resource,
    trusted_context,
    effective_policy
) -> ALLOW | DENY | INDETERMINATE

Side-effecting operations execute only when the available result is ALLOW,
and the decision remains valid within the defined time/context window.
```

**Complete mediation does not force every request to call a remote authorization server.** It requires that *every use is governed by a valid decision*. An implementation may use local checks, synchronized policies, short-lived capabilities, or tightly bounded caches. However, the design must explicitly state **when old results become invalid, how much revocation lag can exist, and what happens if verification fails**.

### 2.1. Authentication Does Not Replace Authorization

| Evidence | What does it answer? | What does it fail to prove? |
| --- | --- | --- |
| **Valid login session** | The subject completed authentication under session policy. | The subject may read every resource or retains all privileges from login time. |
| **JWT with valid signature, unexpired** | Claims were issued by a trusted party and the token is within its verified validity window. | Roles/groups have not been revoked, resource relationships still hold, or the subject is not locked if the system lacks additional checks. |
| **Cached `ALLOW` result** | At creation time, a specific combination of inputs/policy was permitted. | The decision remains valid after resource ownership change, policy update, or expiration. |
| **Unexpired signed URL** | The bearer of a valid capability can perform the action within the issued scope. | The person using the URL is still the original owner; the URL may not revoke immediately when user access is withdrawn. |
| **Queued job** | A message/task was created or sent to a worker at some point. | The task is still authorized or the records and content have not changed before execution. |

A common mistake is **“already checked at login.”** Login verifies the subject; resource permissions can change immediately afterward. For a document download endpoint, data must be checked against the **current user + action + document**, not merely when the session was created.

### 2.2. Three Questions That Must Be Defined in Design

- **Where to check?** A Policy Enforcement Point (PEP) must sit on every path producing side effects or returning data. It may call a Policy Decision Point (PDP) to evaluate rules.
- **Based on what?** Identity, roles, ownership relationships, tenant, resource state, policy version, lifetime, and context verified from authoritative sources.
- **When to re-check?** Per request, per operation, when context changes, before side effects, when a cached decision expires, and at critical points such as exports, permission edits, or long-running job execution.

## 3. Lifecycle of an Authorization Decision

```mermaid
flowchart LR
    C["Client / worker"]
    E["PEP: enforcement point"]
    P["PDP: policy evaluation"]
    D[("Roles / relations / resource state")]
    X["Access / operation"]
    K[("Bounded decision cache")]
    A["Audit / metrics"]

    C --> E
    E -->|"Request decision"| P
    P --> D
    P -->|"ALLOW/DENY + validity"| K
    K -->|"Only when still applicable"| E
    P -->|"Fresh decision"| E
    E -->|"Valid ALLOW"| X
    E -.-> A
```

The diagram depicts one option that may include caching. Not every system needs a separate PDP. When the PEP retrieves a cached decision, it must verify **subject/action/resource/context** bindings, validity window, policy/resource versions, and revocation signals if the architecture has such a mechanism.

A decision is the **outcome of a single evaluation under specific assumptions**, not permanent ownership. Even `DENY` can become stale when a new grant is issued. Caching `DENY` too long usually causes functional errors; caching `ALLOW` too long can cause **unauthorized access**.

### 3.1. Events That Invalidate Old Decisions

| Change | Initial condition | After change | Consequence if stale cache is still used |
| --- | --- | --- | --- |
| Instructor removed from class | Holds `grader_of(L)` relationship | Relationship deleted | Continues reading/editing grades without authority. |
| Document moved to tenant B | Document belongs to tenant A | New owner/tenant | Tenant A's old read access lingers. |
| Grading period ends | `status=OPEN` | `status=CLOSED` | Continues modifying grades after lock. |
| Data export policy changes | Role had export permission | Export requires new approval | Bulk data extraction violating new conditions. |
| Account suspended | Actor active | Actor `SUSPENDED` | Old token still works without status checks. |
| File share revoked | Share active | Owner revokes share | Link or cache allows continued access. |
| Resource version changes | Approval for payload v3 | Content modified to v4 | Worker executes unapproved content. |

These events differ in sensitivity. A public reporting screen may tolerate short-lived cached data, whereas changing payout bank accounts or admin permissions may require **fresh reconciliation against authoritative state prior to execution**.

## 4. Security Objective and Revocation Lag Bounds

**Never trusting caches indefinitely** does not mean instant revocation can be promised in every distributed system. Appropriate **revocation requirements** per permission type and actual measurement methods must be defined.

Example security objective:

> **OBJ-AUTHZ-01:** Every read or update of a submission must enforce authorization by subject, action, tenant, and active relationships. After revoking an instructor's permission, the system rejects new operations outside the approved revocation lag limit; sensitive actions such as publishing grades must check current conditions at write time.

Acceptance criteria may include:

- All read/edit/export paths call a PEP or enforce an equivalent valid decision.
- Every cached decision has a **clear scope and expiration**; never use non-expiring `ALLOW`.
- When roles, relationships, or policies change, evaluated invalidation/versioning or bounded maximum lifetimes exist.
- For sensitive operations, never rely on an unverified old result to trigger side effects.
- When the PDP, relationship store, or permission-sync mechanism fails, never create an `allow_on_error` path.
- Tests exist measuring **the time from confirmed revocation until all relevant access paths deny**.

### 4.1. Understanding “Instant Revocation” Accurately

If a self-contained token is issued with a 15-minute lifetime and services check only signature/expiry, roles inside the token typically remain active until the token expires **unless** additional checks exist (revocation lists, policy versions, introspection, sessions, etc.). Thus, one cannot simultaneously claim “revocation in seconds” and implement only `exp` checks with no other reference point.

For each permission type, state the **actual assurance level**:

| Operation type | Reference design direction | What must be verified |
| --- | --- | --- |
| Viewing public content | Long caching possible per publication and integrity policy | Whether content is genuinely authorized to be public. |
| Viewing personal data | Per-resource authorization; narrow-scope cache, appropriate lifetime and invalidation | After revocation, how long caches/user sessions can still read. |
| Modifying submission state | Verify actor, permissions, state, and version at write time | No race allowing edits after state locks. |
| Publishing grades / editing IAM policies | Fresh decision per action, approval, and authoritative data source | Effects occur only after current guards validate. |
| Batch export / long-running tasks | Check at creation and re-check before execution, with rules for mid-flight revocation | Whether running tasks are canceled, stopped at checkpoints, or allowed to finish. |
| Signed URLs / capabilities | Narrow scope, short lifetime; add revocation mechanism if required | Until when issued links remain usable. |

Specific durations must be decided by risk/software owners; no single TTL fits all.

## 5. Caching Authorization Results: Designing for Expiration

Caching reduces policy calls or relationship queries, but introduces the risk of **stale `ALLOW`**. The issue is not just TTL: *cache key*, storage location, invalidation, and permission-changing events all affect correctness.

### 5.1. Cache Keys Must Carry Sufficient Context

An insecure design:

```python
# FLAWED pseudocode: do not use for authorization.
def can_read(actor, document):
    key = f"authz:{actor.id}"
    if cache.contains(key):
        return cache.get(key)  # May ALLOW for every document!
    allowed = policy.evaluate(actor, "document:read", document)
    cache.put_forever(key, allowed)
    return allowed
```

Flawed in three ways: the cache key only considers the actor, the result never expires, and permission or resource changes are ignored.

A sufficiently contextual key *could* be:

```text
(subject_id,
 session_or_authority_version,
 tenant_id,
 action,
 resource_id,
 resource_authz_version,
 policy_version,
 relevant_context_fingerprint)
```

Not every application needs every field; what matters is that two requests share a decision only if **all conditions affecting the outcome are equivalent and still valid**. Conditions like execution time, sharing state, device, amount, or object relationships must be handled by appropriate policies rather than arbitrarily dropped from the cache key.

### 5.2. Strategies to Keep Caches Valid

| Strategy | How it operates | Points requiring caution |
| --- | --- | --- |
| **Bounded TTL** | Decisions expire automatically and must be recomputed | Revocation lag can approach remaining TTL; long TTLs do not fit sensitive permissions. |
| **Event-driven invalidation** | When role/share/resource changes, emit event deleting affected decisions | Events can be lost, delayed, duplicated, or out of order; sync-repair mechanism needed. |
| **Policy/resource version** | Cache valid only for the evaluated version | Versions must be fetched/synced reliably; stale versions defeat the control. |
| **Short-lived scoped decisions** | PDP returns specific lifetime and usage scope | Enforcement must bind to exact subject/action/resource without expanding scope. |
| **Do not cache high-risk decisions** | Re-evaluate before sensitive operations | Increases dependency/latency; design redundancy and fail securely. |
| **Controlled `DENY` caching** | Reduces load for frequently denied checks | Can block newly granted permissions briefly; distinguish grant lag from revocation lag. |

Short TTLs **can be combined** with event invalidation and versioning. Events serve as an optimization for fast revocation; **maximum TTL** can act as a lag bound in some models. However, if caches or PEPs ignore TTL on network loss, this guarantee breaks down.

### 5.3. Never “Extend Indefinitely” Simply Because Cache Is Accessed Frequently

A subtle bug: each time a cache entry is read, the system resets its TTL via *sliding expiration*. If the actor calls the API continuously, the `ALLOW` entry might **never expire**, even after underlying permissions are revoked.

For authorization results, maximum validity should be fixed from **evaluation or issuance** (or from time-limited permission data), never auto-renewed simply because it is used frequently. Renewal requires an **actual re-check**.

```text
decision_issued_at  = timestamp when permission was verified
decision_expires_at = maximum timestamp reuse is allowed

On every use:
  now < decision_expires_at ?
  subject/action/resource/context still match ?
  policy/version and revocation signals still valid ?
  Are there business conditions needing fresh check before side effect ?

If NOT satisfied -> re-evaluate or fail securely.
```

### 5.4. Distributed Caches and Multiple Instances

In multi-node deployments, one instance may receive a revocation event before another. Some nodes hold in-memory caches while others use Redis; Gateways and backends may also cache permissions in two places. Designs must **inventory all copies of decisions** and verify synchronization behavior.

When measuring, send requests across **multiple replicas, multiple regions, and all access paths** after a revocation event. A test calling only the node that just received invalidation does not prove the entire service stopped honoring old permissions.

## 6. JWTs, Sessions, Roles, and Tokens: Do Not Equate Auth Validity with Current Permissions

### 6.1. The “Roles Inside the Token” Problem

Suppose a JWT issued by an identity provider at 08:00 contains claim `role: "grader"` and expires at 16:00. At 09:00 an administrator revokes the `grader` role.

If the API only verifies signature, issuer, audience, and expiration, and permits `grade:update` solely based on the old claim, the user can keep grading until the token expires. **A cryptographically valid token** does not mean **the permissions reflected in the token remain valid under current decisions**.

Options depending on risk and infrastructure:

- Short-lived tokens combined with an explicit revocation policy; accept a **bounded lag window** when approved.
- Opaque/reference tokens with introspection/session checks when active revocation is required.
- Backend-verified session/role versions, incrementing version on permission changes.
- Separate token-based **authentication** from **object-level authorization** fetched from an authoritative source.
- Detect and revoke sessions/credentials during incidents while limiting actions by scope.

Some infrastructure offers near-real-time change-signal management, yet applications should not assume instant revocation is guaranteed merely because they connect to an IdP. Measure end-to-end paths accurately.

### 6.2. Session Cookies and Server-Side Role Caches

Server-side session state can be easier to revoke than self-contained tokens if every request checks the session store or has proper invalidation. Yet a cookie marked expired or a deleted session record **does not automatically guarantee** every instance, cache, and open WebSocket stops honoring permissions immediately.

Verify how logout, account lock, password reset, role change, and device revocation affect:

- New HTTP requests.
- Long-lived connections like WebSockets and gRPC streams.
- Background jobs initiated using authenticated identities.
- Issued URLs/capabilities for external resources.
- Tokens or sessions across multiple clients and regions.

### 6.3. Action-Level Security and Step-Up Authentication

A session sufficient for **viewing regular content** may be insufficient for **changing admin permissions, transferring funds, or deleting data**. Policies may require elevated authentication (step-up/MFA) when sensitive actions occur, even in an already logged-in session.

Step-up must be bound to **subject, action, time, and context**; evidence of “used MFA once several months ago” may not satisfy conditions for the current operation.

## 7. Resource Changes: Owner, Tenant, State, and Version

Policies may stay unchanged and users may keep their roles, yet the resource has changed state. That is why **resource context** must factor into decisions.

Example: a grader may edit submissions only while `grading_status == "OPEN"`. At check time, status is `OPEN`, but before writing, the department head closes the grading period. If code checked only when opening the screen and writes in a later request, grades can still be edited unlawfully.

### 7.1. Separate UI Display Checks from Data Write Checks

The UI can hide the edit button when a submission is locked to inform the user of its state. However, **the backend must re-check at execution time**. A custom HTTP client can still send update requests even when buttons are hidden or displayed data is stale.

```python
# Pseudocode: illustrates authorization and updates against current state.
def update_draft_grade(actor, grade_id, new_score, expected_version):
    actor = verify_identity(actor)

    with db.transaction() as tx:
        grade = tx.get_grade_for_update(grade_id)

        if grade is None:
            raise NotFound()
        if not policy.can_edit_grade(actor, grade):
            raise Forbidden()
        if grade.status != "OPEN" or grade.version != expected_version:
            raise Conflict("grade is no longer editable")

        tx.update_grade(
            id=grade.id,
            new_score=new_score,
            expected_version=grade.version,
        )
```

The example assumes appropriate database transactions/locking; real code must protect tenants, identity sources, all update paths, grader-specific permissions, and proper error handling. **Reading and checking within one request does not automatically eliminate TOCTOU** unless the checked state is bound to the write.

### 7.2. TOCTOU – Time of Check to Time of Use

**TOCTOU** is the window between when the system verifies conditions and when it uses the resource. If conditions can change between those two points, the old decision may no longer be valid.

```mermaid
sequenceDiagram
    participant A as Grader A
    participant API as Grade API
    participant DB as Database
    participant ADMIN as Class Admin

    A->>API: Update grade v5
    API->>DB: Read status=OPEN, owner/class
    DB-->>API: OPEN, v5
    ADMIN->>DB: Lock grading => CLOSED, v6
    API->>DB: Attempt write v5
    DB-->>API: Reject if version/status guard is atomic
    API-->>A: Conflict / denied
```

Common mitigations:

- **Conditional updates**: write only if `status`, `version`, tenant, or owner still match rules.
- **Appropriate transactions and locking**: ensure checked conditions cannot change before side effects inside the controlled database boundary.
- **Optimistic concurrency**: check `expected_version` or compare-and-swap; if version changed, retry with a fresh decision or reject.
- **Snapshot/approval binding**: bind approval to content snapshot, revision, and scope; never reuse old approvals for new payloads.
- **Idempotency and reconciliation**: when side effects occur in systems outside the transaction, provide duplicate-execution protection and result verification.

No single database transaction ensures atomicity across all APIs and external partners. For transactions with irreversible effects, explicitly define the **commit point** and the limits of revocation guarantees.

## 8. Asynchronous Tasks, Queues, Schedulers, and Retries

**Authorization at job creation time** does not guarantee a job remains permitted **at execution time**. Between the two points, the actor's access may be revoked, data may change owner, policies may change, or users may cancel the request.

Example grade-sheet export flow:

```mermaid
flowchart LR
    U["Instructor requests export"]
    API["API: check permission to create job"]
    JOB[("Job with subject, action, scope, revision")]
    Q[("Queue")]
    W["Export Worker: check current state + active policy"]
    DB[("Grade Store")]
    OUT[("Private export output")]

    U --> API --> JOB --> Q --> W
    W -->|"Only when permission still valid"| DB
    W --> OUT
```

A reference design:

1. **At creation:** verify the requester has permission to create the task, constrain tenant/resources, and record immutable scope in the job record.
2. **At receipt:** the worker verifies event origin, reloads the job from a trusted source, checks `ACTIVE` status, and never trusts self-asserted scope in the queue.
3. **Before side effects:** reconcile policies, resource state, lifetime, and corresponding permissions per established risk requirements.
4. **During long tasks:** use checkpoints/chunking and re-check rules when a job may run significantly long or permission changes affect in-progress data.
5. **When revoked/canceled:** mark the job, stop creating new batches, and handle temporary outputs per policy.
6. **On retry:** preserve idempotency, versions, and re-check if authorization conditions changed; never reuse an old `ALLOW` indefinitely.

### 8.1. Policy for Running Jobs Must Be Explicitly Defined

No single “auto-cancel everything” policy fits all cases. For example:

- For personal report-generation jobs with no external side effects yet, **remaining unexported chunks can be halted** upon permission revocation.
- For financial transactions already confirmed with a partner, revoking permission after the commit point may **not reverse the effect**; reconciliation/adjustment workflows are needed.
- For approval workflows, an approval may be treated as a decision bound to the approved **snapshot/version**, rather than an unconditional grant for any new payload.
- For emergency backup/recovery tasks, define executor privileges, lifetimes, and separate break-glass flows.

The requirement is to **state re-check points and what happens when permissions change**, rather than forcing a blanket rule ignoring business semantics.

### 8.2. Queue Events Do Not Carry Inherent Authority

An `ExecuteExport` message may contain `approved=true` or `requested_by=user123`. These are merely input data if unauthenticated and unverified in context. Workers should not rely solely on events to decide permissions. Check publisher identity/ACL, job records, scope, and current conditions.

Queues typically deliver messages at least once; **retries or duplicate events** must not keep old permissions alive forever or cause duplicate effects. Message delivery counts and side-effect counts should be measured separately.

## 9. Signed URLs, Capabilities, and Issued Sharing Grants

A **signed URL** or bearer capability is a bounded form of delegation: whoever holds a valid token can perform the action within the **issued scope and lifetime**. At issuance time, the system may check owner, tenant, and sharing permissions; afterward, storage may verify only signature/expiry without re-checking creator permissions.

Example: user A is permitted to read file F and receives a URL valid for 30 minutes. Five minutes later, the owner revokes A's access. If the URL remains valid and the storage backend lacks per-session/per-link revocation, A or someone given the URL can continue downloading the file **for the remaining validity window**.

This is **not necessarily an implementation bug** if the security model accepts time-bounded capabilities and shared behavior is clear. However, if requirements demand **near-immediate read revocation**, signatures and expirations alone are insufficient; additional verification mechanisms must be designed.

### 9.1. Options for Links/Capabilities

| Approach | Benefit | Limitation |
| --- | --- | --- |
| Short-lived, narrowly scoped signed URL | Easy distribution, limits exposure window | Not immediately revocable if recipient checks only `expiry`. |
| Download via auth-checking API proxy | Can re-evaluate per request | Increases load, latency, and bandwidth cost. |
| Per-object/per-version token or metadata check | Can bind permission to state version | Depends on download endpoint's verification and sync capabilities. |
| Revoke/rotate signing credentials in narrow scope | Invalidates links in that scope | Affects valid links sharing the key; blast radius must be assessed. |
| Define explicit bearer-sharing policy | Users understand sharing the link grants access | Unsuitable if data must stay bound to identity post-issuance. |

To limit leakage, do not log full signed URLs or tokens, avoid placing links in unnecessary intermediary URLs, and bound lifetimes to purpose. **Never promise “revoking access kills links immediately” without a mechanism that can actually enforce it.**

## 10. Fail Securely When Current Permissions Cannot Be Verified

A flawed fix for stale caches is: “If the policy server fails to respond, fall back to the latest `ALLOW` to avoid downtime.” That can turn an operational incident into an **unbounded window of unauthorized access**.

Handling principles:

- If a **decision still within its designed and accepted validity window** exists, the system may use it strictly within scope; never extend its lifetime automatically.
- If a decision has **expired or context has changed**, re-verify against a trusted source; if verification is impossible, the sensitive operation **must not execute**.
- If resource state cannot be read, do not assume `status == OPEN` is true.
- If permission records are missing or corrupted, never convert `UNKNOWN` into `ALLOW`.
- Errors must produce operational signals, timeouts, and recovery paths; never expose out-of-scope resources or secrets in error messages.

### 10.1. Fallback Policies Should Be Documented as a Table

| Event | Safe response | Response to avoid |
| --- | --- | --- |
| PDP timeout when editing admin permissions | Deny/mark temporarily unavailable, alert, and bounded retry | Using unverified old `ALLOW`. |
| Cannot retrieve whether submission is locked | Do not perform modification | Assuming `OPEN`. |
| Cached `ALLOW` expired while service offline | Re-evaluate or deny dependent feature | Extending cache indefinitely. |
| Policy update event lost | Bound validity via TTL/version or re-check; investigate | Continuing to trust cache unboundedly. |
| Token verified, but actor disabled at source | Apply designed revocation/session mechanism per revocation target | Looking only at `exp` despite early-revocation commitment. |
| Background job receives message with wrong version | Reject/reload job and re-evaluate | Executing payload directly from message. |

Fail securely does not mean halting **all functionality**. The system can continue serving public content or features not reliant on sensitive permissions, announce that other features are temporarily unavailable, and recover dependencies safely. Clearly separate **operation safety** from **service availability**.

## 11. Sample API Architecture: Checking Current Permissions Instead of Stale Booleans

A multi-tenant learning platform has `Grade API`, `Authorization Service`, `Grade Database`, and `Export Worker`. Compare two approaches.

### 11.1. Anti-Pattern: Storing `can_edit` in Session

```python
# FLAWED pseudocode: permissions computed at login and kept forever.
def login(user):
    session["can_edit_grades"] = user.has_role("grader")

def update_grade(user, grade_id, score):
    if session["can_edit_grades"]:
        grade_store.update_any(grade_id, score)
```

Problems:

- `can_edit_grades` is not bound to tenant, class, submission, or state.
- Role changes after login do not affect the session boolean.
- Resources can change owner or become locked.
- No authorization checkpoint exists at resource use time.
- `update_any` may use overly broad database privileges, creating cross-scope access paths.

### 11.2. Contract for Active Permissions

```text
Subject: actor identity + revocable state
Action: grade:update_draft
Resource: grade_id + tenant_id + class_id + status + authz_version
Context: session, time, assigned relationships, policy version
Decision: ALLOW | DENY | INDETERMINATE

Write only if:
  actor has permission at operation time
  AND grade belongs to permitted tenant
  AND actor is assigned to the corresponding class
  AND grade.status == OPEN
  AND version has not changed unexpectedly
```

### 11.3. Reference Pseudocode

```python
# Illustrates logical controls, not a production implementation.
def update_grade(actor, grade_id, expected_version, new_score):
    actor = identity.verify_current_actor(actor)
    if actor is None:
        raise Unauthorized()

    with database.transaction() as tx:
        grade = tx.load_for_update(grade_id)
        if grade is None:
            raise NotFound()

        decision = authorization.evaluate(
            actor=actor,
            action="grade:update_draft",
            resource=grade,
            context={"policy_version": policy.current_version()},
        )
        if decision != "ALLOW":
            raise Forbidden()

        if grade.status != "OPEN":
            raise Conflict("grading closed")
        if grade.version != expected_version:
            raise Conflict("stale grade revision")

        tx.update_if_version(
            grade_id=grade.id,
            expected_version=grade.version,
            score=new_score,
        )
        tx.audit("grade:update_draft", actor.id, grade.id)
```

**Limitations:** if policies/relationships can change concurrently outside the transaction, locking the `grade` record **does not lock authorization relationships in another system**. For especially sensitive operations, design consistency/authorization versions, fencing mechanisms, checkpoint rules, or synchronization for relevant scopes. The pseudocode shows decision boundaries, not atomicity across multiple services.

**Authorization must still be enforced on every path**: batch updates, GraphQL mutations, imports, support tools, workers, and internal endpoints. Fixing caching on the main API while missing `/admin/grades/bulk` fails complete mediation.

## 12. Testing Permission Revocation and Changing State

The most important test asks not only “is a user who never had permission blocked?”, but also **“a user just had permission, it was revoked, and how does the system deny across every path?”**

### 12.1. Test Matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| `CM-01` | Grader with valid grant edits draft grade for their class | Succeeds under defined conditions with complete audit. |
| `CM-02` | Grader removed from class, still uses old access token | New requests denied within specified revocation lag limit. |
| `CM-03` | API replica A receives invalidation, replica B has not yet | Does not exceed the system's end-to-end revocation guarantee. |
| `CM-04` | Document read permission cached, document moves to another tenant | Refuses `ALLOW` under old tenant. |
| `CM-05` | User moves class/project after UI screen was already opened | Stale UI button grants no permission; backend re-checks. |
| `CM-06` | Exam locked between view step and update step | No record modified after lock condition takes effect. |
| `CM-07` | Role in JWT unexpired, user locked in identity store | Revocation policy takes effect per target; never claim success solely because token expires at end of day. |
| `CM-08` | Policy adds approval requirement for bulk export | Stale cache does not allow unapproved export past defined limit. |
| `CM-09` | Cache key lacks resource/tenant; user swaps resource | Tests catch decision misuse; system denies wrong scope. |
| `CM-10` | Continuous cache hits after permission revoked | TTL is not extended indefinitely by accesses; cache expires on time. |
| `CM-11` | Invalidation event delayed or lost | TTL/version/recheck upholds committed guarantee or fails safely when unable to guarantee. |
| `CM-12` | PDP fails precisely when fresh decision is required | Does not auto-allow using expired old permission; raises operational alert. |
| `CM-13` | Export job created before revocation, runs after revocation | Denied/halted per execution policy, never silently uses old grant. |
| `CM-14` | Running job canceled at checkpoint | Does not generate new batches outside permitted scope; handles temp outputs properly. |
| `CM-15` | Queue duplicates event with same job/version | Does not create duplicate side effects or skip required authorization checks. |
| `CM-16` | Signed link for file whose share was revoked | Behavior matches capability policy: blocked via revocation mechanism or lives only until accepted expiry. |
| `CM-17` | Admin lost role while WebSocket connection stays open | New sensitive actions are checked against updated authority level. |
| `CM-18` | Actor changes tenant, client sends old `tenant_id` | Permissions verified from trusted source, never from wrong-scope session/cache. |
| `CM-19` | SoD: checker's permission revoked before approval | Cannot sign valid approval solely because `ALLOW` existed previously. |
| `CM-20` | Export via secondary API path reuses main endpoint's cache | Resource/action-type permissions and conditions fully enforced. |

### 12.2. Timeline-Based Testing

A test should clearly state **milestones and observation sources**:

```text
t0  : grant grade:read_assigned to A for class-L
t1  : A reads class-L submissions successfully; cache may be populated
t2  : authorized party revokes A's grant
t3  : system records permission change as committed
t4  : A continuously sends read/update/export across different replicas
t5  : all relevant paths DENY per policy
lag : t5 - t3  (with measurement method and uncertainty recorded)
```

Do not conflate **when a revocation request is submitted** with **when the system confirms the revocation is committed**. For honest reporting, state the measurement start point (commit/change at source), iteration count, environment, replica count, and paths tested. If requests are still permitted past the bound, investigate caches, replication, tokens/sessions, and workers.

### 12.3. Negative Tests Must Inspect Side Effects

For example, when a grade update is denied, check not only HTTP `403` or `409`; also verify:

- The grade record is unchanged.
- Version did not increment due to an unauthorized operation.
- No `GradePublished` event or effect-producing queue command was emitted.
- No export URL or data copy was created.
- Audit records the proper denial/error type without leaking personal data.
- Late retries/jobs do not go on to perform the unauthorized operation.

An application returning an error to the client after partially writing to the database or queue still **fails** the test.

## 13. Measuring Effectiveness and Cost of Permission Re-Checks

Re-evaluating permissions by resource/version can add queries or network hops. The operational goal is **preserving security conditions while reducing execution cost**, not dropping necessary controls for prettier latency numbers.

| Metric | How to measure | Value for design |
| --- | --- | --- |
| **Revocation propagation lag** | From revocation commit at source to last time system still allowed on tested paths | Verifies whether revocation target is met. |
| **Decision-cache hit rate** | Hits/misses by subject/action/resource and control layer | Optimizes load, spots over-caching trends. |
| **Expired/stale decision rejection** | Count of cache entries or tokens rejected due to expiry/version mismatch | Confirms expiration mechanisms actually work. |
| **Policy evaluation latency p95/p99** | Histogram at PEP/PDP by business path | Detects dependencies driving up tail latency. |
| **PDP/relationship-store errors** | Timeouts, denied because unverifiable, retries | Identifies failure points and availability impact. |
| **Cross-tenant negative-test coverage** | Number of API/job/export paths with proper scope tests | Measures complete mediation coverage. |
| **Authorization drift** | Policy discrepancies across replicas/versions, sync time | Detects nodes holding old decisions. |
| **Post-revocation accesses** | Requests/side effects allowed outside defined bounds | High-priority risk indicator. |
| **Cost per 1,000 decisions** | CPU, queries, time, storage, cache impact | Capacity and cost planning. |

### 13.1. Design Comparison Example (Hypothetical Data)

A service had a p95 response time of **120 ms** when caching roles indefinitely. After adding versioning and per-object re-evaluation, p95 became **138 ms**; an increase of **18 ms**, or **15%** over baseline. Revocation tests showed old permissions previously persisted until session expiry hours later; the new design met the team's bound under test conditions.

Reports must show **both sides**: latency increased while stale-permission risk dropped. If latency exceeds SLO, it can be improved via connection reuse, policy batching, eliminating redundant queries, policy/data co-location, and verified bounded caches. **Never revert to indefinite `ALLOW`** as an optimization.

Do not extrapolate production revocation lag from a single test on one instance; verify across multiple nodes/regions, peak load, and required async paths.

## 14. Process for Designing Non-Stale Authorization Controls

### Step 1. Inventory Assets and Actions Requiring Current Permissions

Separate public content reads, personal data reads, resource edits, bulk exports, permission grants, approvals, production operations, and irreversible actions. Assess the impact if a stale `ALLOW` persists.

### Step 2. Map Permission Sources and Trust Boundaries

Identify where tokens, sessions, roles, user–resource relationships, tenants, business states, and policy versions are issued. Map client → Gateway → API → PDP → database/storage, including queues, workers, exports, signed URLs, webhooks, and admin paths.

### Step 3. Define Enforcement Points and Time of Use

For each action, place the PEP where sufficient context is available. Resources and states must be verified against current data or a policy-accepted snapshot/version. Do not rely on UI, login middleware, or unverified caches.

### Step 4. Specify Freshness and Revocation Requirements

Choose acceptable revocation lag per action type, token/link revocation method, cache conditions, and behavior for running jobs. Explicitly document **the start point for measuring revocation time** and paths covered by commitments.

### Step 5. Design Bounded-Validity Caches/Sessions

Use cache keys matching subject/action/resource/context, absolute lifetimes, and invalidation/versioning where needed. Eliminate stale session roles or bind role/version checks to authoritative sources. Define safe fallbacks when fresh decisions cannot be retrieved.

### Step 6. Address Concurrency and Side Effects

Bind updates to state and version, use transactions/conditional writes where possible, re-check before executors trigger effects, and handle retries/idempotency. For side effects outside transactions, build reconciliation workflows and mid-flight revocation policies.

### Step 7. Write Tests Following “Granted → Revoked → Reused” Sequences

Test direct requests, multiple replicas, multiple API paths, queues, signed links, WebSockets, and tenant-change states. Inject PDP/invalidation failures; confirm no allow paths exist outside stated conditions. Use controlled environments and synthetic data.

### Step 8. Monitor Post-Deployment and Review on Architecture Changes

Watch latency, policy mismatches, stale decisions, revocation events, and denied requests. Whenever adding tenants, services, caches, batch endpoints, vendors, or credential formats, re-evaluate revocation windows and trust boundaries **before deployment**.

## 15. Hands-On Exercise: Submission Download and Class Export Permissions

A platform has `Submission API`, `Authorization Service`, `Submission Store`, `Export Queue`, `Export Worker`, and a signed-URL generation endpoint. Each class belongs to a tenant; instructors assigned to a class can view submissions and can export if granted separate permission.

The current design has these characteristics:

- When an instructor logs in, the API stores `is_grader=true` in the session and never checks again until the next login.
- Policy cache keys on `user_id` and `course_id`, without distinguishing export from read actions.
- When an administrator revokes instructor permission, only instance A receives the invalidation event; instance B keeps its old entry.
- Export Worker checks only `approved_at` from the job-creation message without re-reading the job record or permissions.
- A signed file-download URL has a 24-hour lifetime; the product promises that an owner revoking a share immediately blocks access.
- When Authorization Service fails, the API automatically returns `ALLOW` from the latest entry with no time limit.

**Tasks:**

1. Identify at least six causes of stale authorization or bypass paths.
2. Write one security objective for post-revocation read access and a separate objective for export tasks.
3. Design cache keys, lifetimes, and appropriate invalidation/versioning; explain what cannot be guaranteed if events are lost.
4. Define behavior when a job has been created but permissions are revoked before the worker runs.
5. Point out the contradiction between the immediate URL revocation promise and the current 24-hour signed URL; give at least two solutions.
6. Write one positive test, three negative tests, one failure test, one concurrency test, and how to measure revocation time across multiple instances.

### Solution Hints

| Issue | Improvement to consider | Evidence |
| --- | --- | --- |
| Role computed only at login | Check current permissions using appropriate session/role version | Old tokens/sessions do not retain privileges past set revocation bound. |
| Cache key missing action/resource | Include subject, tenant, action, resource, and required conditions/versions | Read access on one submission does not allow exporting another. |
| Invalidation reaches only one instance | Bounded TTL, sync/versioning mechanism, and multi-replica monitoring | Test after revocation across all relevant instances/regions. |
| Worker trusts stale message | Reconcile job record, scope, version, and permissions at run time per policy | Revoked job does not keep exporting unauthorized data. |
| Signed URL valid for 24 hours | Use shorter TTL or download proxy/check, or adjust product promises accordingly | Verify link after share revocation per true semantics. |
| Policy error reuses old `ALLOW` | Use cached result only while within defined validity; deny sensitive ops when expired | PDP timeout creates no tasks and returns no unauthorized data. |

**OBJ-READ-01** (illustrative): *For private submissions, every read path must verify tenant and granted relationship; revoking a grading relationship takes effect across access paths within the approved time bound, independent of old login sessions.*

**OBJ-EXPORT-01** (illustrative): *Every export request requires a dedicated permission, class/tenant scoping, and a job executes only while authorization conditions remain satisfied at permitted execution time; retries do not reuse old approvals for different payloads/versions.*

**Test examples:**

- **Positive:** instructor with valid relationship and permission reads/exports within scope.
- **Negative 1:** after revocation, use old access token to download a submission.
- **Negative 2:** use cached `ALLOW` for `read` to invoke `export`.
- **Negative 3:** request from tenant A using document ID from tenant B.
- **Failure:** PDP times out after TTL; API does not continue returning `ALLOW`.
- **Concurrency:** submission transitions to locked state between check and write; operation must be blocked by appropriate version/guard.
- **Measurement:** continuously send requests across instances A, B, and other endpoints/exports after revocation commit time; record last `ALLOW` timestamp, first timestamp where all paths `DENY`, and measurement uncertainty.

No single cache/link design fits every organization. The right answer must **match the security objective, honestly represent time-based policies, and be verified across both synchronous and asynchronous paths**.

## 16. Review Checklist: “Never Trust Old Authorization Results Indefinitely”

- [ ] Clearly distinguish identity authentication from current per-object/per-action authorization.
- [ ] Assets, trust boundaries, and sensitive access paths are inventoried, including secondary APIs, admin, caches, and workers.
- [ ] PEPs exist at every data usage or significant side effect; never check only at login/UI.
- [ ] `ALLOW` decisions bind to subject, action, resource, tenant, context, and relevant condition versions.
- [ ] No infinite-lifetime decision caches or sliding TTLs extending without re-evaluation.
- [ ] Clear policies exist for TTL, invalidation, policy/resource versions, and delayed/lost revocation events.
- [ ] Non-expired tokens are distinguished from active roles/permissions; revocation targets match actual mechanisms.
- [ ] Owner, tenant, workflow state, and policy changes can invalidate old permissions.
- [ ] Sensitive writes have race/TOCTOU controls via transactions, version/conditional writes, or equivalent mechanisms.
- [ ] Jobs and queues verify authoritative data sources before execution; retries do not extend old permissions indefinitely.
- [ ] For streams and long-lived connections, re-check points exist for actions/sessions where appropriate.
- [ ] Signed URLs/capabilities have clear scope/expiry, and revocation promises match infrastructure capability.
- [ ] Errors in PDP, relationship stores, or permission-sync services never turn into invalid `ALLOW` decisions.
- [ ] Tests cover valid permissions, revocation, old tokens, stale caches, multiple replicas, dependency failures, concurrency, and side effects.
- [ ] Revocation lag, policy version drift, cache hits/misses, latency, and operational errors are monitored.
- [ ] Residual risks, owners, revocation lag bounds, and test evidence are recorded prior to release.

**Conclusion:** Complete mediation does not mean “calling the policy service lots of times makes it safe,” it means **no use of a sensitive asset relies on a privilege that has lost validity**. Caches, JWTs, sessions, jobs, and signed URLs are useful when bounded to the right scope, time, and context; they become risks when turning an old `ALLOW` decision into an unbounded privilege. Good design ties authorization checks to where resources are used, handles races and errors safely, and measures the revocation guarantees the system actually delivers.
