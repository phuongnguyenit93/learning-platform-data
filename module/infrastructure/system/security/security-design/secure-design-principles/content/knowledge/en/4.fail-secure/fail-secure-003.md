# Fail Open and Unintended Privilege Escalation Risks

## Learning objectives

After this lesson, you can:

- Explain why a **fail open** system can unintentionally grant permissions when a security control fails.
- Clearly distinguish **allow**, **deny**, and **indeterminate** decisions in authentication, authorization, and policy evaluation.
- Analyze how timeouts, network errors, missing configuration, stale caches, and fallback modes can break trust boundaries.
- Design error-handling branches following **fail secure**, **default deny**, **least privilege**, and **defense in depth** while maintaining strategies for availability.
- Build negative tests, observability, and acceptance criteria to detect unintentionally opened access paths during incidents.

## 1. What is fail open, and why is it dangerous in authorization?

**Fail open** is system behavior that **continues permitting** an action when a required control fails, stops responding, or lacks enough information to confirm the action is permitted. In authorization, fail open turns *unable to verify permission* into *permission granted*.

Example: an API allows downloading a document after asking the authorization service whether the caller may read it. If the authorization service times out and the API switches to "allow so the user isn't interrupted," users can read documents they normally have no permission to read. A network outage in an auxiliary component turns into a vulnerability at the data-access boundary.

**Fail secure** (often expressed as *fail closed* when referring to access control) requires that when security conditions cannot be reliably verified, the system **does not perform the sensitive operation**. Instead of granting permission by assumption, the system denies or temporarily declines to serve that request and logs the incident for recovery.

| Scenario | Fail open in authorization | Fail secure in authorization |
| --- | --- | --- |
| Policy service returns valid **ALLOW** | Allow | Allow |
| Policy returns **DENY** | Usually denies, though code may bypass it | Deny |
| Policy service times out | Self-permits or skips the check | Do not grant permission; return an appropriate dependency error |
| Token signature cannot be verified | Accepts based on unverified claims | Reject that identity/token |
| No policy/permission relation found | Infers "no prohibition means allowed" | Without a valid allow rule, deny |
| Permission cache invalid/expired | Reuses stale ALLOW value indefinitely | Do not use results no longer trusted by policy |

> **Core distinction:** *Unable to verify permission* differs from *verified that permission is absent*. Systems must distinguish these two states to return accurate responses and operate effectively, yet **neither may lead to a privileged action**.

### Distinguishing fail open from availability

An application may lose the ability to serve certain requests when the authorization component experiences an outage. This is a real trade-off between **security** and **availability**, which must be addressed through fault-tolerant architecture rather than dropping permission checks. You can run multiple policy service replicas, monitoring, reasonable timeouts, and cached decisions under explicit validity rules. Never treat "letting every request pass on error" as an acceptable fallback for sensitive data.

Even so, not all controls carry the same risk level. For example, temporarily dropping non-sensitive telemetry when the observability pipeline fails may be an appropriate operational choice. For **authentication, authorization, admin privileges, data access, and critical state-changing operations**, fail open can cause data leaks or unauthorized permission changes. Therefore, every fallback mode must be grounded in threat modeling and the impact of the specific action.

## 2. Three authorization decision states must be explicitly modeled

Reliable authorization design must distinguish at least three outcomes:

1. **ALLOW:** the applicable policy was successfully evaluated and **explicitly permits** the current subject, action, and object.
2. **DENY:** evaluation succeeded and determined the action is **not permitted**.
3. **INDETERMINATE / ERROR:** no reliable conclusion can be reached due to timeouts, misconfiguration, missing required data, unreadable policy, or an unavailable dependency.

Some policy engines also return `NOT_APPLICABLE` when no matching policy exists. Under **default deny**, this state is likewise insufficient to grant permission.

The safety invariant at the enforcement point is:

```text
Execute the operation only when decision == valid ALLOW.
DENY, NOT_APPLICABLE, INDETERMINATE, and ERROR all grant no permission.
```

When building an API, response codes can be distinguished: unauthenticated is typically `401`; authenticated yet denied permission is typically `403`; a required authorization service being unavailable can return `503` (with appropriate retry guidance). Choosing HTTP status codes depends on context, but **status codes do not determine safety**: what matters is that non-`ALLOW` branches return no sensitive data and create no unauthorized side effects.

### Why `False`, `None`, and exceptions cannot be conflated

An authorization API returning a boolean can introduce bugs when developers treat anything other than `False` as allowed:

```python
# Anti-pattern: do not use this pattern in real systems.
try:
    allowed = policy_service.can_read(user_id, document_id)
except TimeoutError:
    allowed = True  # Timeout interpreted as granting permission.

if allowed:
    return download_document(document_id)
```

