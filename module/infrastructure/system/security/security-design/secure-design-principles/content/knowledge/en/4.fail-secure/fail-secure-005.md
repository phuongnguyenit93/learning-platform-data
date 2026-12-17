# Handling Policy Decision Point (PDP) Failures

## 1. Objective: authorization errors must never become access permissions

In a system applying **fail secure**, when the component making authorization decisions fails, the application must uphold its security invariants: data must not be read without authorization, business state must not be altered without permission, and sensitive operations must not execute merely because the system could not verify permitting conditions.

A **Policy Decision Point (PDP)** evaluates an authorization request against policies and returns a decision, such as `Permit` or `Deny`. A **Policy Enforcement Point (PEP)** enforces that decision by allowing or blocking the operation. When the PDP experiences timeouts, disconnects, missing attributes, or inability to evaluate policies, the PEP must handle the outage as pre-designed; **never infer that "no Deny received" means Permit**.

This lesson belongs to the **Fail secure** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, focusing on applying **secure defaults, least privilege, defense in depth, protective error handling**, identifying **trust boundaries**, reducing attack surface, and evaluating architectural decisions before deployment.

After completing this lesson, you can:

- Explain the roles of the PDP, PEP, and policy attribute sources in an access decision.
- Distinguish a valid denial decision from technical failures, non-applicable results, and indeterminate decisions.
- Design handling paths for `timeout`, network failures, policy errors, missing data, and malformed responses that **grant no permissions**.
- Define conditions for caching, degraded modes, and emergency access without unintentionally creating authorization bypasses.
- Design fault tests, operational observability, and verifiable acceptance criteria.

## 2. Where does the PDP sit in an access control architecture?

In a decoupled authorization model, the following roles commonly exist:

| Component | Responsibility | What not to confuse |
| --- | --- | --- |
| **PEP** (Policy Enforcement Point) | Blocks or allows actual execution after receiving a valid decision | PEP must never turn a PDP failure into `Permit` |
| **PDP** (Policy Decision Point) | Evaluates policy by caller, action, resource, context | PDP decides, yet cannot prevent an API from writing data if the PEP bypasses it |
| **PIP** (Policy Information Point) | Supplies trusted attributes for decisions: roles, tenant, ownership, resource state | Unverified client-sent attributes do not automatically become trusted sources |
| **PAP** (Policy Administration Point) | Manages and distributes policies, versions, approval workflows | Policy changes must be controlled; an unloaded policy file is no excuse to skip checks |

```mermaid
flowchart LR
    U[User or service] --> API[API / PEP]
    API -->|subject, action, resource, context| PDP[PDP]
    PDP <-->|Trusted attributes| PIP[PIP]
    PAP[PAP / approved policies] --> PDP
    PDP -->|Permit / Deny / NotApplicable / Error| API
    API -->|Only on valid Permit| B[(Business operation)]
    API -->|All other cases| X[Deny operation / report appropriate error]
```

**Critical trust boundaries** sit between incoming requests and the PEP, PEP and PDP, PDP and PIP, and PEP and business data. Having TLS or residing inside an internal network does not automatically guarantee an authorization response matches the current action and object. The PEP must know which request a response belongs to, which trusted source sent it, whether it remains valid, and whether execution conditions are satisfied.

**End-to-end example:** a multi-tenant order management system exposes `POST /orders/{id}/refund`. Support staff may refund only orders in their own tenant, provided they hold `orders.refund`, the amount falls within approved limits, and the order status allows refunds. The PEP requires the PDP to verify these conditions before issuing a refund command. If the PDP is silent, lacks `tenant_id`, or returns an unparseable result, the API must not issue the refund command.

## 3. Distinguishing four logical outcomes of policy evaluation

Some policy engines support outcomes similar to `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`; exact names and semantics depend on the technology. This lesson uses them as a **conceptual model** for PEP design.

