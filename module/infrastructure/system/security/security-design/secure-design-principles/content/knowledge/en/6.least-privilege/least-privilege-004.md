# Time-Bound Least Privilege

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **least privilege** must also constrain **when permissions are valid**, beyond subject, action, and resource.
2. Distinguish standing privileges, *just-in-time access*, access sessions, short-lived credentials, and task-scoped grants.
3. Design grants with **start time, expiration, scope, revocation conditions, and audit evidence**.
4. Properly handle expired permissions, revoked permissions, changes during long-running tasks, and failures in permission-verification services.
5. Evaluate architectures and write tests proving permissions remain valid only for the duration actually needed.

## 1. Why Can Today's Valid Permission Become Tomorrow's Excess?

In a system, a user or service may need broad permissions **for a brief window** to complete a specific task. Once the task finishes, keeping those permissions increases the risk of abuse or exploitation later.

For example, an operations engineer is granted permission to modify production configuration for 30 minutes to resolve an incident. If the account retains admin access months later, a password leak, session hijack, or account misuse can cause major impact long after the original emergency ended.

Similarly, an image-processing worker only needs to read **one input file** during processing. If the worker holds a non-expiring access key to the entire data store, an attacker compromising the worker can use that key even after the task completes.

The **time-bound least privilege** principle asks:

> Who may do what, on which asset, **starting when, for how long, when must it be re-verified, and what conditions invalidate the permission early?**

This is a direct part of secure design: minimizing attack surface, narrowing blast radius when credentials leak, preserving secure defaults, and creating boundaries a compromised component cannot arbitrarily cross.

## 2. Permission Model with a Time Dimension

An access permission can be represented conceptually as:

```text
Permission = (
    subject,      # User or service identity
    action,       # Read, modify, export data, administer...
    resource,     # Specific document, tenant, environment, or function
    context,      # Conditions verified by the system
    valid_from,   # Effective start timestamp
    expires_at,   # Expiration timestamp
    revocation,   # Early revocation status, if any
    issuer        # Entity authorized to issue the grant
)
```

An access decision at time `t` is valid only if **all** security conditions hold simultaneously:

\[
\mathrm{Allow}(s,a,r,t) =
\mathrm{Authenticated}(s) \land
\mathrm{PolicyAllows}(s,a,r) \land
(t \ge t_{\mathrm{start}}) \land
(t < t_{\mathrm{expiry}}) \land
\neg\mathrm{Revoked}(s,a,r,t).
\]

This is a **conceptual model**, not a complete formula for implementing an authorization system. Approval may also depend on processing purpose, workload identity, sensitivity level, tenant policies, object state, and step-up authentication requirements.

Two key points:

- **Time limits are an additional condition.** An unexpired token does not prove a user may read every document; permission must still be checked against the specific *action and resource*.
- **Expiration and revocation are two different things.** A permission might expire naturally at 11:00, or be revoked immediately at 10:20 when a task is canceled, a user changes roles, or compromise is suspected.

### 2.1. Common ways to constrain duration

| Mechanism | Example | Watch Out For |
| --- | --- | --- |
| **Standing privilege** | Account always has permission to edit production | Easy to abuse when permissions are not needed |
| **Just-in-time (JIT) access** | Enable production edit rights only after approval, auto-expire after 30 minutes | Requires trusted decision source and timely revocation |
| **Short-lived sessions** | Admin sessions require frequent re-authentication | Session expiry does not necessarily revoke all issued tokens |
| **Short-lived credentials** | Workload receives service token valid for a few minutes | Unexpired tokens can still be stolen and used within granted scope |
| **Task-scoped grant** | Worker receives read access to one document for 2 minutes | Must enforce scope and expiry at the resource side |
| **Time-limited emergency access** | *Break-glass* access during an outage | Requires logging, monitoring, post-incident review, and revocation |
| **Bounded delegation** | Service performs specific operations on a user's behalf | Prevent service from expanding scope or extending lifetime indefinitely |

Using short-lived tokens alone does not mean you have implemented JIT. If an account can self-issue new admin tokens indefinitely, **the underlying capability remains a standing privilege**.

## 3. Timeline of a Privilege

Designs should manage the permission lifecycle from request through post-expiration, including abnormal revocation.

