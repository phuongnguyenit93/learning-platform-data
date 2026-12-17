# When Simplification Loses Controls

## 1. Economy of Mechanism Does Not Mean Dropping Protection

**Economy of mechanism** is a secure design principle encouraging security mechanisms that are **simple, compact, easy to understand, easy to test, and low in unnecessary state**. The more processing branches, exceptions, configuration paths, and duplicated logic a system has, the harder it becomes to evaluate every path it can take.

However, "less code" does not automatically mean "more secure." A team can condense 50 lines of authorization logic into one role check yet accidentally drop checks for **correct tenant**, **correct resource**, **valid state**, or **active permission**. The design looks cleaner on the surface while **security properties are no longer preserved**.

In this lesson, a **control** is a protective measure acting directly against a specific threat or security invariant: authenticating identity, checking per-resource permissions, verifying webhook origins, separating admin rights, network segmentation, input validation, signature verification, encryption, or preventing duplicate effects. Controls can live in code, policies, infrastructure, or operational procedures—not necessarily in a standalone function.

The topic **"When Simplification Loses Controls"** belongs to the **Economy of mechanism** chapter of module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. This lesson connects directly to **least privilege**, **secure defaults**, **defense in depth**, **fail securely**, **trust boundaries**, **minimizing the attack surface**, and **evaluating architectures before implementation**.

After studying this lesson, you will be able to:

1. Distinguish **removing pointless complexity** from **removing a required security property**.
2. Locate hidden controls in legacy code, configurations, or infrastructure layers before refactoring.
3. Build invariant lists and control–threat–boundary mappings to evaluate changes.
4. Design shared mechanisms that preserve checks across **subject, action, resource, and context**.
5. Spot lost controls across failure paths, queues, caches, new endpoints, or direct call flows.
6. Write test suites and ADRs proving a simpler approach **does not degrade required protection**.

## 2. Two Different Interpretations of "Simpler"

For example, a multi-tenant order management platform has a refund flow:

- Users must be authenticated.
- Only staff with refund permission may submit requests.
- Staff may operate only on assigned tenants.
- Orders must be in a refundable state and amounts within limits.
- Payment commands must never be issued twice for the same request.

If every endpoint copies check logic, the codebase develops duplicates prone to drift. **Centralizing shared checks** is a positive form of simplification. Yet replacing everything with "anyone with the support role can refund" cuts line count **by dropping protection**.

| Characteristic | Controlled Simplification | Simplification That Loses Controls |
| --- | --- | --- |
| Goal | Cut duplication, remove needless branches, unify policies | Cut steps, latency, or code volume by skipping checks |
| Behavior when unauthorized | Still denies by default | Can pass through because rules were removed |
| Trust boundaries | Retains appropriate control enforcement at boundaries | Relies on assuming "an earlier layer already checked" |
| Resource checks | Preserves tenant, ownership, state, and scope conditions | Checks only a broad generic role |
| Failure scenarios | Still blocks sensitive operations when unverifiable | Timeouts, missing config, or exceptions become bypasses |
| Acceptance evidence | Tests valid rights, denied rights, and failures; compares invariants | Tests only happy path and response time |

**Rule to remember:** minimize **enforcement mechanics** without minimizing **security requirements**. A truly redundant control can be removed, yet only after proving it provides no independent protection the organization still needs.

### Why "Another Layer Already Checked" Is Not Enough

Suppose the gateway validates tokens and checks that the caller holds the **support** role. The refund service used to additionally verify tenant and dollar limits. If service checks are deleted to save overhead, the following can happen:

- A new route bypasses the old gateway.
- An internal workload holds a valid token yet is not allowed to refund this customer.
- The gateway knows only roles, not current order state.
- Gateway policies or routing get misconfigured.
- An attacker uses a support account to swap **order_id** to another tenant.

These are not identical checks: **edge authentication/role checks** and **business-object authorization** are distinct obligations.

## 3. Start from Invariants, Not Lines of Code

A **security invariant** is a condition that must always hold across critical execution paths, including failures and unexpected call flows. Before simplifying, write down the invariants the system must uphold.

Example for an order service:

| ID | Invariant | Controls Maintaining It |
| --- | --- | --- |
| I-01 | Never accept protected operations from unauthenticated identities | Trusted token/session verification |
| I-02 | Never view/edit orders outside tenant and ownership/assignment | Per-resource authorization checks in service |
| I-03 | Never refund if order state or amount is invalid | Business and transactional invariant checks |
| I-04 | Never create two refund orders from re-sending the same request | Idempotency keys, state constraints, reconciliation |
| I-05 | When policy or attribute sources fail, never auto-grant access | Default deny, fail-secure handling |
| I-06 | Never connect to payment providers using privileges beyond purpose | Service identity, minimal network and API rights |
| I-07 | Never leak sensitive data through error messages or logs | Standardized error mapping and log access controls |

Every invariant needs a **verification path**. If a refactor proposal cannot point to where each invariant holds and what evidence proves it, the simplification is not ready to deploy.

### Mapping Threat → Control → Evidence

| Threat | Relevant Control | Concrete Evidence Required |
| --- | --- | --- |
| Customer A alters ID to read B's order | Resource and tenant authorization | Cross-tenant test returns no data |
| Support staff exceeds refund limit | Limits by role, amount, order state | Over-limit test emits no payment command |
| Valid token yet permission revoked | Permission validity checks and revocation/cache rules | Test with stale grant against current policy |
| Queue duplicates a refund event | Idempotent consumer or destination constraints | Reprocessing same event creates no duplicate refund |
| Policy engine timeout | Default deny and incident signal | Operation blocked; error metric recorded |
| Compromised service queries DB out of scope | Minimal data/workload privileges | Test using under-privileged workload identity |

When removing a control because "another control exists," verify whether they actually counter **the same threat** across **the same data scope**, **the same failure states**, and **the same enforcement point**. Comparing names like "auth check" alone is misleading.

## 4. Map Trust Boundaries Before Consolidating Controls

An optimization can reduce boxes on a diagram while opening an unchecked call path at another boundary.

~~~mermaid
flowchart LR
    U[Customer / staff] -->|B1: Internet to edge| G[API Gateway: authentication]
    G -->|B2: edge to service| O[Order Service: per-order authorization]
    O -->|B3: service to data| DB[(Orders DB)]
    O -->|B3: external side effect| PAY[Payment Provider]
    Q[Queue / worker] -->|B4: async into business logic| O
~~~

Points to mark:

1. **B1 – Client → Gateway:** requests, tokens, parameters, untrusted inputs. Gateway verifies source or identity per contract.
2. **B2 – Gateway → Service:** even arriving internally, the service must still check permissions **on the specific order** and verify caller origin. Gateway permissions may only be coarse preconditions.
3. **B3 – Service → Data/partner:** DB accounts and payment credentials are permitted only needed business operations; state must stay consistent.
4. **B4 – Queue/Job → Service:** messages may be stale, duplicated, have permissions changed while queued, or come from a faulty producer. Never treat "checked at enqueue time" as perpetual proof.

**Centralizing mechanics** can cut code across services, yet **enforcement points blocking actions** must stay in place. For example, move authorization logic into a shared library or service while Order Service still **calls and obeys the outcome** before touching the DB or issuing refunds. A policy engine without a reliable business-layer PEP cannot protect data on its own.

### "One Single Place" Does Not Always Mean "One Single Layer"

A *single source of truth* for **policy definitions** stops API drift. Yet it does not require only one layer checking everything:

- Gateway handles authentication, rate limits, and network rules.
- Services enforce tenant and business-object authorization.
- Databases enforce least-privilege workload access and consistency constraints.
- Target systems verify limits, signatures, or idempotency as appropriate.

Layers can share policies, identities, and test harnesses while preserving **irreplaceable obligations**.

## 5. Controls Commonly Lost During a "Cleanup"

