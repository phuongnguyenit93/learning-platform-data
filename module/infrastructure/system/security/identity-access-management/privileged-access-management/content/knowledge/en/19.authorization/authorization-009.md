# Policy Conflict

## Lesson Objectives

A **policy conflict** is a situation in which policies relevant to an access request produce incompatible outcomes or requirements. In Privileged Access Management (PAM), conflicts can arise among roles, MFA conditions, approvals, maintenance windows, target-side privileges, and organizational policies.

An answer like "deny always wins" is true only when that is the defined semantics for the policy set under consideration. Systems may use different combining algorithms, and an allow decision in PAM does not automatically override a deny decision on the target system.

After this lesson, you can:

- Distinguish genuine conflicts from not-applicable results or evaluation errors.
- Explain policy-combining approaches and the risks of implicit ordering.
- Separate permitting privileges, mandatory restrictions, and enforcement obligations.
- Resolve scope, duration, and exceptions without creating unintended privileges.
- Diagnose conflicts across multiple enforcement points.
- Build a test suite and evidence trail for an authorization decision.

## 1. A Single Request Can Be Governed by Multiple Policies

Suppose Lan wants to restart the `billing-stg` service. Relevant rules may include:

1. The staging operations group may request restart privileges.
2. Sessions must satisfy MFA and freshness requirements.
3. Approval is required for the exact service and time interval.
4. The service is currently in a change freeze period.
5. Operational grants cannot exceed the asset's limit.
6. Sessions must record mandatory evidence.
7. The target system accepts only a specific role.

If only rule 1 is checked, PAM might grant access violating the remaining conditions. If one merely counts allow and deny rules and takes a majority vote, the result fails to reflect the control model.

A design must know which category each policy belongs to, where it applies, and by what semantics it combines.

### Non-Conflict Examples

A policy allowing staging status reads and another allowing staging restarts do not conflict. They grant two distinct permissions.

A policy allowing staging restarts and a policy denying production restarts also do not conflict for a single asset once the asset is clearly identified.

Conflicts must be analyzed against a concrete request comprising subject, action, resource, and context. Two differently worded policies do not automatically mean two policies contesting the same decision.

## 2. Normalize Requests Before Analyzing Policies

A conceptual request might be:

```yaml
# Illustrative data, not a product configuration.
actor_reference: principal-example-lan
action: service.restart
resource_reference: billing-stg
tenant_reference: tenant-example-a
requested_duration_minutes: 15
approval_reference: approval-example-82
request_version: 3
```

The server enriches this with authoritative data such as account state, asset tags, groups, current time, and authentication evidence.

Do not treat client-sent `environment: staging`, `mfa: true`, or `approved: true` fields as trusted conclusions.

### Input Differences That Can Create False Conflicts

- One policy inspects hostname while another inspects asset ID, yet the two values are not mapped properly.
- One system uses local time while another interprets timestamps as UTC.
- An asset belongs to tenant A while a query mistakenly reads tenant B memberships.
- Two engines use different name normalization or case sensitivity.
- A dynamic asset group changed while one component still uses a stale cache.
- A missing attribute is coerced to an empty string and accidentally matches another rule.

Define schemas, data types, provenance, and freshness. A decision cannot be reliable if policies are not actually evaluating the same object.

## 3. Classify Policies Before Choosing Combining Semantics

| Category | Role in Decision | PAM Example |
|---|---|---|
| Granting rule | Indicates who may perform an action on which scope | Operations role may restart staging services |
| Mandatory condition | Must be satisfied before granting access | Active identity, suitable MFA, valid approval |
| Boundary / limit | Narrows an already permitted scope | Grant at most 10 minutes or only one asset set |
| Prohibitive rule | Excludes specific behaviors or situations | No changes during change freeze unless defined exception |
| Enforcement obligation | Must be executed alongside the decision | Record evidence, restrict session, use designated broker |
| Guidance | Supporting information that does not decide access | Suggests a narrower role to the requester |

Do not model every condition as a standalone allow or deny and hope a combining algorithm figures out business intent on its own.

For example, "has MFA" is typically a prerequisite condition for administrative privileges, not an independent policy granting all privileges to anyone who used MFA.

## 4. Evaluation Outcomes to Distinguish

An engine may use equivalent statuses such as:

| Outcome | Meaning | What Must Not Be Inferred |
|---|---|---|
| Permit | Policy applies and permits per its semantics | The entire system permitted execution |
| Deny | Policy applies and does not permit | Every error type is a business-justified denial |
| NotApplicable | Policy does not apply to the request | That policy permitted or checked all conditions |
| Indeterminate | Cannot evaluate due to data, error, or undefined condition | Can be ignored to continue granting access |

Exact names depend on the system. What matters is never converting `NotApplicable` or `Indeterminate` into `Permit` merely to obtain a binary result.

### Missing Data Is Not a Favorable Value

If required device state cannot be retrieved, do not treat that as "device was not flagged bad."

Conversely, a policy unrelated to the current action may legitimately be `NotApplicable`. There is no need to deny every request simply because an out-of-scope policy did not apply.

Explicitly define which policies are mandatory for which request classes, and how the system behaves when such conditions cannot be verified.

## 5. Common Combining Algorithms

### Deny-Overrides

A design may stipulate that an applicable `Deny` blocks `Permit` within the same policy set. This is often the easiest choice to explain for mandatory prohibitions.

However, handling of errors, `NotApplicable`, nested policies, and external privilege sources must still be defined. Simply saying "deny wins" does not fully describe an engine.

### Permit-Overrides

A single `Permit` may suffice for the final outcome to be `Permit` under chosen semantics. This can fit independent granting sets, yet becomes dangerous if mandatory prohibitions are accidentally placed in the same combination and overridden.

Do not let an "operations group member" rule beat a "suspended account" condition due to misconfiguring `permit-overrides` at the wrong layer.

### First-Applicable or Priority Ordering

An engine may take the result of the first applicable rule. In that case, ordering is part of the policy itself.

Adding a broad `allow` rule at the top can shadow a critical `deny` below. Check for shadowed rules and protect ordering against uncontrolled edits.

### More-Specific Rule Wins

Some systems support precedence by specificity or explicit priority levels. Do not assume every engine has this feature.

"A host-specific rule should beat an org-wide rule" is a dangerous assumption if the org-wide rule's purpose is a mandatory boundary. Specificity does not automatically grant authority to override policy.

### Additive Grants with Separate Boundaries

A model may union permitting permissions from roles and then apply boundaries and mandatory conditions. This separation of intent is often easier to audit than treating everything as the same rule type.

Whichever approach is chosen, document its semantics and test suite. Never treat one product's behavior as default for all systems.

## 6. Illustrative Combining Model for PAM

A conceptual model might follow this sequence:

1. Check identity and request scope.
2. Identify mandatory policies.
3. Deny if an applicable prohibition holds or a mandatory condition cannot be verified.
4. Find at least one permission granting the exact action and scope.
5. Apply scope, time, and condition boundaries.
6. Confirm mandatory obligations can be executed.
7. Produce a versioned decision for enforcement points to consume.

```mermaid
flowchart TD
    R[Normalized request] --> I[Identity and trusted context]
    I --> G{Mandatory conditions and prohibitions}
    G -->|Failed or unverifiable| D[Do not grant access]
    G -->|Passed| P{Properly scoped permission exists?}
    P -->|No| D
    P -->|Yes| B[Apply boundaries]
    B --> O{Mandatory obligations enforceable?}
    O -->|No| D
    O -->|Yes| A[Bounded permit decision]
    A --> E[Enforcement point checks and executes]
```

This is a lesson model, not a mandatory specification of any product. It deliberately separates non-compensable gates from granting permissions.

### Deny by Default When Basis Is Missing

If no permission applies, do not grant access. Seeing no `deny` does not mean an `allow` exists.

If a mandatory condition cannot be verified, there is no basis to grant that operation. Messages and audits should distinguish evaluation errors from requests determined to violate policy.

## 7. Combining Scopes Without Inventing New Privileges

A permission must keep its action, resource, and related conditions bound together.

```text
Permission A: restart on staging
Permission B: read on production

Combined result:
  restart on staging
  read on production
```

Do not combine actions and resources separately and invent `restart production`.

### Grant Allows and Boundaries Differ

If two independent roles permit reading set A and reading set B, the permitted set can be the union `A ∪ B` under that model.

If a mandatory boundary restricts to set C, final scope can be:

```text
permitted read scope = (A ∪ B) ∩ C
```

Do not mechanically intersect all allows, nor mechanically union all boundaries. Know whether each set represents granted access or a restriction.

If the result after boundaries is empty, do not execute the action. For multi-asset requests, define whether partial execution or all-or-nothing is allowed; do not silently skip part and report full success.

### Dynamic Scope Must Be Re-Checked