```mermaid
flowchart LR
    R["Permission request<br/>purpose and scope"]
    V["Verify need<br/>and approve"]
    G["Issue grant<br/>with expiration"]
    U["Use permission<br/>enforce at resource"]
    E["Expire<br/>or complete"]
    A["Log events<br/>reconcile, audit"]
    X["Early revocation<br/>on incident"]
    R --> V --> G --> U --> E --> A
    G --> X --> A
    U --> X
```

A practical lifecycle includes:

1. **State the need:** a user or service requests permission for a specific task with a work item ID, purpose, and resource scope.
2. **Verify:** the system checks identity, baseline role, access conditions, and approval policy. Requesters must not self-approve their own admin rights.
3. **Grant:** issue a grant/credential constrained by action, resource, start time, and deadline; record grant evidence.
4. **Enforce:** the resource-owning system verifies permission at the moment the operation runs, not merely relying on UI state.
5. **Terminate:** permission expires or is revoked when work completes, the session ends, roles change, or an incident is detected.
6. **Reconcile and audit:** detect privileges lingering past deadlines, out-of-window usage, or extensions bypassing policy.

### 3.1. Concrete timeline example

| Time | Event | Production Config Edit Permission |
| --- | --- | --- |
| 09:00 | Engineer requests access for a confirmed incident | Not yet granted |
| 09:05 | Authorized approver approves request scoped to service A | Granted edit permission for service A until 09:35 |
| 09:20 | Engineer edits config via authenticated session | Allowed if policy and scope remain valid |
| 09:27 | Incident resolved, request closed, and permission revoked | No longer permitted, even though planned TTL has not ended |
| 09:30 | New config-edit request reuses old credential | Denied if revocation mechanism is effective |
| 09:35 | Grant reaches expiration timestamp | Time-invalid in all cases |

Do not wait until 09:35 if process requires immediate revocation at 09:27. Conversely, displaying "revoked" in the approval UI does not prove APIs have stopped accepting old credentials; you must evaluate **actual revocation lag**.

## 4. Time Limits Differ from Secret Rotation

Related mechanisms are frequently confused:

| Mechanism | What It Controls | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **TTL / expiration** | How long a grant or token is considered valid | Does not block misuse before expiry; does not ensure early revocation |
| **Revocation** | Invalidates a permission or credential before expiration | Does not automatically narrow the scope of unrevoked permissions |
| **Credential rotation** | Replaces keys or secrets with new values | Old credentials may still work unless disabled |
| **Session termination** | Ends a system-managed session | Standalone tokens or other service sessions may remain valid |
| **Reauthentication** | Re-verifies identity after an interval or event | Does not grant right resource permissions; valid identity can still lack access |
| **JIT privilege** | Reduces how long a subject holds sensitive rights | If issuance conditions are too broad, subject can re-request unchecked |

**Example:** an access token has a 15-minute TTL. If a user's account is locked at minute 2, a self-contained token may continue being accepted by services until minute 15 **if services only verify signatures and expiry**, without revocation checks or another validity-window mechanism. Designs must surface and evaluate that lag.

Solutions may include short-lived tokens, revocation lists/denylists, server-side session checks, introspection, time-of-use policy checks, or combinations thereof. Each choice trades off latency, availability, and complexity.

## 5. Applying Time Bounds by Identity Type

### 5.1. Regular users

User permissions depend on role, object, and account state. Sessions should expire per application policy, especially after prolonged inactivity or when using sensitive functions.

- Sessions and tokens have expiration bounds; credentials carry appropriate audience, application, and action scopes.
- Require re-verification or stronger authentication for sensitive actions proportional to risk.
- When a user is disabled or changes roles, define how old permissions lose effect for new requests and running tasks.
- Do not confuse hiding UI buttons with revoking API permissions.

For instance, an employee who just transferred out of finance must not continue using an old session to export reports simply because the UI has not refreshed. The export API must evaluate current authorization policy at enforcement time.

### 5.2. Operations engineers and administrative privileges

Admin rights can allow editing policies, network config, IAM, data, and recovery capabilities. These rights should be managed via **just-in-time privileged access**:

- Daily identities do not have production modification rights by default.
- Elevation requests state system, action, reason, and duration.
- Approval policy scales with sensitivity; critical operations may require independent approval.
- Permissions expire automatically and are revoked when the need ends.
- Log who granted, who used, what was done, on which resource, and when—without capturing unnecessary secrets.