| Proposed Change | Short-Term Benefit | Control Potentially Lost | What to Keep or Substitute? |
| --- | --- | --- | --- |
| Drop resource authorization in service; trust gateway | Fewer policy calls | Tenant, owner, and object state checks | PEP inside service using shared policy |
| Collapse all roles into admin/user | Simpler role model | Separation of privileges and job scope | Minimal roles plus ABAC/relationships as needed |
| Delete schema checks because "frontend validates" | Less backend code | Untrusted-data validation boundary | Server-side schema validation at entry points |
| Drop webhook signature checks because IP allowlist exists | Saves crypto/secret work | Source authenticity and message integrity | Combine signature verification and network controls per design |
| Share one service account across services | Easier credential issuance | Per-workload privilege bounds, source traceability | Separate workload identities and least privilege |
| Drop transactions or idempotency since "retries are rare" | Simpler, faster flow | Duplicate prevention, state invariant protection | Data constraints and proper idempotent handling |
| Strip sensitive-event audits due to log volume | Less storage used | Traceability, abuse detection, audit compliance | Minimal structured audits limiting sensitive payloads |
| Default to allow when policy disconnects | Fewer 503 errors | Default deny / fail-secure behavior | Block protected action unless `Permit` is verified |
| Cache permissions indefinitely | Lower latency | Effective revocation and current state | TTL, invalidation, and checks aligned with sensitivity |
| Merge approval and execution into one step | Fewer ops steps | Separation of duties for high-risk actions | Maker–checker workflow, independence guards, and audits |
| Delete network policies because auth exists | Fewer network rules | Reachability limits and blast-radius containment | Allow only needed paths, sources, and ports |
| Collapse all exceptions into a success branch | Less error code | Reason-specific blocking, error reporting obligations | Typed error handling that never defaults to granting |

Not every control above is mandatory for every feature. For example, a public endpoint designed to return public content needs no user account check; **public scope must be explicitly defined**. What deserves criticism is **dropping a needed security requirement solely to shorten code**.

## 6. Case Study: Refund Authorization Refactor Dropping Tenant Guard

### Before Change

The system receives refund requests. After gateway authentication and role checks, the service also verifies the order exists, shares the tenant, grants order-level permission, satisfies state, and fits refund limits before issuing payment commands.

~~~python
# Illustrative code: dependencies must be implemented for real systems.
def refund_order(actor, order_id, amount):
    if not actor or not actor.authenticated:
        return deny("unauthenticated")
    order = order_repository.get_by_id(order_id)
    if order is None:
        return deny("not_found")
    if actor.tenant_id != order.tenant_id:
        return deny("cross_tenant")
    if not authorization.can(
        actor, "orders.refund", order
    ):
        return deny("insufficient_scope")
    if not is_refundable(order, amount):
        return deny("invalid_business_state")
    return execute_refund_with_consistency_guards(order, amount)
~~~

### After Flawed Change

An optimization argued the gateway already checked roles, so the service only needed:

~~~python
# WRONG: Role does not replace permission on the specific order.
def refund_order(actor, order_id, amount):
    if actor.role == "support":
        return payment_provider.refund(order_id, amount)
    return deny("not_support")
~~~

The snippet is shorter, yet lost multiple obligations:

- **No resource verification:** actor can pass an order ID from another tenant.
- **No action/scope permission check:** support does not mean permission to refund every order.
- **No state or amount check:** can refund repeatedly or exceed limits.
- **No trust boundary checks:** `actor` and `order_id` may not match verified server identity and records.
- **No fail-secure policy handling:** drops required policy dependencies completely.
- **No external side-effect protection:** issues payment commands without consistency or idempotency checks.

### Proper Simplification Approach

Instead of copying conditions into each endpoint, build a **shared authorization checkpoint** with a clear contract. The service still invokes that checkpoint and business execution still validates state and consistency.

~~~python
def refund_order(actor, order_id, amount):
    order = order_repository.get_by_id(order_id)
    try:
        decision = refund_policy.evaluate(
            principal=actor,
            action="orders.refund",
            resource=order,
            context={"amount": amount},
        )
    except (TimeoutError, ConnectionError, ValueError):
        return deny_without_side_effect()
    if decision != "Permit":
        return deny_without_side_effect()
    return execute_refund_with_consistency_guards(order, amount)
~~~

**The `refund_policy` contract must enforce** authenticated identity, tenant, resource permission, relevant state/limits, and return denial when data is missing or errors occur. It must never default-permit null orders or indeterminate outcomes. At execution, the transaction layer must still prevent concurrent state mutations and duplicate commands. When splitting duties between policy and business layers, document what each layer checks so no gaps appear.

**Real benefit:** endpoints share permission vocabulary and consistent policies; reviewers have fewer differing mechanisms to verify, while **invariants remain intact**.

## 7. Four Types of "Duplicate Controls" That Should Not Be Equated

When a refactor tries removing two similar-looking steps, check whether they are truly **the same control** underneath. A system may intentionally check twice because each check sits at a different boundary, addresses a different failure mode, or uses different data sources.