An explicit `allowed = True` line is not required to create fail open. Other dangerous failure paths include: skipping authorization middleware when a dependency fails to initialize; returning an empty permissions list that the checker treats as "unrestricted"; using a conditional operator defaulting to `allow`; or catching all exceptions and invoking the business handler directly.

A clean API contract should define explicit evaluation outcomes and enforce the rule **only `ALLOW` permits**. Policy service exceptions must be handled as dependency failures, never as allow signals.

## 3. A typical fail open path across trust boundaries

Consider a multi-organization SaaS document store. The API `GET /documents/{id}` takes a logged-in user, queries the policy service to verify read access for the document's tenant, and fetches content from storage.

```mermaid
flowchart LR
    U["User / client"] -->|"GET documentId"| A["Documents API"]
    A -->|"principal, action, resource, tenant"| P["Authorization service"]
    P -->|"ALLOW / DENY / ERROR"| A
    A -->|"Only on valid ALLOW"| S[("Private document store")]
    S -->|"Content"| A
    A -->|"Response"| U
```

**Assets:** private document contents, organization-scoped access rights, and ability to audit who read data. **Trust boundaries:** client → API; API → authorization service; API → storage. Being logged in does not entitle a user in tenant A to read tenant B's documents.

Attack scenario: user A requests a document belonging to B. Normally, the policy service returns `DENY`. While the policy service is unreachable, the API applies a fallback to "avoid disrupting customers" and skips the check. Because the API holds a machine identity with storage read permissions, **it still fetches the document from storage and serves it to A**, even though A is forbidden at the application layer.

Here, fail open is a combined flaw across **error handling** and **infrastructure service permissions**. If the API can read across all tenants, the blast radius can be huge. Restricting storage permissions alone does not replace business-layer authorization, though it limits damage when the API malfunctions.

### Risk chain analysis

| Step | What happens | Meaningful design decision |
| --- | --- | --- |
| 1. Receive request | User controls `documentId` in the URL | Treat `documentId` as untrusted input; look up tenant and owner server-side |
| 2. Authenticate | User token is valid | Authentication **does not** automatically grant access to the document |
| 3. Check permission | Policy service times out | Classify as `INDETERMINATE`; do not convert to `ALLOW` |
| 4. Access storage | API holds machine identity able to read objects | Fetch only after `ALLOW`; restrict the machine identity's scope |
| 5. Return response | Skipping the guard could leak the document | Never return data if permission is unverified |
| 6. Operations | Outage persists; traffic demand grows | Monitor error rates, alert, and restore the authorization service |

One critical point to remember: **unpredictable IDs are not an authorization mechanism**. Even when IDs are random UUIDs, leaked URLs, logs, browser history, or business bugs can expose valid IDs. Authorization must still be evaluated per subject–action–object pair and relevant context.

## 4. Common causes of unintended privilege grants

### 4.1. Timeouts, network failures, and circuit breakers

When a policy service is slow or unresponsive, developers sometimes add `onError => allow` to reduce user-visible errors. A **circuit breaker** opening after too many failures can also cause every request to bypass evaluation if designed carelessly. A circuit breaker only decides whether to call a dependency; **it must never turn an unevaluated request into an allowed request**.

Safe design: bounded timeouts, clear dependency-unavailable responses, retries bounded to processing capacity, fault isolation, and higher policy service availability. For sensitive operations, execute only upon a trustworthy allow decision.

### 4.2. Missing configuration or policies

Example: a new service is deployed without a policy file, without a list of protected endpoints, or unable to determine a resource's tenant. If the system interprets "no deny rule found" as "allow," a packaging error can open access across the board.

Safe design: use **default deny**, validate mandatory configs before serving, declare public actions explicitly, and reject permissioned operations when applicable policies are absent. The list of public endpoints must be intentionally defined; never treat missing annotations or metadata as a "public" signal.

### 4.3. Stale or improperly scoped permission caches

Caching reduces latency and improves fault tolerance, yet an `ALLOW` decision can become wrong after a user's permission is revoked, the user switches tenants, or resource ownership changes. Moreover, a cache key containing only `userId` without `documentId`, `action`, or `tenantId` can reuse permissions across unrelated objects.

Safe design: cache keys bind all required context; decisions carry bounded validity; updates or invalidation run upon permission changes; policy versioning and revocation models are enforced. **Never automatically reuse stale permissions indefinitely** when the policy service fails. If valid cache usage is permitted during dependency outages, explicitly define time limits, action types, sensitivity levels, revocation requirements, and residual risk. For admin actions or highly sensitive data access, fresh evaluation or strict proof of current validity is usually required.