An asset group can change membership after approval is recorded. If a new production host is added to a staging group due to a tagging error, tag-matching policies might grant wrong privileges.

Control tag provenance, tag-editing permissions, how request scope is pinned, and enforcement-time checks. A syntactically valid policy can still rely on inaccurate attributes.

## 8. Combining Time Limits

Suppose Lan opens a session at 10:12 with these limits:

- Maintenance window ends at 10:30.
- Approval remains active only until 10:15.
- Asset policy caps grants at 10 minutes from start.

If all apply together as mandatory bounds on this grant:

```text
grant expiration = min(10:30, 10:15, 10:22) = 10:15
```

Lan has at most three minutes for the grant, not 10 or 15 minutes reset from scratch.

### Do Not Collapse Distinct Time Meanings

A 5-minute idle timeout and a 15-minute absolute limit are not two values from which to pick one and discard the other. They control different things.

Similarly:

- Approval wait limit.
- Window to start using an approval.
- Work window.
- Grant TTL.
- Credential TTL.
- Session limit.

Apply the right limit type at the right step. Use server time and clear boundary rules; for instance, a grant with `now < expires_at` is no longer valid when the two instants are equal.

If two mandatory windows do not overlap, no valid execution time exists. Do not pick the more convenient window or sum durations across two policies.

## 9. Obligations Can Make a Permit Unenforceable

A decision may permit subject to requirements:

- Recording session evidence.
- Using only a specific broker.
- Preventing credential exposure to the client.
- Restricting upload/download per designed capabilities.
- Terminating the session when the grant ends.

If the enforcement point does not support a mandatory obligation, do not drop the obligation and keep treating the decision as eligible.

For example, policy permits production sessions only when mandatory evidence recording exists. The current broker lacks that capability. The resolution is choosing a compliant execution path or not opening the session under current policy—not silently lowering evidence requirements.

### Conflicts Between Obligations

Two policies might demand:

- Using two different brokers for the same session.
- Transmitting no data through a region when the chosen route traverses only that region.
- Storing a type of evidence while simultaneously prohibiting collection of that exact data type.

Some cases can be resolved through approved mechanisms such as data filtering or selecting a compatible route. If no way exists to satisfy both simultaneously, review and amend policies under proper authority before granting access.

Do not treat an obligation as optional merely because it is hard to enforce.

## 10. Conflicts Across Multiple Layers

```text
Directory / IdP
    -> eligibility and groups in PAM
    -> approval and grant issuance decision
    -> vault or session broker
    -> IAM and application privileges on target
    -> specific operation check
```

Each layer can block access. An initial `Permit` does not guarantee subsequent layers permit.

### PAM Allows While Target Denies

For example, PAM approved the operational role, yet the target account lacks restart permissions. The operation fails.

Inspect mappings and actual state. Do not fix by default by granting full target administrative rights. Narrow PAM privileges must be realized through matching narrow target privileges.

### PAM Denies While Target Allows via Another Path

If users hold standing credentials and can connect directly, PAM's `deny` decision may not sit on that access path.

This is not just a combining-algorithm issue in PAM. Inventory paths, restrict networks where appropriate, manage standing privileges, and control target credentials.

### Same-Named Configurations with Different Semantics

An `operator` role in PAM and an `operator` role in an application may hold different permissions. Do not treat matching names as proof of equivalence.

Map concrete capabilities and test out-of-scope operations, not only permitted ones.

## 11. Exceptions Are Not Arbitrary High-Priority Allows

Exceptions require:

- Conditions of use.
- Specific asset, action, and subject.
- Authorizing approver.
- Start and expiration times.
- Restrictions or compensating controls.
- Evidence and post-review.

Do not create an `exception-admin` role that overrides every policy simply because its name contains "exception."

### Exceptions Must Be Modeled at the Right Layer

If a mandatory policy does not allow overrides, adding an `allow` at a lower layer does not make an exception take effect.

If an organization permits exceptions to a change freeze, the freeze policy must describe the valid exception path or be updated through an authoritative process. Do not assume a "more specific rule" automatically has authority to bypass prohibitions.

### Break-Glass Is a Separate Controlled Flow

In severe incidents, a designed emergency flow may exist. It still needs scope, duration, accountability, alerts, and evidence.

Do not turn IdP, policy engine, or audit outages into conditions for granting broad self-access. Urgency does not by itself prove identity or authority.

## 12. Diagnosing a Conflicting Decision