| Type | Characteristics | How Can It Be Simplified? |
| --- | --- | --- |
| **Same-obligation duplication at same boundary** | Two code blocks check the same permission condition, same source, at the same enforcement point | Merge into one function with clear contract and tests |
| **Two controls protecting different obligations** | Gateway authenticates; service authorizes resources | Do not delete one layer just because both are called "auth"; share common helpers where sensible |
| **Intentional defense in depth** | API checks tenant; DB enforces privileges or RLS | Policy can be unified, yet keep independent layers per threat model |
| **Compensating or interim controls** | Temporary guard mitigating risk in a weak component | Remove only after root cause is fixed and residual risk is accepted |

Two controls are equivalent **only when** proven to share purpose and trusted inputs, handle identical error cases, cover identical access paths, and provide no valuable **independent blocking capability**.

### Challenge Questions for Every Control Targeted for Removal

1. Which **asset, action, and property** does this control protect?
2. At which **boundary** does it enforce? Can any path bypass that boundary?
3. If a component or identity is compromised, will remaining controls still contain impact?
4. When policy, attribute data, keys, or network fail, how do remaining controls react?
5. Does **centralization** introduce new risks—such as a single point of failure, stale cache, or an overly broad service account?
6. Can **before and after behavior** be measured to prove zero loss of protection?

Do not keep two copies of a check in code just to claim defense in depth. Two copies calling the same buggy function do not form independent layers. What matters is **independence and protective effectiveness**, not the count of "security check" boxes on a diagram.

## 8. "One Check Place" Can Become a Shared Point of Failure

Centralization reduces policy fragmentation yet can create a **single point of failure**. For instance, every API calls one shared Policy Decision Point (PDP). If the PDP fails or gets configured with overly broad rules, many systems are affected together.

A lean design still separates responsibilities:

| Component | Retained Responsibility | On Failure |
| --- | --- | --- |
| Policy Administration | Manage policies, versions, change approvals | Never distribute unapproved or incomplete policies |
| PDP / Policy engine | Evaluate subject, action, resource, and context | Never return Permit on missing data or undecidable cases |
| Service PEP | Check decision for exact request and gate actions | Never execute without receiving a valid Permit |
| Data / business layer | Protect tenant, state, limits, transactions, workload rights | Prevent policy errors from causing unauthorized effects |
| Observability & audit | Detect policy changes, decision errors, anomalous access | Critical monitoring failures routed/escalated, never silently swallowed |

**One shared policy definition** can be sound, yet PEPs must gate actual execution paths. Never let webhooks, jobs, or internal services self-authorize merely because the gateway is not on their path.

### Fail-Secure After Consolidating Logic

Suppose the new authorization library returns four conceptual values: `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`. If old code checked "not Deny means allow," consolidation turns unknown responses into an open door.

~~~python
# WRONG: NotApplicable, Indeterminate, and missing decision
# are all treated as "not prohibited."
if getattr(result, "decision", None) != "Deny":
    perform_sensitive_action()

# BETTER: only valid, matching Permit proceeds.
if (
    valid_decision_context(result, request)
    and result.decision == "Permit"
    and required_obligations_satisfied(result)
):
    perform_sensitive_action()
else:
    refuse_action_and_record_reason()
~~~

This illustrates the principle, not a complete API. Verify responses come from a trusted source, are unexpired, match principal/action/resource, and satisfy mandatory obligations. On missing policy, timeouts, or parse failures, sensitive paths remain **blocked**, while reporting appropriate operational errors.

**Never silently trade security for availability.** Independently approved public routes can stay up during PDP outages; you cannot use an outage to justify permitting customer data exports or admin privilege changes.

## 9. Simplifying Configurations, States, and Exception Paths

Major complexity does not come from code alone. A system may carry flags with dangerous combinations:

~~~yaml
# Example configuration requiring review; DO NOT use as production policy.
auth_enabled: true
skip_auth_when_internal: true
allow_when_policy_unavailable: true
debug_bypass: false
legacy_allow_all: false
~~~

Even when most flags are false today, config edits or omitted fields can accidentally open permissive paths. Useful simplification means **removing bypass paths, cutting optional states**, and adopting a policy with schema, scope, owner, and explicit failure behavior.

Conceptual configuration showing safe minimalism:

~~~yaml
security:
  authorization:
    default: deny
    policy_bundle: policy://orders/approved-version
  authentication:
    required_for_protected_routes: true
  internal_service_identity:
    verification_required: true
  security_config_validation: strict
~~~