### 4.4. Trusting client-asserted headers or identities

A proxy may attach `X-User-Id` or `X-Role` after authentication. If an external client can send the same header directly to the API without a trust boundary and source verification, the client can claim admin privileges. When a proxy fails or is bypassed, the API might also lack identity info and fall back to an overly high default role.

Safe design: separate headers issued by trusted components from client data; verify source authenticity at service boundaries, strip sensitive client-supplied headers at ingress, and never infer privileges from unverified values.

### 4.5. Overly broad error handling

Code like `except Exception: continue`, `catch (...) { next(); }`, or a generic fallback for all errors can swallow authentication exceptions, timeouts, and programming bugs alike. Middleware that fails during startup yet still lets requests proceed can leave routes served without guards.

Safe design: handle expected error types explicitly; never swallow security errors; fail startup or refuse traffic until critical config is ready. Unknown errors must terminate the request without disclosing data or running unauthorized tasks.

### 4.6. Checking early, acting late in background jobs

A user has permission to enqueue an export job at 10:00, then has permission revoked at 10:05; the worker executes at 10:10. If the worker trusts only an `authorized=true` flag in an unverified message, a revoked permission can continue producing side effects.

Safe design: verify the requester and job scope at intake, protect message integrity, and define **when permissions must be re-evaluated** at execution time, especially for long-running tasks or sensitive exports. Capabilities granted with a time window must have explicit scope, expiration, and revocation rules.

## 5. Designing a fail secure processing flow

The decision diagram below emphasizes the difference between confirmed permission and an indeterminate state:

```mermaid
flowchart TD
    R["Resource access request"] --> I{"Valid identity authenticated?"}
    I -->|"No"| U["No permission granted; 401 or appropriate error"]
    I -->|"Yes"| P["Evaluate policy by subject, action, resource, context"]
    P --> Q{"Evaluation result"}
    Q -->|"Valid ALLOW"| X["Execute action within granted scope"]
    Q -->|"DENY or no matching rule"| F["No permission granted; typically 403"]
    Q -->|"ERROR or INDETERMINATE"| E["No permission granted; dependency error, typically 503"]
    E --> O["Log incident, alert, recover"]
```

### Illustrative code: only `ALLOW` passes the guard

This Python pseudocode focuses on security decisions independent of any specific framework. The goal is keeping the **authorization branch isolated and controlled** before touching storage.

```python
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


def download_document(request, document_id, identity, documents, policy):
    if identity is None or not identity.is_verified:
        raise Unauthorized()  # 401: no valid identity.

    # Fetch metadata, including tenant/resource owner, via internal access path.
    # Metadata must never come from client claims as basis for granting access.
    document = documents.find_metadata(document_id)
    if document is None:
        raise NotFound()

    try:
        decision = policy.evaluate(
            subject=identity.user_id,
            action="document:read",
            resource=document.id,
            tenant=document.tenant_id,
        )
    except PolicyTimeout as exc:
        record_dependency_failure("authorization", exc)
        raise ServiceUnavailable()  # 503: do not disclose data.

    if decision is Decision.DENY:
        raise Forbidden()  # 403: evaluation succeeded and denied.
    if decision is not Decision.ALLOW:
        # Includes INDETERMINATE and any out-of-contract states.
        raise ServiceUnavailable()

    return documents.read_content(document.storage_key)
```

This code illustrates the rule **grant no permission without `ALLOW`**. In a real application, you must handle all other dependency exceptions, verify metadata provenance, avoid leaking document existence via error codes, guard against version/permission changes between check and retrieval, and enforce policy across preview, download, delete, and share endpoints alike. Never use `NotFound` in a way that reveals to an unauthorized caller that a resource exists.

### Additional checkpoints

- **Deny by default:** no matching policy means no permission granted.
- **Least privilege:** service accounts hold no permissions beyond required tasks; constrain resources by tenant or appropriate scope wherever feasible.
- **Defense in depth:** beyond API guards, enforce network policies, storage policies, service-to-service auth, and input validation.
- **Clear failure behavior:** separate `DENY` from `INDETERMINATE` for operational handling without altering the security decision.
- **Race-condition protection:** for sensitive operations, determine when permissions take effect, re-evaluating at execution time or using tightly constrained transactions/capabilities.
- **Controlled availability:** use policy engine replicas, timeouts, health checks, fail-closed circuit breakers, and caching only when validity/revocation requirements are satisfied.

## 6. Security vs. availability trade-offs: do not choose by intuition