Start from one concrete request rather than editing multiple policies at once.

### Step 1 — Identify the Actual Decision

Gather request ID, subject, action, resource ID, tenant, timestamp, and versions. Distinguish pre-issuance denial, grant-issuance error, or target rejection after a grant was created.

### Step 2 — Check Authoritative Data

Inspect groups, asset tags, approvals, account states, and signal freshness. Determine which source supplied the data and whether caching was involved.

Do not blame policies when the issue is an asset tagged or mapped wrongly.

### Step 3 — List Policies That Actually Applied

For each policy, record:

- ID and version.
- Target or applicability condition.
- Evaluation result.
- Reason or missing data.
- Combining algorithm at its layer.
- Resulting boundaries or obligations.

Distinguish rules existing in the system from rules that participated in the decision. A `deny` sitting after `first-applicable` may never have been evaluated.

### Step 4 — Reconstruct the Combined Outcome

Check ordering, precedence, defaults, and `Indeterminate` handling. For limits, check intersections and timestamps. For permissions, keep complete permissions intact.

### Step 5 — Reconcile Enforcement Points

Did the enforcement point use the right decision and version? Did it re-check before issuance? Is there an API path or old token bypassing the decision?

### Step 6 — Fix Root Cause and Regression Test

Pick a small, justified change: fix input mapping, narrow a rule, clarify a boundary, or fix designed ordering. Then test both requests that must be allowed and cases that must be denied.

Never resolve an access error with a broad wildcard before understanding the root cause.

## 13. Combining Pseudocode Under the Lesson Model

```text
function authorize(request):
    normalized = normalize_and_resolve_authoritative_resource(request)
    context = load_verified_context(normalized)
    bundle = load_applicable_policy_bundle(normalized)

    require bundle.is_valid_and_versioned

    mandatory = evaluate_mandatory_controls(bundle, normalized, context)
    if mandatory.has_applicable_deny:
        return DENY("MANDATORY_CONTROL_DENIED")

    if mandatory.has_required_indeterminate_or_missing_result:
        return NOT_AUTHORIZED("REQUIRED_CONTROL_UNVERIFIED")

    grants = evaluate_permission_grants(bundle, normalized, context)
    allowed = complete_permissions_matching_request(grants)

    if allowed.is_empty:
        return DENY("NO_APPLICABLE_PERMISSION")

    bounded = apply_mandatory_boundaries(allowed, bundle, context)
    if bounded.has_no_valid_scope_or_time:
        return DENY("EMPTY_EFFECTIVE_SCOPE")

    obligations = combine_required_obligations(bundle, bounded)
    if obligations.conflict_or_cannot_be_enforced:
        return NOT_AUTHORIZED("OBLIGATION_UNSATISFIED")

    return PERMIT(
        scope = bounded.scope,
        expiry = bounded.expiry,
        obligations = obligations,
        policy_version = bundle.version,
        request_binding = normalized.version_and_scope
    )
```

This is not a universal algorithm across all engines. It illustrates policy classification and avoiding turning unverified data into privileges.

Enforcement points must verify the decision belongs to the exact subject, action, scope, and validity period. Even a signed decision must not be used for another asset or after expiration.

### Avoid Gaps Between Decision and Action

After authorization, an approval may be withdrawn or an asset may change state before issuance. Re-checks and version-binding mechanisms matching risk are needed.

No `allow` flag in a browser solves this. For remote operations with unknown results, use reconciliation and duplicate-issuance prevention; do not endlessly resend a command that may already have run.

## 14. Change Governance and Caching

A new policy can alter past decisions. Version, test, and assess impact on:

- Pending requests.
- Existing approvals.
- Active grants and sessions.
- Cached tokens or decisions.
- Role and asset group mappings.
- Active exceptions.

A configuration rollback does not automatically revoke privileges granted while the faulty policy ran. Reconcile issued grants or credentials and handle them separately.

### Shadow Evaluation and Pre-Release Testing

A new policy can be evaluated on representative requests without using it to grant access. Compare old vs. new outcomes to spot unintended expansions or contractions.

Test suites must include boundary cases: expiration instants, nested memberships, missing data, new assets, and exceptions. Testing only happy paths will not uncover conflicts.

### Caches Must Have Clear Bounds

Cached decisions must bind to versions and influencing factors by design. When policies change, know when caches expire or get invalidated.

If every enforcement point cannot update immediately, publish latency limits and establish measures for emergency revocation. Do not declare a new policy immediately effective merely because central config was saved.