This is a **conceptual configuration**, not a specific framework format. Every required field must be validated at startup, checked for contradictions, and applied only from verified bundles. On missing policy or key references, never flip to Permit just to keep the process "healthy."

### Reduce States Without Deleting Necessary Distinctions

A configuration-change approval workflow might have **Pending**, **Approved**, **Rejected**, **Expired**, **Cancelled**, **Executing**, **Succeeded**, and **Failed**. Collapsing these into **approved=true/false** shortens code while losing the ability to distinguish:

- Approved yet already expired.
- Approved then later cancelled.
- Already executed vs. pending, and whether re-execution is allowed.
- Failed mid-execution and where it stopped.
- Explicitly rejected vs. not yet reviewed.

When distinct states carry **distinct security rules and impacts**, never delete them solely to shrink an enum. Better to use **one centralized state machine** with guarded transitions and tests rather than letting each screen interpret flags itself.

## 10. Which Metrics Reflect Safe Simplification?

Engineering metrics such as lines of code, module count, cyclomatic complexity, or p95 latency help evaluate maintainability and performance, yet **never prove a control can be deleted**.

| Metric | What Decision Can It Inform? | What Does It Fail to Prove? |
| --- | --- | --- |
| Count of duplicated authorization blocks | Opportunity to unify library APIs | That checks can be removed at every boundary |
| Count of exception/bypass branches | Opportunity to reduce unexpected states | That every branch is unneeded |
| Control-flow complexity | Code is easier to review with fewer paths | That authorization checks are sufficient |
| Public entry-point count | Interaction surface may have shrunk | That risk fell proportionally with point count |
| PDP/authorization latency | Need to optimize, cache, or restructure permissions | That timeouts can default to allow |
| Negative test pass rate | Whether tested unauthorized paths are blocked | That no bypass paths exist outside test scope |
| % of policy changes reviewed | Whether governance workflow ran | That approved policies are necessarily correct |
| Invariants with automated tests | CI evidence of protection exists | That unrecognized risks disappeared |

A solid goal for a security refactor might state:

> Reduce duplicated authorization evaluation logic from five copies to one while keeping five enforcement points across APIs and preserving invariants I-01 through I-07. Zero unauthorized access paths or business side effects slip through the specified test cases.

This sets both a **mechanism-reduction goal** and a **no-loss-of-protection constraint**. More importantly, meeting it requires test and review evidence, not just stated intent.

## 11. Process for Deciding to Keep, Consolidate, Replace, or Remove Controls

Never start an optimization by asking "How many steps can we drop?" Start from the security obligations that must hold.

~~~mermaid
flowchart TD
    A[Simplification proposal] --> B[Identify assets, invariants, trust boundaries]
    B --> C[Inventory controls and all execution paths]
    C --> D{Same obligation and same protection boundary?}
    D -->|Yes| E[Consider consolidating mechanism]
    D -->|No| F[Keep control or design suitable replacement]
    E --> G[Analyze failures, bypasses, policies, privileges]
    F --> G
    G --> H[Test allow, deny, failures, and unexpected flows]
    H --> I{All invariants preserved?}
    I -->|No| J[Do not deploy; revise design]
    I -->|Yes| K[Review, ADR, controlled rollout, and monitoring]
~~~

### Step 1 — Scope Work and Identify Invariants

Be specific: "Consolidating order-read permission checks" differs from "redesigning all authentication and authorization." Identify impacted systems, environments, endpoints, queues, jobs, machine accounts, and data stores. List concrete threats and relevant invariants.

### Step 2 — Inventory Controls Along Execution Paths

Trace success and failure cases: missing token, expired token, wrong role, cross-tenant resource, stale cache, dependency failures, duplicate events, and direct calls. For each control record:

- Name and owner.
- Enforcement location and trust boundary.
- Protected threat or invariant.
- Input conditions, trusted data sources, and permit criteria.
- Failure modes or external dependencies.
- Existing tests and impact if removed.

### Step 3 — Compare Semantics, Not Code Appearance

Two functions both named `authorize`—where one checks role and the other checks tenant and resource—are **not equivalent**. Two firewall layers blocking different sources are **not equivalent**. Two copies of a validator checking the same schema at the same boundary can merge, provided no entry point is left uncovered.

### Step 4 — Choose Action and Weigh Risks