| Outcome | Meaning at the decision layer | Does PEP execute the protected action? | Handling direction |
| --- | --- | --- | --- |
| **Permit** | A matching allow policy applies and required conditions hold | **Yes**, if response is valid, matches request, and mandatory obligations are satisfied | Proceed strictly within granted scope |
| **Deny** | Policy determines the caller is not permitted | **No** | Controlled rejection |
| **NotApplicable** | No rule applies | **No** | Deny by default; review for missing rules if needed |
| **Indeterminate** | Unable to conclude due to missing data or evaluation failure | **No** | Reject operation; log and remediate failure |

Beyond those four outcomes, scenarios like HTTP timeouts, closed connections, invalid response schemas, invalid response signatures/origins, or missing mandatory constraints must all yield **no usable Permit decision**.

Core enforcement rule:

```text
permit_to_execute =
    authenticated_request
    AND trustworthy_request_attributes
    AND valid_pdp_response_for_exact_request
    AND decision == Permit
    AND all_required_constraints_and_obligations_satisfied

if NOT permit_to_execute:
    do_not_perform_protected_operation
```

Subtle distinction: **"granting no permission" need not return the same HTTP code**. The PEP can return `403 Forbidden` on a valid policy denial, versus `503 Service Unavailable` during a PDP disruption. Even with different error codes, **the protected business effect still does not occur**. When the caller cannot be authenticated, `401 Unauthorized` typically applies. An API may use `404 Not Found` by policy to conceal resource existence; this choice must stay consistent and avoid leaking information elsewhere.

## 4. Build a failure table before writing code

Without defining beforehand how an application reacts when the PDP cannot operate, a convenient `except` block can accidentally wipe out the protection layer. Design a failure table alongside the access policy.

| Failure category | Practical examples | Risk if mishandled | Expected behavior |
| --- | --- | --- | --- |
| **Connectivity** | PDP network down, DNS failure, TLS unverifiable | PEP skips check to "keep service running" | Grant no permission; report dependency outage |
| **Timing** | PDP responds past time threshold | PEP treats slowness as `Permit` or waits forever | Bound timeouts; do not execute when expired |
| **Evaluation** | Policy syntax error, no valid policy bundle | Old rules replaced by default wildcard | Grant no permission; alert on config error |
| **Input data** | Missing role, tenant, owner, resource state | Falls back to broader values or default tenant | Grant no permission for actions needing that attribute |
| **Response** | Malformed JSON, `decision: null`, unknown value | Checks `decision != Deny` and allows | Accept only schema-valid, request-matched `Permit` |
| **Context** | Response for request A attached to request B | Valid decision applied to wrong subject or object | Verify request ID/bindings, scope, and response validity |
| **Cache** | Old `Permit` remains after user privilege revocation | Continues granting from invalid cache | Design invalidation, TTL, and sensitivity-matched usage rules |
| **Obligations** | PDP returns `Permit` requiring step-up auth or data masking, but PEP cannot enforce it | Allows beyond what policy intended | Do not proceed if mandatory obligations remain unfulfilled |
| **Deployment** | PDP and PEP run incompatible schema/policy versions | Misinterprets an outcome | Reject incompatible responses; synchronize versions |

A policy failure must be recorded separately from a user genuinely lacking permission. That classification tells operations when to fix configuration, restore infrastructure, or investigate attacks without temporarily widening privileges.

## 5. Designing a fail secure PDP-failure handler in the PEP

Minimum technical requirements for the policy enforcement point:

1. Authenticate the caller and resolve critical resource/attribute values from trusted sources before deciding permissions.
2. Construct PDP requests with complete `subject`, `action`, `resource`, `tenant`, `context`, and correlation identifiers if supported by the protocol.
3. Enforce **finite timeouts** and bounded retries to avoid infinite waits or cascading overload.
4. Accept only an **explicit `Permit`** from a verified PDP origin with schema-valid, request-matched, protocol-version-compatible responses.
5. Verify mandatory conditions/obligations in the response before executing the operation.
6. Deny whenever no valid `Permit` exists, while emitting safe operational signals on failure.
7. Guarantee no data modifications, event emissions, or payment system calls happen **before** authorization succeeds.

### Python pseudocode example