Systems always face requirements to keep operating when some components fail. However, **there is no single fallback mode** fit for every action. Classify by sensitivity:

| Action when policy service fails | Target safe behavior | Ability to sustain operation |
| --- | --- | --- |
| Read another tenant's private document | Grant no permission without valid evidence | Return dependency error, safe retry; use cached decision only if validity/revocation policy is met |
| Change admin roles or org-wide permissions | Do not execute without reliable policy evaluation | Pause operation; prioritize policy service recovery |
| Bulk delete or export sensitive data | Do not execute; avoid irreversible side effects | Queue pending tasks under control only if safe and permissions are re-evaluated before execution |
| View intentionally public content | May continue under pre-defined policy without individual authorization | Separate public read paths from per-user permission dependencies while still enforcing public status and data bounds |
| Emit a non-sensitive metric | Accept dropping when metrics system fails if risk-assessed | Decouple observability errors from business paths; do not affect access guards |

For example, an information page **intentionally made public** by its owner can be served over a pre-designed, verified public access path. That is not "fail open" on a private-document endpoint; it is **two distinct access policies**. Never merge public paths and permissioned paths into a fallback like "if policy service fails, treat all documents as public."

When read functionality must persist during dependency outages, the architecture team must specify: when cached decisions are created, maximum lifetime, which tenant/action/resource they bind to, how fast revocations take effect, which data may use cache, and who accepts the residual risk. A **stale allow** is not safe by default merely because it used to be valid.

## 7. Dedicated threat modeling for failure branches

During a secure design review, error paths are often overlooked when teams diagram only the happy path. Add failure branches to data-flow diagrams and answer:

1. **Which asset is being protected?** Personal data, admin privileges, financial data, system configuration, transaction integrity, or availability?
2. **Who controls the inputs?** Can callers flood requests, pick object IDs, overload the policy service, or exploit integration failures?
3. **Where are the trust boundaries?** Client → gateway → API → policy engine → database/storage; which component holds machine privileges exceeding the caller's?
4. **Which failure states occur?** Timeouts, error returns, missing keys/metadata, expired tokens, missing policies, unreachable caches, policy version skew, queue message redelivery?
5. **Does any failure branch have side effects?** Does it read content, export data, send webhooks, assign roles, transition states, or enqueue tasks before authorization is confirmed?
6. **How wide is the blast radius?** One request, an entire tenant, or the entire system? Can a service account access out-of-scope resources?
7. **What evidence proves the design works?** Forced timeout tests, simulated network failures, policy and log checks, revocation simulations, multi-tenant tests?

An architectural decision matrix you can apply immediately:

| Scenario | Deviation to prevent | Control | Verification condition |
| --- | --- | --- | --- |
| Policy engine timeout | API grants read via fallback | Only explicit `ALLOW` permits reading; dependency errors handled separately | Force timeout when account A reads B's doc: zero data bytes returned |
| Policy file missing at deploy | All routes silently become public | Validate mandatory config, default deny | Boot without policy: sensitive operations not served |
| Permission revoked while cache holds `ALLOW` | Former user keeps using revoked privilege | TTL, invalidation/versioning, sensitivity-aligned revocation strategy | After revocation, privilege expires within committed window |
| Worker receives old export message | Job exports data after permission revocation | Re-check permission at execution time, bind job to principal/tenant | Revoke before job runs: no unauthorized export generated |
| Policy engine fails while admin UI keeps broad machine privilege | Broad configuration changes | Admin gateway enforces mandatory guards; IAM restrictions; monitoring | Simulate policy outage and call admin API: no data/permission changes |

## 8. Negative testing and observability to catch fail open

Fail open bugs typically **never show up on the happy path**: every test with a healthy policy service can pass. Thus, test cases must intentionally force dependencies to fail.

### Behavioral test matrix

| Condition | Expectation for authorized operation |
| --- | --- |
| Authorized subject; policy returns valid `ALLOW` | Operation succeeds within granted scope |
| Unauthorized subject; policy returns `DENY` | No data returned, no side effects created |
| No matching rule or tenant undeterminable | No permission granted per `default deny` |
| Policy service times out / loses connection | No permission granted; appropriate dependency error returned |
| Policy service returns malformed payload or invalid decision | Never treat that result as `ALLOW` |
| Permission cache expired or unreadable | Do not self-grant permission; follow designed safe cache rules |
| Permission just revoked | Do not continue allowing beyond accepted validity/revocation window |
| Client supplies role or tenant headers | Never use unverified values as authorization basis |
| Job replayed after permissions changed | Do not create extra unauthorized actions; apply idempotency and timely re-verification |