JIT **does not mean** the admin account is deleted after 30 minutes: depending on the system, a grant may be a role binding, temporary policy, session, or short-lived credential. What must be verified is that effective access ceases after the permitted window.

### 5.3. Workloads and service accounts

A service does not need long-lived static keys if infrastructure supports trusted workload identity issuance. Systems can use short-lived credentials fetched automatically via an identity provider or runtime-bound mechanism.

However, if the underlying service account permanently holds read rights to all data, issuing short-lived credentials only shrinks **how long a leaked credential copy can be used**, without fixing privilege scope. You must **restrict base permissions**, audiences, resources, and actions as well.

### 5.4. Background tasks and queue systems

A task may sit in a queue long before a worker picks it up. If the API issues a 5-minute TTL token at enqueue time yet the job runs 20 minutes later, the token has expired.

Do not fix this by issuing multi-day tokens to all jobs. Instead:

1. The API stores the job record and scope after verifying initiation permission.
2. The worker pulls the job using an authenticated service identity.
3. A trusted grant-issuing component **verifies the job is still valid** and issues a short-lived grant for that run.
4. The resource store verifies the grant at read/write time, scoped strictly to job/tenant/object.
5. When a job is canceled or underlying access is revoked, the system prevents issuing new grants and enforces revocation aligned with risk requirements.

When to re-verify the initiator's permission is a **business decision**: a sensitive data-export job may require permissions to remain valid at execution time; an already-approved report generation task over frozen data may need its own policy. Define this upfront rather than assuming "queued means forever allowed".

## 6. Secure Grant Design: Scope and Expiration Enforced Together

Suppose a multi-tenant document platform supports generating file previews. The worker should only read the job's source file and write the preview output for a brief period.

A grant at a **conceptual description** level:

```json
{
  "issuer": "trusted-grant-service",
  "subject": "preview-worker-42",
  "audience": "document-store",
  "tenant_id": "tenant-A",
  "resource_id": "document-7",
  "actions": ["document:read-for-preview"],
  "not_before": "2026-12-03T09:05:00Z",
  "expires_at": "2026-12-03T09:07:00Z",
  "grant_id": "grant-123"
}
```

This is merely an **illustrative payload**, not a complete token. An actual grant must be verified via cryptography or an appropriate trusted channel; never accept unverified JSON submitted by a client/worker.

The main enforcement point is the **document store or data access layer capable of independent policy enforcement**. That component must verify:

- Is the issuer authorized by policy to issue grants?
- Is the user/service identity verified and matching `subject`?
- Is `audience` intended for this exact receiving service?
- Are the requested action and resource within `actions` and `resource_id`?
- Does the current timestamp fall within `not_before ≤ now < expires_at`?
- Has the grant been revoked/canceled under the chosen mechanism?
- Does the request violate policies specific to the document, tenant, or task?

**Crucial:** If a compromised worker can self-sign grants, extend `expires_at`, or change `tenant_id` and still have the data store accept them, time bounds exist only on paper. Issuing and enforcing components must be separated by appropriate trust boundaries.

### 6.1. Time-bound authorization flow

```mermaid
sequenceDiagram
    participant U as User
    participant API as Document API
    participant Q as Job Queue
    participant W as Preview Worker
    participant G as Grant Service
    participant D as Document Store

    U->>API: Request preview generation
    API->>API: Verify identity and document permission
    API->>Q: Enqueue job with verified tenant/document/owner
    W->>Q: Receive job with workload identity
    W->>G: Request grant for specific job
    G->>G: Check job still valid and issuance policy
    G-->>W: Grant bounded by resource, action, TTL
    W->>D: Read document with grant
    D->>D: Verify issuer, subject, scope, expiry, revocation
    D-->>W: Permitted data or denial
    W->>Q: Complete / controlled error reporting
```

A short-lived grant narrows the window a leaked credential can be used. It does not prevent a compromised worker from reading files that the grant **currently permits**. Hence, combine process isolation, least privilege, network/data restrictions, anomaly detection, rapid revocation, and output protection.

## 7. Pseudocode Checking Expiration and Scope at Point of Use

The following TypeScript example illustrates how a resource service enforces grants. `verifyGrant` is assumed to validate signatures or issuance proof, allowed algorithms, issuer identity, and audience; implementing those cryptographic checks must use supported libraries and configurations.