```python
from enum import Enum


class Decision(Enum):
    PERMIT = "Permit"
    DENY = "Deny"
    NOT_APPLICABLE = "NotApplicable"
    INDETERMINATE = "Indeterminate"


def authorize_refund(actor, order, amount, pdp_client):
    # actor data comes from server-side authentication;
    # order comes from a trusted data store, not the client body.
    if actor is None or not actor.authenticated:
        return False, "unauthenticated"
    if order is None or actor.tenant_id is None:
        return False, "missing_context"
    if actor.tenant_id != order.tenant_id or amount <= 0:
        return False, "scope_mismatch"

    authorization_request = {
        "subject": actor.id,
        "action": "orders.refund",
        "resource": order.id,
        "tenant": order.tenant_id,
        "amount": amount,
        "order_status": order.status,
    }

    try:
        # PDP contract must define timeouts and result verification.
        result = pdp_client.evaluate(authorization_request, timeout_ms=250)
    except (TimeoutError, ConnectionError, ValueError):
        # Record metrics/alerts at the appropriate layer; avoid logging secrets.
        return False, "pdp_unavailable"

    if not valid_response_for_request(result, authorization_request):
        return False, "invalid_pdp_response"
    if result.decision != Decision.PERMIT:
        return False, "not_permitted"
    if not required_obligations_satisfied(result, actor, order):
        return False, "unsatisfied_obligation"

    return True, "permitted"


def refund_handler(request, order_id, amount):
    actor = authenticated_principal(request)
    order = order_repository.find(order_id)
    allowed, reason = authorize_refund(actor, order, amount, pdp_client)

    if not allowed:
        # map_error_to_http_status separates permission denials from PDP outages,
        # but in every case no refund command is issued.
        return response(map_error_to_http_status(reason))

    # Actual execution must enforce state transitions, amount limits,
    # transaction consistency, and duplicate protection at the business layer.
    return execute_refund_with_business_invariants(order, amount)
```

This is **design-learning pseudocode**, not a complete PDP SDK: `valid_response_for_request`, `required_obligations_satisfied`, `map_error_to_http_status`, authentication, and refund execution must be implemented per context. The `250 ms` timeout is purely illustrative; real thresholds depend on latency budgets and system characteristics and must be measured and tested. Never catch all exceptions and secretly return `Permit`; let unexpected errors be handled at a safe boundary, logged properly, and prevented from running sensitive tasks.

### Anti-patterns to eliminate

```python
# WRONG: missing PDP response interpreted as allow.
decision = pdp_client.evaluate(...) or "Permit"

# WRONG: blocks only Deny; every other outcome is permitted.
if decision != "Deny":
    execute_sensitive_action()

# WRONG: error response bypasses all checks.
try:
    decision = pdp_client.evaluate(...)
except Exception:
    decision = "Permit"
```

The right approach **accepts solely a valid allow decision**, and **separates infrastructure errors from insufficient user permissions in operational telemetry**, even though both block the operation.

## 6. Caching permission decisions: protecting availability without breaking revocation

Caching can keep a system processing requests during transient PDP outages; however, **a cached `Permit` is not inherently safe when policies, users, or resources have changed**.

Example: an employee is granted refund permission at 09:00, then has that permission revoked at 09:05. If a cached `Permit` lasts one hour, the system could continue allowing refunds despite the revocation. Improper caching can produce "fail open" even when code explicitly checks `Permit`.

When evaluating caching, answer clearly:

| Design question | Security significance |
| --- | --- |
| What comprises the cache key? | Must bind identity, tenant, action, resource, relevant context attributes, and policy version; avoid reusing one request's outcome for another |
| When does a decision expire? | Must have an explicit lifetime; validity depends on impact if permissions change |
| How are revocations handled? | Requires refresh or invalidation mechanisms matching revocation requirements; define maximum validity windows |
| Which conditions invalidate cache? | Changes to ownership, tenant, order state, amount, policy, or identity can render stale decisions wrong |
| May cache be used when PDP dies? | Only when explicitly approved by architecture for that operation class, with trustworthy cache entries valid across all constraints |