| Action | When Appropriate? | Required Evidence |
| --- | --- | --- |
| **Keep as-is** | Control still guards an independent boundary or failure mode | Threat model and protective tests |
| **Consolidate mechanism** | Duplicated code/policies that can share one contract | All PEPs still call properly; equivalence tests |
| **Replace with another control** | Old control overly complex; stronger replacement exists | Equivalence analysis, new failure modes, compatibility, ops |
| **Remove** | Asset/flow gone or control proven genuinely redundant after review | Proof no impact path remains, negative tests, and approval |
| **Narrow/constrain** | Control too broad or has risky options | Tests for permission scope, routes, and secure-default configs |

### Step 5 — Verify, Roll Out Incrementally, and Monitor

Deploy safely, retain approved rollback criteria, add metrics for policy errors and denials, and watch for rising unauthorized access or broken valid workflows. **Rollbacks must never restore a configuration or key revoked as insecure.**

When test results cover only part of the system, document limits and unverified risks explicitly. Never turn "saw no errors" into "proven bug-free."

## 12. Regression Testing to Catch Lost Controls

Testing a security-related refactor must never verify only the **happy path**. A control layer can be dropped while valid cases keep passing, because authorized users do not need the check to succeed. It is **negative cases, missing-data cases, infrastructure failures, and alternate call paths** that expose lost protection.

Example for the order system:

| ID | Test Scenario | Invariant / Control Verified | Outcome to Observe |
| --- | --- | --- | --- |
| T01 | Authorized staff refunds valid order in tenant, valid state | I-01, I-02, I-03 | One valid refund command executed |
| T02 | Missing token or authenticated session | Authentication | No command issued; response leaks no data |
| T03 | Invalid, expired, wrong-issuer/audience token | Identity verification | Not executed; unverified claims distrusted |
| T04 | Valid support role yet order in another tenant | Resource/tenant authorization | Order not read/edited; no refund issued |
| T05 | Right tenant yet unassigned to order | Object-level permission scope | Operation not executed |
| T06 | Support staff lacking refund permission | Action-level authorization | No refund command issued |
| T07 | Amount exceeds limit despite valid role | Business invariant | No over-limit refund |
| T08 | Order state disallows refund | Business invariant | State unchanged; no command issued |
| T09 | Missing tenant or owner attribute | Deny by default | Never infers broader scope |
| T10 | Policy service timeout or error | Fail secure | Not executed; error metric emitted |
| T11 | Policy returns NotApplicable/Indeterminate | Explicit Permit only | Not executed |
| T12 | Cached Permit expired or permission revoked | Permission validity | Stale result not used |
| T13 | Internal service called directly, skipping gateway | Trust boundary | Service PEP still blocks unauthorized request |
| T14 | Operation invoked from job/queue with stale message | Async task authorization | Verifies active permission/proof at execution |
| T15 | Same idempotency key sent multiple times | Duplicate prevention | No duplicate refunds beyond rules |
| T16 | Two concurrent requests refund the same order | Data consistency, business limits | Does not exceed total or corrupt state |
| T17 | User guesses ID in another tenant to read data | Data protection | Returns no data or unnecessary existence info |
| T18 | Newly deployed API lacking declared policy | Secure defaults | Not auto-permitted |
| T19 | Admin feature has unexpected call path | Network/least privilege | No unapproved access path or privilege |
| T20 | Workload credential lacks corresponding DB privilege | Defense in depth | Cannot escalate from data layer |
| T21 | Inspect logs when flow fails | Disclosure limits, auditing | No tokens, secrets, or sensitive data logged |
| T22 | Required config fails to load | Fail secure on startup/reload | Sensitive routes not enabled unsafely |

**Test criteria must inspect actual effects**, not only HTTP codes. If an API returns 403 after already creating a refund message, the control failed to protect the system. Inspect:

- Database state before and after.
- Number of commands sent to payment providers and emitted events.
- Returned data, export files, download links, and error messages.
- Permission decisions, policy versions, cache state, and failure timestamps.
- Behavior of direct paths, gateway paths, and asynchronous paths.

For fault-injection tests, simulate policy disconnects, timeouts, schema errors, incomplete configs, and state-sync glitches. Test only within authorized scopes and environments. When changes span multiple services, run **cross-boundary tests** rather than unit-testing a new library in isolation.

### Combining Equivalence Testing and Security Testing

**Differential testing** runs the same request set against old and new versions, comparing decisions or effects to catch surprises. However, **old behavior is not automatically right**; if the old version had a vulnerability, preserving that bug is unacceptable. Treat **approved invariants** as the baseline, not solely prior outputs.