## 15. Audit and Explaining Decisions

A decision record may contain:

```json
{
  "event_type": "pam.authorization.decision",
  "decision_reference": "decision-example-71",
  "request_reference": "request-example-204-v3",
  "actor_reference": "principal-example-lan",
  "action": "service.restart",
  "resource_reference": "billing-stg",
  "policy_bundle_version": "bundle-example-v9",
  "combining_model": "mandatory-gates-then-scoped-grants",
  "result": "deny",
  "reason_code": "CHANGE_FREEZE_ACTIVE",
  "matched_policy_references": [
    "policy-example-staging-operator-v3",
    "policy-example-change-freeze-v2"
  ],
  "context_snapshot_reference": "context-example-71"
}
```

This is illustrative data. References to evidence can be stored instead of full attributes or tickets.

Messages to requesters should suffice for action without leaking topology, privileged groups, other people's data, or security detection details. Internal explanations must be access-controlled and integrity-protected.

Do not log secrets, tokens, or credentials in policy traces. Turning on debug in production and capturing every request body can create another sensitive data store.

Authorization evidence must link to execution tasks, grants, and sessions if any. `Permit` does not mean the command ran; `Deny` in PAM does not prove no access occurred via another path.

## 16. Verified Lab Exercise

Use a lab environment with simulated staging and production services. Prepare user A in the operations group, an approval with fixed scope, and a test broker.

### Exercise Policy Set

Create:

- Allow staging restart for the operations role.
- Mandatory authentication and approval conditions.
- Change freeze with explicit prohibitive behavior.
- Grant limit and work window.
- Evidence-recording requirement.
- Target-side privilege mapping.

Document combining algorithms and missing-data handling before running tests.

### Test Cases

| Case | Operation | Expected Result |
|---|---|---|
| Valid allow | Conditions met, right scope, no freeze | Grant exact privilege, duration, and obligations |
| No permission | Remove all applicable allows | Do not grant even with no explicit deny |
| Allow and prohibit | Has role but freeze applies | Blocked per defined mandatory model |
| Missing data | Cannot fetch a mandatory attribute | Does not become Permit; reason reflects unverifiable |
| Unrelated policy | Add rule for another action | Causes no wrong decision for current action |
| Ordering | Swap rule order in test first-applicable set | Result reflects semantics and change is detected |
| No Cartesian product | Staging restart and production read | No production restart |
| Empty boundary | Allowed scope does not intersect mandatory scope | No execution on out-of-boundary assets |
| Earliest limit | Start 10:12, approval ends 10:15 | Grant does not exceed 10:15 |
| Missing obligation | Broker lacks mandatory requirement | Do not open session by dropping obligation |
| Out-of-scope exception | Exception for another asset | Does not override prohibition on asset under evaluation |
| Target deny | PAM Permit yet target lacks right role | Log exact mapping/execution error, do not arbitrarily escalate |
| Stale cache | Change policy while decision cached | Behavior matches invalidation mechanism and published latency |
| Direct API | Bypass UI and call sensitive endpoint | Enforcement point still checks policy |
| Rollback | Restore policy after faulty lab config | Separately reconcile grants issued during faulty period |

For each case, retain request, controlled context snapshot, policy version, per-layer outcomes, and target outcome. Do not rely on error screenshots as sole evidence.

## 17. Self-Check Questions

1. Why cannot "deny always wins" be applied to every platform?
2. How does `NotApplicable` differ from `Indeterminate`?
3. When should scopes be unioned, and when intersected?
4. Should a `Permit` with an unenforceable mandatory obligation open a session?
5. Why is policy rollback insufficient to resolve wrongly granted privileges?

### Reference Answers

1. Combining semantics, ordering, and policy scope differ; actual models and enforcement points must be identified.
2. `NotApplicable` means outside scope; `Indeterminate` means unable to evaluate. Neither creates privilege by itself.
3. Independent grants can be unioned under permitting models; mandatory boundaries restrict by intersection. Actions, scopes, and conditions must stay bound together.
4. Mandatory obligations must not be dropped. Either a compliant enforcement path is needed or access is not granted under that policy.
5. Already-issued grants, credentials, and sessions have independent lifecycles; they must be reconciled and revoked or remediated.

Resolving policy conflicts requires clear combining semantics, trusted data, and verification at enforcement points. In PAM, outcomes must both be right in decision and preserve narrow privilege, duration, obligations, and revocability all the way to the target system.