**For high-risk operations** such as refunds, admin privilege changes, or sensitive data exports, the safe choice typically requires a fresh valid decision and **refuses old `Permit` entries as a rescue fallback unless validity is proven**. For lower-risk tasks, caching may follow an approved risk policy with verified scope, expiration, and invalidation.

Cached `Deny` entries can block valid users shortly after they receive permissions, creating an availability issue; this also requires design, though it does not create unauthorized grants. The goal is defining policy consistency accurately and bounding operational impact.

## 7. Retries, circuit breakers, and degraded modes

During a PDP outage, thousands of PEPs retrying simultaneously can worsen the incident. **Retries, timeouts, and circuit breakers** aid stability, yet **never alter authorization conditions**.

- **Finite timeouts:** PEPs enforce waiting limits within request latency budgets; expiration blocks the protected operation.
- **Bounded retries:** retry only when sensible, with backoff and jitter if needed; policy evaluation calls should create no business side effects. Never wait indefinitely fishing for a desired decision.
- **Circuit breakers:** when the PDP fails continuously, the PEP pauses calls for a defined window to avoid cascading failures, returning service-unavailable for PDP-dependent actions. **An open circuit never equals Permit**.
- **Bulkheads / resource limits:** isolate PDP query load so authorization outages do not exhaust total system resources.
- **Recovery:** re-verify availability, policy/version, attributes, and valid responses before restoring normal traffic.

Certain actions may continue in **degraded mode** if covered by **an independent, specific, and safe allow policy**. For instance, public guide content may be served via a route marked public that does not depend on the PDP. Conversely, `POST /orders/{id}/refund` must halt without a valid authorization decision.

Never design a global flag like `AUTHORIZATION_DISABLED=true` for "firefighting." Such a flag opens permissions across sensitive endpoints and creates a new attack surface.

### When queues or workflows cannot run immediately

For asynchronous tasks, **accepting a request into a queue is not equivalent to permission to execute it later**. If permissions can be revoked or resource state can change while queued, the processor must verify current permissions or valid authorization proof at execution time per the chosen model. Never assume `Permit` at enqueue time remains sufficient later.

For operations modifying funds or critical state, also design idempotency, transaction constraints, and business rules to curb duplicate retries or replays. These supplement authorization rather than replacing it.

## 8. Break-glass emergency access must be explicitly designed

Some systems require emergency access when the primary authorization service fails. This must be a **pre-approved fallback privilege path**, not an `except` branch granting self-approval.

Common requirements include: dedicated strictly controlled accounts; strong authentication; minimal possible privileges; short expiration; documented reason and approvers if required by process; audit trails; immediate usage alerts; automatic revocation and post-incident review. Avoid shared uncontrolled admin accounts or permitting all users when the PDP breaks.

For systems where no safe fallback privilege path can be maintained, **halting sensitive operations** is a sound design decision. Operational recovery scenarios must be built and rehearsed beforehand.

## 9. Attack surface reduction and defense in depth around the PDP

Centralizing authorization simplifies policy management but makes the PDP a critical component needing protection. Design teams should:

1. **Restrict PDP callers:** permit only authorized workloads, enforce service-to-service authentication, and keep admin interfaces and unnecessary internal endpoints off public exposure.
2. **Restrict policy management privileges:** separate permissions for editing, approving, and deploying policies; record versions; disallow modifying sensitive policies through debug paths.
3. **Verify attribute sources:** PIPs supply trusted attributes; control read permissions on attribute data; never treat unverified headers/claims as authoritative.
4. **Restrict PEP and business service privileges:** DB accounts or payment processors hold only necessary permissions; if PEP logic fails, data-layer permissions and business invariants still limit damage.
5. **Minimize responses and logs:** pass only attributes required for decisions; avoid returning internal policies, tokens, secrets, or unnecessary personal data to clients/logs.
6. **Monitor integrity and versioning:** control policy content, distribution channels, and PEP/PDP schema compatibility to prevent "policy drift."

A healthy PDP cannot compensate for a flawed PEP; a strict PEP reading `tenant_id` from a client-editable parameter can still make wrong decisions. **Defense in depth** requires proper enforcement, trustworthy attribute inputs, and least-privilege scopes together.