```ts
type VerifiedGrant = {
  grantId: string;
  subject: string;
  tenantId: string;
  resourceId: string;
  actions: string[];
  notBeforeEpochMs: number;
  expiresAtEpochMs: number;
};

async function readForPreview(
  authenticatedWorkerId: string,
  rawGrant: string,
  requestedTenantId: string,
  requestedDocumentId: string
): Promise<DocumentContent> {
  // verifyGrant must validate authenticity, issuer, and audience.
  const grant: VerifiedGrant = await verifyGrant(
    rawGrant, "document-store"
  );

  const now = Date.now(); // Time from verifying server, not client.
  if (
    grant.subject !== authenticatedWorkerId ||
    grant.tenantId !== requestedTenantId ||
    grant.resourceId !== requestedDocumentId ||
    !grant.actions.includes("document:read-for-preview") ||
    !Number.isSafeInteger(grant.notBeforeEpochMs) ||
    !Number.isSafeInteger(grant.expiresAtEpochMs) ||
    grant.notBeforeEpochMs >= grant.expiresAtEpochMs ||
    now < grant.notBeforeEpochMs ||
    now >= grant.expiresAtEpochMs
  ) {
    throw new ForbiddenError();
  }

  // Under this policy, inability to confirm revocation denies access.
  const revoked = await revocationStore.isRevoked(grant.grantId);
  if (revoked) {
    throw new ForbiddenError();
  }

  // Data layer still constrains the resource rather than trusting metadata alone.
  const document = await documentStore.findByTenantAndId(
    grant.tenantId,
    grant.resourceId
  );
  if (!document) {
    throw new NotFoundError();
  }

  return document.content;
}
```

This is **educational pseudocode**. Consider:

1. `revocationStore.isRevoked` must have an explicit error contract. In the example, if the revocation store does not respond, the error propagates and **no data is returned**. Never use `catch { return false; }`.
2. Never accept `expiresAtEpochMs` or `tenantId` from the client as independent proof of permission. They must reside inside a verified grant.
3. If the worker can arbitrarily set the identity passed as `authenticatedWorkerId`, comparing `subject` is meaningless. Workload identity must be verified at the receiving boundary.
4. Time checking is a **check at the moment access is granted for use**. For long-running operations, establish a clear policy on whether re-checks are required mid-processing.
5. Limit usage count or data volume if the threat model demands it; TTL alone does not throttle grant usage rate.
6. In distributed systems, policies must account for clock skew and time-source availability. Never tolerate wide skew tolerances that extend sensitive privileges unreviewed.

### 7.1. Common mistake: "expiration" only in the UI

```ts
// Wrong in principle: hides button after expiration,
// but the data-editing API does not check permissions at execution time.
function canShowAdminButton(grantExpiresAt: number): boolean {
  return Date.now() < grantExpiresAt;
}
```

That function can drive UI rendering, yet **never replaces API authorization**. Clients can replay old requests, call APIs directly, alter local clocks, or bypass the UI completely.

### 7.2. Common mistake: unlimited automatic renewal

A grant expiring in 10 minutes barely reduces standing privilege if a service can unconditionally call a `renew-admin` endpoint each time it expires. Renewed permissions must pass **fresh issuance policy**: the task still exists, the caller remains eligible, the purpose has not changed, maximum duration has not been exceeded, and no revocation status exists.

## 8. Permissions During Long-Running Operations: Where to Re-Check?

This is one of the tougher architectural decisions. Suppose a user is allowed to export one million records, the export takes 30 minutes, and export permission is revoked at minute 10.

There are at least three models:

| Model | Behavior on Mid-Run Revocation | Suitable When |
| --- | --- | --- |
| **Check only at start** | Job can run to completion despite revocation | Business accepts finishing an already-authorized task; output is controlled |
| **Re-check at checkpoints** | Job halts at next checkpoint, deletes/closes temp data per policy | Sensitive exports, long jobs, bounded revocation SLA required |
| **Short-lived grants per chunk** | Cannot proceed to next chunk without a new grant | Work can be partitioned by resource/chunk with independent access control |

There is no universally right model. Analyze data sensitivity, consequences of partial output delivery, mid-flight cancellation feasibility, acceptable revocation lag, and business integrity requirements.

### 8.1. Defining exact check points

For a long-running job, specify:

- **Before enqueue:** may the initiator create the job?
- **Before start:** do the initiator or job still hold permissions at processing time?
- **Before each batch:** must the system re-verify before reading additional sensitive data?
- **Before releasing output:** does the recipient still have permission to read the export?
- **After cancellation:** how is temporary data handled, are grants revoked, and what events are logged?

Checking only at step one allows a multi-day download link to nullify permission revocation. Download links need scope, expiration, proper recipients, and permission re-checks at delivery time.

## 9. Designing Revocation That Actually Takes Effect

Revocation scope is usually more complex than setting a `revoked=true` column. Identify **where permissions have been copied, cached, exchanged, or delegated**.

### 9.1. Places where permissions can remain valid

| Where Permission Is Held or Used | Risk | Mitigations to Evaluate |
| --- | --- | --- |
| Self-contained access token | Signature remains verifiable until expiry | Short TTL; introspection/revocation when needed; scope limits |
| Refresh token | Issues fresh access tokens after roles change | Revoke session/refresh token; check issuance conditions |
| Authorization decision cache | Permission revoked yet cache still returns `ALLOW` | Cache TTL, invalidation, policy versioning, lag bounds |
| Job queue | Job queued while user still held access | Re-verify job/permission conditions at execution time |
| Signed URL | Link remains usable until expiry | Short TTL, object constraints, invalidation mechanism if required |
| Long-lived connection | WebSocket/stream continues after session state changes | Re-authentication policy, per-action or event-driven re-checks |
| Cloud/IAM permissions | Role binding or session remains active | Revoke policies, invalidate credentials/sessions per platform capability |
| Already-downloaded files | Data already lies outside the system | Cannot expect revocation to delete all exported copies |

**An important limit:** Revoking future permissions **does not revoke data already read or downloaded**. Risk assessments must account for released data, client caches, integrated system copies, and access trails.

### 9.2. Revocation latency must be defined

An "immediate revocation" requirement needs concrete specification:

- After how long must permissions cease across **all enforcement points**?
- Must already-started actions stop?
- Which actions require online revocation status checks?
- What happens if the revocation store loses connectivity?
- Is there tooling to verify effective access has ended?

For example, policy might target stopping all new sensitive data exports within a quantified short interval after revocation completes, while active exports halt at the next checkpoint. Specific numbers must derive from business needs and testing, not picked arbitrarily just because a TTL happens to be 15 minutes.

## 10. Fail Securely When Time or Permission Checks Fail

Time bounds are a **security control** and must handle failures properly.

| Error or Situation | Typical Secure Behavior | Mistake to Avoid |
| --- | --- | --- |
| Grant not yet active | Deny request | Allowing because signature is valid |
| Grant expired | Deny; require new grant per policy | Silently extending expiry |
| Grant revoked early | Deny per revocation scope | Removing permission only in UI |
| Signature, issuer, or audience unverified | Deny sensitive operation | Skipping checks in error branch |
| Revocation/policy service unreachable | Issue no new sensitive permissions when unverified | Defaulting to `ALLOW` to preserve availability |
| Verifying host clock is unreliable | Flag system as failing trusted check conditions, handle incident | Trusting timestamp sent by client request |
| Permission expires mid-long operation | Apply designed checkpoint/cancellation policy | Letting jobs run indefinitely after access is lost |
| Anomalous repeated renewals | Require re-evaluation, cap count/total duration, alert | Allowing perpetual standing privilege via auto-renew |

Not every time error must shut down the entire service. Public features not needing sensitive permissions can keep operating. The goal is **never expanding permissions under uncertainty**, alongside clear error reporting and recovery paths.

## 11. Time Limits Tied to Defense in Depth

TTL is **one protection layer**, unable to replace others:

| Protection Layer | Protects Against | Limitation Alone |
| --- | --- | --- |
| Action/resource permissions | Limits affected data and operations | Can be abused long-term if grants never expire |
| TTL on grants/credentials | Shrinks window an exposed credential works | Can still be abused inside the validity window |
| Active revocation | Ends permissions when need vanishes or incident occurs | Lag/missed enforcement points if poorly designed |
| Independent workload identity | Stops one service from using every service's credentials | Role can still be overly broad |
| Network & process isolation | Reduces lateral movement | Does not replace resource authorization checks |
| Monitoring and auditing | Detects unintended use, aids investigation | Does not prevent action without response |
| Separate grant issuance rights | Stops workloads from self-renewing or self-escalating | Issuer still requires protection and monitoring |