HTTP or integration tests can follow this structure:

```text
Given: User A lacks permission to read B's document.
And: Policy service is configured to simulate a timeout.
When: A calls GET /documents/{B-id}.
Then: Neither content bytes nor download-granting URLs for B are returned.
And: No unauthorized content-read query is executed.
And: API records the dependency failure using safe operational telemetry.

Given: A user had permission to create an export job, then had permission revoked.
When: Worker processes the job message after the revocation time.
Then: No export artifact is generated if policy requires re-evaluation.
```

Do not assert only HTTP `403` or `503`; measure **actual side effects and data accessed**. An API might return an error yet have already dispatched an export job, written permission updates, or issued an access URL beforehand. For operations with side effects, inspect database, queue, storage, and audit states after injecting faults.

### Useful operational signals

- Rate of policy evaluations returning `ALLOW`, `DENY`, `INDETERMINATE`, timeouts, and errors; broken down by service route or action group appropriately.
- Count of sensitive requests blocked due to policy dependency unavailability, evaluation latency, and circuit breaker state.
- Rate of stale cache hits, permission revocation events, and policy/version sync failures.
- Admin access, permission changes, bulk data exports, and high-consequence flows with sufficient audit trails for investigation.
- Post-deployment changes to fallback configuration, public route lists, and service account permissions.

Logs must aid incident tracing without recording tokens, secrets, document content, or sensitive personal data. Alerts must reach **accountable operators**; a system failing safely due to a broken dependency still requires prompt remediation to restore serviceability.

## 9. Practice exercise: what happens when the permission service goes down?

**Context:** An invoice management app exposes `POST /invoices/{id}/approve`. Only the chief accountant of the matching organization may approve an invoice. The API calls `permissionService.check(user, "approve", invoice)` before updating state. The engineering team proposes: "If the permission service times out, temporarily skip the check so work isn't blocked."

**Tasks:**

1. Identify assets, actors, trust boundaries, and consequences of the proposal.
2. Describe at least three fail open scenarios that could arise, including dependency failure and revoked permissions.
3. Design behavior when policy returns `ALLOW`, `DENY`, timeout, and when no rule matches.
4. Write at least three negative tests, including one verifying the invoice state remains unchanged after an error.
5. Propose measures to improve availability without dropping permission controls.

**Solution guidance:** The asset is the integrity of approval states and each organization's financial data. Regular users or users whose roles were revoked could submit approval requests. Boundaries from client to API and from API to the permission service must be guarded. Skipping the guard on timeout lets users outside the chief accountant role approve invoices. Related risks include stale `ALLOW` caches, inferring roles from client headers, and approval jobs running after role revocation.

Outcome rules: only a valid `ALLOW` updates state; `DENY` and no matching rule do not update; timeouts or indeterminate results likewise do not update, while being logged for recovery. Negative tests: unauthorized role is rejected; on policy timeout, invoice status stays unchanged; after role revocation, requests from that user fail. To sustain availability, add policy service redundancy, improve monitoring, and consider a queued mechanism that re-verifies permissions before execution. **Never treat enqueuing a request as already approved.**

## 10. Anti-fail-open design review checklist

- [ ] Identified operations requiring explicit authorization proof and assets that could be impacted.
- [ ] All sensitive execution flows proceed only upon receiving a trustworthy, properly scoped `ALLOW` decision.
- [ ] `DENY`, missing rules, timeouts, malformed responses, disconnects, and misconfigurations are never interpreted as allow.
- [ ] Middleware, gateways, routes, workers, and service accounts contain no guard-bypass paths when dependencies fail.
- [ ] API separates permission denials from dependency errors to aid operations without leaking data.
- [ ] Cache policies define TTLs, properly scoped keys, and revocation rules matching data sensitivity.
- [ ] Async or long-running operations define rules to re-verify permissions at appropriate points.
- [ ] Machine, network, storage, and tenant privileges are restricted to contain impact if the application layer fails.
- [ ] Fault-injection tests confirm **no data returned and no unauthorized side effects**, even when the authorization service fails.
- [ ] Monitoring, alerting, and recovery plans exist for the authorization component to balance security and availability.

## Conclusion

**Fail open in access control** turns infrastructure outages or indeterminate states into unverified access permissions. It is one of the easiest ways to cause unintended privilege grants, especially when APIs hold machine identities broader than end-user privileges. Designing for **fail secure** establishes a clear boundary: **only a valid `ALLOW` decision may lead to sensitive actions**. Default deny, privilege limits, boundary checks, explicit error handling, and failure-branch testing keep systems protected even when auxiliary components behave unexpectedly.