Minimum review matrix:

| Input Characteristic | Old Version | Expected New Version | Basis for Conclusion |
| --- | --- | --- | --- |
| Valid permission and resource | Permit | Permit | Business requirement and policy |
| Wrong tenant | Deny | Deny | Multi-tenant data invariant |
| Missing policy | Deny/error | Deny operation/error | Secure defaults and fail secure |
| Queued job after permission revoked | Model-dependent; review | Must not exceed revocation SLA | Privilege governance requirement |
| Retried operation | Within allowed impact | Within allowed impact | Transaction invariant |

Where the old version was wrong, explicitly document the change as an **intentional security fix**, updating tests and rollout notes.

## 13. Hands-On Exercise: Merging Middleware Without Losing Controls

### Context

A development team is refactoring three APIs:

- **GET /orders/{id}**: customers view only their own orders, or assigned staff within the exact tenant.
- **POST /orders/{id}/refund**: staff with refund rights may refund valid orders within valid amounts.
- **POST /admin/policies**: authorized admins can propose policy changes; high-impact changes require an independent approval workflow.

Currently each endpoint has separate authN and authZ code; token checks, error formatting, and logging are duplicated. The project wants better performance and less code. One engineer proposes moving all checks to the gateway with only three roles: **customer**, **support**, **admin**. Services trust gateway headers and call the DB or payment system directly. Internal jobs plan to skip checks because they are "not users."

### Learner Tasks

1. **Map boundaries:** draw Client → Gateway → Services → DB/Payment/Policy store and Queue → Worker → Services. At each boundary, note actors, untrusted inputs, and control points.
2. **Build an invariant table:** at least six invariants protecting identity, tenant, objects, business limits, separation of duties, and failure cases.
3. **Inventory old controls:** distinguish token auth, role authZ, resource authZ, business state, network, DB rights, idempotency, and audits.
4. **Classify proposals:** which controls are duplicates to merge, which guard independent obligations to keep, and which can be conditionally replaced?
5. **Design shared middleware:** define a policy interface by principal, action, resource, and context. Only valid Permit decisions proceed.
6. **Keep PEPs in place:** describe checkpoints at services and workers even with centralized policy; explain why trusting gateway role headers alone is insufficient.
7. **Design failure paths:** missing tenant, policy timeout, queue duplicates, stale cache, expired token, policy change between request and execution.
8. **Build regression tests:** at least ten cases, mandating cross-tenant, over-limit, gateway-bypass calls, missing policy, stale jobs, and verifying zero unauthorized side effects.
9. **Evaluate trade-offs:** weigh reduced duplication, latency, availability, testing cost, and single-point-of-failure risk.
10. **Write an ADR:** chosen option, accountability boundaries, residual risks, and rollout conditions.

### Sample Analysis Table

| Control | Role in System | Refactor Decision | Acceptance Criteria |
| --- | --- | --- | --- |
| JWT verification copy-pasted alongside gateway | Entry-point authentication | Consolidate into one standard middleware | Valid/invalid/expired tokens handled consistently |
| Tenant and ownership checks in service | Business-resource control | Keep PEP; can call shared policy helper | Cross-tenant access blocked |
| Order state and limit checks | Maintain refund invariant | Keep in business/transaction layer | No refunds violating state/limits |
| Job queue actor controls | Block invalid or expired events | Keep or design valid delegation proof | Stale/duplicate jobs cause no unauthorized effects |
| Two-person approval for sensitive policy edits | Separation of duties | Keep workflow; cut technical duplication | One person cannot both approve and deploy |
| Policy failure handling | Fail secure | Standardize handler; never default open | Timeout/Indeterminate opens no access |
| Workload-scoped DB rights | Defense in depth | Keep minimal scope | Workload cannot access out-of-task data |

**Passing criteria:** the final design must have **fewer duplicated mechanisms** while preserving or strengthening invariant protection; every primary and secondary call path has a clear enforcement point; and denial/failure cases produce zero unauthorized business side effects.

## 14. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-SIMPLIFY-01 — Streamline Authorization Without Dropping Business Controls

Context:
  Order APIs duplicate token and error-handling logic.
  Team aims to cut duplication and maintenance complexity.
Assets:
  Multi-tenant orders, customer data, production privileges, refund funds.