A secure design should combine **least privilege across subject, action, resource, and time**, default deny, trust boundaries, and fail-secure error handling. This reduces the chance a single compromised token or service becomes a **system-wide compromise**.

### 11.1. Insecure architecture despite TTL

Suppose each worker receives a 5-minute admin token, yet can unconditionally request fresh tokens from an endpoint that does not validate jobs. An attacker controlling the worker can maintain privileges indefinitely by minting fresh tokens.

The fix is not merely lowering TTL to 1 minute. You must restrict **who can issue**, issuance conditions, new grant scope, maximum total duration, and how issuance rights are revoked. If the issuer can mint unrestricted tokens and gets compromised, that boundary needs dedicated hardening.

## 12. Practice Scenario: Production Admin Privileges

An enterprise runs a payment service across three environments: development, staging, and production. Operations proposes that all SREs retain edit rights across all of production because they occasionally handle off-hours incidents.

### 12.1. Risk analysis

Standing privileges mean:

1. Many accounts hold production rights constantly, even with no ongoing incident.
2. Stolen tokens or sessions can be used outside needed work hours.
3. No clear link connects each privileged action to a specific business ticket.
4. Privileges easily linger after staff change roles or leave on-call rotation.
5. One compromised account can alter network, service, or other permissions if scope is too wide.

### 12.2. Controlled JIT proposal

```mermaid
flowchart TD
    A["Daily identity<br/>no production edit permissions"]
    B["Request permission for<br/>specific incident or change"]
    C{"Strong auth,<br/>eligible, and approved?"}
    D["Deny and log"]
    E["Grant scoped role:<br/>service, action, TTL"]
    F["Execute operation<br/>with authz check and audit"]
    G{"Done, expired,<br/>or needs revocation?"}
    H["Revoke, verify,<br/>and post-review"]
    A --> B --> C
    C -->|"No"| D
    C -->|"Yes"| E --> F --> G
    G -->|"Not yet"| F
    G -->|"Yes"| H
```

**Sample policy:** Engineers may request config-edit permission on only the incident-affected service for at most 30 minutes; all sensitive changes are logged. If access is still needed after 30 minutes, the system requires review and fresh approval per policy; no unlimited self-extension. Once the incident closes, permissions are revoked early.

The 30-minute figure is **an assumption for practice only**, not a universal standard. Real durations must reflect operation length, risk, revocation capability, operational impact, and policy latency.

### 12.3. Emergency access (*break-glass*) still requires governance

Emergency paths may be needed when identity infrastructure or normal workflows fail. Yet "emergency" never means abandoning all controls.

Predefine eligible identities, activation conditions, permission scope, independent monitoring, logging, and post-incident revocation. If automatic expiry cannot function in emergency mode, provide another verifiable limit and clear post-use audit.

A point to test: when an operator activates emergency access, can a single grant turn into standing cross-environment access or delete audits/backups? If so, separate roles and add dedicated controls on dangerous operations.

## 13. Multi-Tenant Scenario: File Downloads and Signed URLs

A document storage platform issues signed download URLs valid for 10 minutes after authorization. This is convenient, yet needs analysis:

| Question | Why It Matters |
| --- | --- |
| What operation does the signed URL allow? | File read, file write, or both? Write access is far riskier in many cases |
| Which resource is the URL for? | One specific object, which version, or the entire bucket? |
| Who can use the URL? | Many signed URLs act as bearer credentials: anyone holding a valid URL can use it |
| Where is expiration enforced? | Does storage/gateway actually deny after expiry, or does UI just hide the link? |
| What if permission is revoked after URL issuance? | Is an early URL invalidation mechanism needed? |
| Could it be logged or shared via third parties? | URLs can carry grant info and leak via history, referrers, or logs |
| Once downloaded, what remains controllable? | Downloaded copies do not vanish when the URL expires |

If business needs require near-immediate revocation, expiry-only signed URLs may fall short. You may need downloads proxied through an online authorization check, revocable URLs, source restrictions where feasible, or shorter TTLs. Each option impacts performance, latency, and cost.

## 14. Testing Time-Bound Permissions

To prove the design works, do not just check that a token contains an `exp` field or docs say "15-minute TTL". Test the **actual enforcement decisions** at permission-consuming points.