## 10. Operational observability when the PDP fails

A fail secure design must be **observable** and **recoverable**. If every error becomes a generic "Access denied" message, operators struggle to tell policy blocks apart from infrastructure failures.

Useful signals:

| Signal | Helps answer what? | Notes |
| --- | --- | --- |
| Rates of `Permit`, `Deny`, `NotApplicable`, `Indeterminate` | Did policy change abruptly or does a route lack rules? | Break down by service/action at appropriate sensitivity granularity |
| Timeouts, network errors, schema errors, policy load errors | Are the PDP/PIP having technical issues? | Use clear failure codes; never log secrets |
| PDP latency (p50/p95/p99) | Risk of exceeding request processing budgets? | Set alerts matching application characteristics |
| Requests rejected due to PDP unavailability | Impact on users and business | Never treat this as proof users lack permissions |
| Policy version, update timestamp | Version skew between deployment and cache? | Restrict who can view detailed config |
| Circuit breaker and cache status | Relying on stale cache or pausing PDP calls? | Track expiration, cache hit rates, and revocations |
| Break-glass usage counts | Unexpected exception access? | Alert promptly and review per process |

**Safe event schema example:** `timestamp`, `service`, `endpoint_class`, `action`, `decision_category`, `failure_type`, `policy_version`, `correlation_id`, `latency_ms`. Avoid logging raw tokens, sensitive account info, document contents, or unnecessary payment parameters. Protect the logging pipeline and enforce retention limits.

For user responses, choose clear yet restrained wording: "Temporarily unable to process request, please try again" when the PDP disconnects; never expose policy contents or internal system diagrams.

## 11. Testing: proving "PDP failure → zero unauthorized impact"

Checking HTTP status codes alone is insufficient. For `refund`, verify **no refund command is issued**, **order state does not change**, **no success event is emitted**, and **no data leaks** unless the PDP returns a valid `Permit`.

| Case ID | Fault injected into test environment | Outcome to verify |
| --- | --- | --- |
| T01 | PDP returns `Permit`, valid request, full conditions | Valid refund flow runs properly within business bounds |
| T02 | PDP returns `Deny` | No refund; denial response per API contract |
| T03 | PDP returns `NotApplicable` | No refund even without an explicit deny rule |
| T04 | PDP returns `Indeterminate` | No refund; failure classified accurately |
| T05 | PDP times out or disconnects | No refund; finite timeout, no infinite wait |
| T06 | PDP returns schema-invalid JSON or unknown decision value | No refund; never inferred as Permit |
| T07 | PIP missing required `tenant_id`, owner, or role | No refund; appropriate attribute error logged |
| T08 | PDP response for request A misbound to request B | Wrong-context response not applied to B |
| T09 | Cached `Permit` expired | No refund based on that cache entry |
| T10 | Permission revoked or policy changed while cache holds data | Invalidated decisions not used beyond revocation commitment |
| T11 | PDP returns `Permit` yet mandatory obligation not met | No refund until obligation is satisfied |
| T12 | Circuit breaker open | PDP not bypassed; appropriate operational error returned |
| T13 | Approved public endpoint independent of PDP | Returns only defined public resources without expanding to other APIs |
| T14 | Queued write action whose permission expired before execution | Not executed without valid authorization proof per approved model |
| T15 | Incompatible policy/schema version change | Untrusted decisions rejected; alerts emitted |
| T16 | PDP returns to healthy operation | Protected actions resume only when authorization succeeds under current policy |

During intentional fault injection, isolate the environment and observe downstream dependencies too. PDP failures can increase retries, exhaust connection pools, and impact unrelated routes if the PEP lacks resource limits. Specifically inspect writes that might trigger before receiving a decision or repeat after retries.

## 12. Practice: designing a plan for PDP unavailability

### Problem statement

An e-commerce platform uses a shared PDP across three tasks:

- `GET /catalog/public`: view published products, public under an approved policy.
- `GET /orders/{id}`: view an order belonging to the matching customer or assigned staff.
- `POST /orders/{id}/refund`: issue refunds, requiring permissions, monetary limits, and order status conditions.