Boundaries:
  Client -> Gateway; Gateway -> Order Service;
  Queue -> Worker; Service -> DB / Payment Provider.
Invariants:
  I-01..I-07: authentication, object/tenant rights, state,
  idempotency, fail secure, minimal workload rights, and auditing.
Options:
  A. Keep all distributed code as-is.
  B. Check roles only at gateway; drop service policy.
  C. Use shared middleware/policy; retain boundary PEPs.
Decision:
  Select C. Centralize shared policy, keep service PEPs,
  verify business state and idempotency at execution boundaries.
  Missing Permit or policy error => execute no operation.
Rationale:
  Reduces code drift without dropping resource authorization.
Trade-offs:
  Must manage policy versions, latency, timeouts, and one shared dependency.
Residual Risks:
  Central library logic bugs, stale caches, out-of-sync configs,
  in-flight actions during permission revocation.
Evidence:
  Tests T01-T22; direct API/async tests; audits and DB/Payment state;
  compare before/after results by invariants, not LOC alone.
Release Conditions:
  Zero unauthorized execution paths in tested scope,
  legitimate business flows intact, safe monitoring and rollback ready.
Owners:
  Application team, IAM/Security, Operations, and Data Owners.
~~~

An ADR should record **measured results** (latency, duplicated code removed, failure cases uncovered, test scope), not just goals. Rejected options must cite security and operational reasons, especially when dropping controls would widen data or permission access.

## 15. Pre-Deployment Security Refactor Review Checklist

- [ ] Distinguished simplifying mechanics from removing security obligations.
- [ ] Invariant list maps to assets, actions, principals, and trust boundaries.
- [ ] Before/after control inventory exists; every removed control has rationale and equivalence evidence.
- [ ] Checks with similar names or across different layers are not labeled redundant merely for looking like "auth."
- [ ] Endpoints, jobs, webhooks, integrations, and internal paths bypassing the gateway still have permission enforcement points.
- [ ] Resource/tenant authorization, ownership, state, and limits remain verified.
- [ ] Service account, DB, network, and secret privileges stay scoped to tasks.
- [ ] Shared policy contract returns Permit only when all conditions hold; missing data, timeouts, or Indeterminate grant nothing.
- [ ] New policies/feature flags create no default-allow or unintended bypass flags.
- [ ] Business states carrying distinct security conditions are preserved.
- [ ] Approval workflows and separation of duties for sensitive actions are not collapsed into self-approval.
- [ ] Lifetimes are bounded for sessions, tokens, caches, and authorization grants.
- [ ] Transactional consistency, duplicate prevention, and execution-time precondition checks are protected.
- [ ] Tests cover valid, unauthorized, dependency failure, concurrent updates, and direct/async call paths.
- [ ] Inspected DB state, events, payment systems, export files, and logs—not HTTP status alone.
- [ ] Architecture review, ADR, accountable owners, residual risks, rollout plan, and valid rollback exist.

## 16. Self-Assessment Questions

1. What does economy of mechanism encourage? Why does dropping a check step not automatically make a design safer?
2. In the refund example, which service-level conditions can a gateway `support` role never replace?
3. When are two controls genuinely redundant and mergeable? When are they intentional defense in depth?
4. Why is keeping a shared policy engine without PEPs on execution paths insufficient?
5. If an authorization library returns `NotApplicable` when no rule matches, what bug can `decision != Deny` cause?
6. When refactoring to cut workflow state count, which properties are lost if all states merge into `approved=true/false`?
7. What can cutting lines of code from 500 to 100 prove, and what can it never prove, about security?
8. If an endpoint's protections no longer sit behind the gateway due to a new internal queue flow, which checks belong in the worker?
9. Why can testing only the happy path miss a deleted control?
10. Suppose old code permitted an unauthorized cross-tenant edge case. When comparing before/after, is the goal preserving old behavior or preserving invariants?
11. Is removing a control because "nobody appears to use it" sufficient justification? What additional evidence is needed?
12. If a shared PDP disconnects, what conditions let the application fail securely without shutting down every independent public page?

**Takeaway:** **economy of mechanism is reducing complexity that makes controls hard to understand and verify, not reducing protective requirements**. Before merging or deleting a control, verify invariants, trust boundaries, failure paths, and business side effects. A successful refactor yields **fewer implementation variants, fewer dangerous exceptions, and clearer security evidence**—while preserving the power to block unauthorized actions whenever things do not go as expected.