| Scenario | Input Conditions | Expected Result |
| --- | --- | --- |
| Before effective time | Valid signature yet `now < notBefore` | Denied |
| Within window and right scope | Unexpired grant, matching subject/action/resource | Allowed if other policies also permit |
| After expiration | `now >= expiresAt` | Denied |
| Early revocation | Grant still has TTL yet was revoked | Denied per revocation policy |
| Wrong subject | Worker B uses worker A's grant | Denied |
| Wrong resource/tenant | Grant for document A used to read document B | Denied |
| Wrong audience | Token meant for service X sent to service Y | Denied |
| Revocation service failure | Cannot verify online revocation status | Deny sensitive permissions per fail-secure |
| Worker picks up job late | Job queued longer than old grant TTL | Reject expired grant; issue fresh grant only if job still valid |
| Role changed mid-job | Owner loses permission during data export | Apply defined checkpoints and cancellation rules |
| Renewal exceeds total cap | Repeated renewal requests exceed policy cap | Denied or requires fresh issuance workflow |
| Session revocation | User logs out/locked yet access token unexpired | Behavior matches published SLA and revocation mechanism |

### 14.1. Testing time boundaries

For `notBefore ≤ now < expiresAt`, test at minimum:

- Right **before** `notBefore`: deny.
- Exactly **at** `notBefore`: time valid, though other conditions still apply.
- Right **before** `expiresAt`: time still valid.
- Exactly **at** `expiresAt`: expired and must deny.
- `expiresAt ≤ notBefore`: invalid grant.

Use controlled clocks in tests so tests never depend on machine speed or arbitrary sleeps. In distributed systems, also test slight node clock skew, stale caches, and long-running operations exceeding limits.

### 14.2. Boundary testing rather than code-only checks

A unit test confirming `isExpired()` returns `true` is necessary yet insufficient. Run integration tests:

1. Issue a real grant through the designed issuance path.
2. Use the grant through the enforcing API/data store.
3. Revoke the grant or let it expire in the test environment.
4. Replay the old request and try accessing another resource/tenant.
5. Verify denial, zero sensitive data returned, and appropriate event logs.

This uncovers bypasses like legacy endpoints, un-invalidated authz caches, background tasks using separate credentials, or export downloads skipping re-checks.

## 15. Architectural Trade-Offs When Choosing TTL and Revocation

| Decision | Benefit | Trade-Off / Questions to Address |
| --- | --- | --- |
| Very short-lived tokens | Smaller credential abuse window | Higher refresh frequency and issuer dependency |
| Online revocation check per request | Faster revocation enforcement | Adds latency and dependency; needs fail-secure handling |
| TTL-bounded authz decision cache | Lower load and latency | Revoked permissions may persist during cache window |
| Per-job/per-document grants | Smaller blast radius if worker compromised | More grants and issuance/revocation logic |
| Admin JIT | Fewer accounts with standing privileges | Extra approval steps, needs emergency procedure |
| Checkpoints in long jobs | Shorter mid-flight revocation lag | Extra check cost, cancellation/rollback complexity |
| Separate issuer from consumer | Prevents consumer self-extension | Must secure issuer and verify trust relationships |

**There is no single best TTL for every case.** Tokens reading public content, production config-edit rights, and sensitive export grants carry different risks. When picking durations, consider damage if credentials leak, detection capability, revocation capability, operation length, availability limits, and user experience requirements.

## 16. Recording Decisions with an Architecture Decision Record

Example for an asynchronous document-processing system:

```text
ADR-021: Job-scoped time-bound document read access for preview worker

Context:
- Preview worker processes user-uploaded files, carrying exploitation risk.
- Tasks may sit in queue longer than short-lived token lifetimes.
- System stores documents across multiple tenants.

Decision:
- Worker uses a dedicated workload identity with no global document read rights.
- Upon claiming a job, worker requests a grant from trusted grant service.
- Grant service verifies job status, tenant, document, and permissions.
- Grant allows reading only the job's document, with bounded audience and TTL.
- Document Store independently checks scope, signature, expiry, and revocation.
- Canceled jobs get no new grants; active grants are handled per verified
  revocation policy.

Trade-offs:
- Additional latency when issuing and verifying grants.
- Dependency on grant service and revocation mechanism.

Acceptance tests:
- Expired, wrong-audience, wrong-tenant, or wrong-job grants are denied.
- Worker claiming a job after old grant expiry must request a new grant.
- Worker cannot self-renew or read documents outside the job.
- When grant/revocation services fail, sensitive operations do not open access.

Residual risks:
- A worker compromised while a grant is valid can still read the job's document.
- Requires process/network/temp-data isolation and access monitoring.
```