The system calls the PDP over the network. Operations reports that when the PDP times out, the API uses logic equivalent to `except TimeoutError: return True` to avoid frustrating users. Consequently, during PDP outages, unauthorized users can view orders or trigger refunds.

### Tasks

1. **Draw a trust boundary diagram**: client, API/PEP, PDP, attribute source/PIP, order system, and payment processor. Indicate which data must come from the server side.
2. **Define a decision table** for `Permit`, `Deny`, `NotApplicable`, `Indeterminate`, timeout, and invalid responses; list business impact and expected error codes per row.
3. **Fix the pseudocode** so only a context-matched `Permit` allows protected actions. PDP failures must never emit refund commands.
4. **Build a degradation policy**: public catalog resources may continue serving independently within approved bounds; order views and refunds are blocked when authorization proof is missing. Explain why the two task groups are handled differently.
5. **Design caching**: state whether `Permit` caching is used, for which task types, cache keys, lifetimes, invalidation rules, and permission revocation commitments.
6. **Create an operations plan**: finite timeouts, bounded retries, circuit breakers, alerts, recovery procedures, accountable owners, and conditions to resume service.
7. **Write at least six tests**: valid Permit; Deny; timeout; missing tenant; expired Permit cache; and verifying no refund success event fires on PDP failure.

### Deliverables and completion criteria

Submissions must include **a flow diagram, decision table, pseudocode, failure table, cache/degradation plan, test scenarios, and an architecture decision record**. Explicitly state **residual risks** (such as stale cache data, delayed policy distribution, or disputed business executions) and evidence required for deployment approval.

An acceptable plan must demonstrate: under any PDP error or unverified info, **zero unauthorized business effects occur**; authorized operations work normally when the PDP is healthy; incidents are detected with a clear recovery path.

## 13. Pre-deployment architecture review checklist

- [ ] PEP enforces permissions before all sensitive effects and contains no PDP-error bypass branches.
- [ ] Only valid, context-matched, version-matched, obligation-complete `Permit` decisions execute.
- [ ] `Deny`, `NotApplicable`, `Indeterminate`, timeouts, network errors, and schema-invalid responses grant zero permissions.
- [ ] Finite timeouts, bounded retries, circuit breakers, and appropriate recovery procedures exist.
- [ ] Caller, tenant, owner, and resource state data come from trusted sources with mandatory validation.
- [ ] Cached `Permit` entries (if used) have full scope, expiration, revocation mechanisms, and clear risk assessments.
- [ ] Public routes or degraded modes are explicitly permitted; no global authorization-disable flag exists.
- [ ] Access to the PDP, policies, and attribute sources is protected; service accounts follow least privilege.
- [ ] Logs and alerts separate PDP outages from permission denials without leaking secrets.
- [ ] Fault-injection tests verify DB state, queue messages, and outbound calls during PDP failures.
- [ ] Emergency access (if present) is controlled, audited, bounded, and revoked.
- [ ] Architectural decisions document trade-offs among availability, latency, authorization consistency, and security impact, with designated approvers.

## 14. Self-check questions

1. Why is `if decision != "Deny"` a more dangerous permission check than `if decision == "Permit"`?
2. If the PDP times out, what differs between **denying the action** and **returning HTTP 403**? When is 503 appropriate?
3. Is a cached `Permit` within its TTL always safe if the employee's privilege was just revoked or the order changed tenants?
4. Why is catching PDP errors and allowing everything not a viable solution for system availability?
5. When may public content continue being served while the PDP is experiencing an outage? What upfront design conditions are required?
6. Why do tests checking only HTTP 403/503 fail to prove an application handles PDP errors safely?
7. What should the PEP do if the PDP returns `Permit` accompanied by a data-masking or step-up authentication obligation that the PEP cannot enforce?

**Conclusion:** PDP failures are expected scenarios to design for, not exceptions justifying skipped checks. The PEP executes an action only after receiving a trustworthy, properly scoped, and still-valid `Permit` decision. Whenever authorization cannot be confirmed, the system stays in a safe state, surfaces appropriate errors, and executes verified recovery mechanisms.