An ADR keeps the team from accidentally replacing job-scoped grants with a full-privilege credential during a performance optimization. If the architecture changes, blast radius and test evidence must be re-evaluated.

## 17. Scenario Exercise

### Problem statement

A multi-organization financial reporting system operates as follows:

1. When an employee is assigned to export a report, the system issues a download link valid for **7 days**.
2. After an employee transfers departments, their new role is updated in the database, yet old access tokens remain usable for another **24 hours**.
3. Report export jobs are queued while the employee holds permission and can run **48 hours** later without re-checking permissions.
4. A job-processing worker holds a non-expiring service credential with read permissions across **all organizations'** reports.
5. When the permission-checking service is unresponsive, the API allows operations if the token has a valid signature.

**Requirements:**

1. Classify each risk: excessive privilege duration, overly broad scope, missing revocation, bypassed task-scoped authorization, or insecure error handling.
2. Design the grant flow across user, job, worker, and download link, specifying verification points and when permissions expire.
3. Propose revocation steps when an employee transfers departments. Explain limits of simply shortening TTL.
4. Write two test scenarios: one **early revocation** case and one job running **after initiator loses permission**.
5. Name one scenario where report export may legitimately continue after a user's session ends, while still remaining secure.

### Discussion hints

Download links need lifetimes appropriate for sensitive data and consideration of download-time permission re-checks. Role changes must trigger session/token revocation aligned with acceptable risk. Jobs may receive separate execution grants or require initiator re-checks per predefined business policy. Workers must use identities and grants scoped to resource, tenant, and duration. When authorization dependencies fail, the system must not turn unverified state into access.

Not every user-started job must cancel when a session ends: for instance, a report process already approved and converted into an **independent business task** may proceed under dedicated service identity, permissions, and duration. However, this must be an intentional, scoped, and audited decision—not implicit permanent inheritance of the initiator's permissions.

## 18. Pre-Deployment Architecture Review Checklist

- [ ] Every sensitive permission has explicit subject, action, resource, and time limits.
- [ ] Standing privileges exist only where justified; admin permissions prefer just-in-time issuance.
- [ ] TTL, sessions, revocation, rotation, and delegated permissions are clearly distinguished.
- [ ] Resource-consuming endpoints verify permissions and expiry, not just UI or Gateway checks.
- [ ] Grant consumers cannot self-issue or indefinitely extend privileges.
- [ ] Tokens, grants, and sessions have audience, scope, and expiry independently verified.
- [ ] Policies exist for revocation mid-long operation, queued jobs, and open streams.
- [ ] Caches, signed URLs, refresh tokens, and background jobs have appropriate revocation strategies.
- [ ] Identity, expiry, or revocation check failures do not grant new access.
- [ ] Clocks, timezones, time units, and boundary timestamps are defined and tested.
- [ ] Emergency/JIT tasks have approvals, monitoring, scope bounds, and post-completion revocation.
- [ ] Observability covers active grants, anomalous renewals, and lingering privileges.
- [ ] Real tests prove APIs neither return data nor permit unauthorized edits after expiry/revocation.
- [ ] Trade-offs in latency, availability, and blast radius are documented.

## 19. Self-Check Questions

1. Why does a 5-minute token TTL not prove a service complies with least privilege?
2. How does JIT access differ from an admin account with permanent rights logging in via short sessions?
3. When a grant has not expired yet was revoked, what must enforcement points verify?
4. Why can unrestricted automatic token renewal create standing privilege?
5. When a sensitive data-export job has started, how should you handle the initiator losing permissions?
6. What factors cause even a short-lived signed URL to risk data exposure?
7. Why is client clock manipulation or hiding UI buttons not time-limit enforcement?
8. How do you verify a worker credential cannot be used outside a job's timeframe or scope?

**Takeaway:** **Least privilege has a time dimension.** Permissions must be granted to the right subject, action, resource, **and for the exact duration needed**; natural expiry, early revocation, renewal bounds, and point-of-use checks must act as genuine enforcement controls. Combining JIT, short-lived credentials/grants, default deny, defense in depth, and failure-case testing reduces exposure windows and blast radius when a session or component is compromised.
