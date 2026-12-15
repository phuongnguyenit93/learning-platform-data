# Policy engine in PAM architecture

## 1. What problem does a policy engine solve?

In a Privileged Access Management (PAM) system, successful authentication only tells you the identity has been verified. It does not answer which administrative account that person may use, on which resource, for what purpose, and for how long.

An engineer may belong to the database operations team yet only be allowed to view the status of a production cluster, not export data or modify configuration. A service may retrieve a credential for a registered job, yet not use that credential for interactive login. These constraints must be evaluated against the context of each request.

**The policy engine is the component that evaluates policies to decide whether to grant, deny, or require fulfilling conditions before using privileged access.** It brings together identity, requested privilege, resource, action, risk signals, and operational constraints.

Within the scope of PAM for administrative accounts, service accounts, and sensitive infrastructure, the policy engine turns the least-privilege principle into concrete decisions:

- Should access be granted, and to which identity?
- Which account, system, and actions does the privilege cover?
- When is the privilege activated and when does it automatically expire?
- Are step-up MFA, approvals, a valid ticket, or a managed device required?
- Is proxied access, command restriction, session recording, or credential hiding mandatory?
- When signals change or an incident occurs, how are existing permissions and sessions handled?

A policy engine does not make an environment secure merely by returning `ALLOW`. Decisions must be properly enforced, time-bound, evidenced, and backed by mechanisms to act when conditions no longer hold.

## 2. Position of the policy engine in the architecture

To design clear responsibilities, four logical roles can be separated. A product may combine several roles into one service or process.

| Role | Responsibility | Example in PAM |
|---|---|---|
| PAP — Policy Administration Point | Author, test, approve, and publish policies | Govern rules granting production administrative access |
| PIP — Policy Information Point | Supply attributes and signals for evaluation | Identity groups, resource labels, device posture, tickets, risk |
| PDP — Policy Decision Point | Evaluate requests using a specific policy version | Policy engine returns decision with scope and constraints |
| PEP — Policy Enforcement Point | Block or allow actions, apply constraints | Gateway, credential broker, session proxy, agent, or API in front of resource |

The policy engine primarily fulfills the PDP role. This boundary matters: the PDP can require session recording, yet the PEP must ensure the session is actually recorded before opening the access path.

```mermaid
flowchart LR
    U[User or workload] --> E[PEP: gateway / broker / proxy]
    E --> D[PDP: policy engine]
    A[PAP: policy administration] --> D
    I[PIP: identity and signals] --> D
    D -->|Decision and constraints| E
    E -->|Execute only when conditions met| T[Target account / resource]
    D --> L[Decision evidence]
    E --> L
```

Access paths must pass through a trusted enforcement point. If users can still SSH directly into servers with long-lived administrative credentials, they can bypass policy engine decisions. The architecture must address direct access paths, local accounts, static keys, management APIs, and recovery paths under corresponding policies.

### Relationship to other PAM components

| Component | Policy engine decides | Enforcing component |
|---|---|---|
| Credential broker / vault | Who may use which secret, for what purpose; whether secret retrieval or only connection is allowed | Checks permissions, issues or uses credential in permitted manner |
| JIT — Just-in-Time | When privileges activate, scope, and expiration | Provisioner creates temporary access, revocation scheduler, and reconciler verifies removal |
| JEA — Just Enough Administration | Permitted set of administrative tasks or commands | Target endpoint, target role, or command-restricting execution mechanism |
| Session proxy | Conditions for opening sessions, recording, feature limits | Opens, monitors, restricts, and terminates sessions |
| Credential rotation | Which identity may invoke rotation and under what conditions | Rotation service updates credentials and verifies results |
| Evidence collection | Which events must be recorded and correlated | Audit system stores events, protects integrity, and controls access |

JEA restrictions are meaningful only if the target-side mechanism can enforce them. Allowing a shell or a tool capable of escaping to a shell often undermines simple command allowlists. A command-string filter should not be treated as a complete authorization boundary.

## 3. Modeling a decision request

A request should explicitly describe **subject, action, resource, and context**. Avoid vague requests like "grant admin," as neither enforcement scope nor auditing can be determined.

The example below is illustrative data, not the schema of a specific product:

```json
{
  "request_id": "req-7421",
  "subject": {
    "id": "user:linh",
    "type": "human",
    "authentication_event_id": "authn-318"
  },
  "action": "session.start",
  "resource": {
    "id": "server:payments-prod-02",
    "account_id": "account:payments-operator",
    "requested_profile": "service-restart"
  },
  "requested_duration_seconds": 900,
  "context": {
    "device_reference": "device:managed-87",
    "ticket_reference": "change:CHG-2048",
    "purpose": "Restart service per approved change"
  }
}
```

Client-submitted values are merely request data. The engine or a trusted service must verify the subject from the authenticated session, look up the resource by canonical ID, and fetch authoritative attributes. Users must never self-assert `is_admin=true`, `mfa_passed=true`, or `risk=low` and use those values to obtain privileges.

Commonly needed attribute groups include:

| Group | Suggested attributes | Authoritative source |
|---|---|---|
| Identity | Stable ID, identity type, active status, groups/roles | Identity system and account lifecycle management |
| Resource | Owner, environment, sensitivity level, privileged accounts | Managed resource catalog and PAM inventory |
| Action | Open session, use credential, read secret, change config, rotate | Action catalog and PEP capabilities |
| Authentication | Method, timestamp, assurance level, session binding | Authentication provider or identity service |
| Device and risk | Management posture, compromise signals, risk level | Device management service and detection systems |
| Work context | Ticket, approved targets, change window | Approval and change management systems |
| Operational | Session recording availability, proxy status, temporary-grant budget | PAM services and enforcement points |

For each attribute, define its source, observation time, freshness window, and handling when missing. An unknown resource label must not default to `dev`; an unavailable risk signal does not mean low risk.

Privilege inventory is a critical input. If an administrative account or sensitive server has not been onboarded into the catalog, the engine may evaluate against incomplete data or fail to sit on that resource's access path.

## 4. From least-privilege principle to concrete policy

Policies must connect business need to an enforceable permission. Roles can be combined with attributes rather than relying solely on a broad group.

- **RBAC:** the payment operations group is permitted to request payment operations tasks.
- **ABAC:** applies only to resources with matching owner, environment, and change window.
- **Contextual constraints:** compliant device, sufficiently fresh MFA, risk within threshold, and ready recording infrastructure.
- **Action constraints:** allowed to restart a specific service without implicitly granting a root shell or credential export.

A policy statement might read:

> Engineers belonging to the payment operations group may request the `service-restart` profile on payment production servers for up to 15 minutes when an approved ticket covers the exact resource and action, MFA is valid within the required freshness threshold, the device is compliant, and the session is forced through a recording proxy.

Numbers in this lesson are illustrative choices for a learning scenario, not universal standard lifetimes for every organization. Actual thresholds must match sensitivity, enforcement capability, and business need.

### Separating requester, approver, and user permissions

Someone allowed to submit a request is not necessarily allowed to self-approve. Someone designated as an approver is not automatically allowed to use the privilege being reviewed.

For sensitive tasks, policies may require an approver distinct from the requester and belonging to a group authorized for that resource. Approvals must bind to specific user identity, action, resource, profile, and time window. Changing an element beyond the approved scope must trigger re-evaluation.

A ticket marked "approved" for another server or task is insufficient to grant access. Also verify the ticket has not been canceled or revoked and remains valid.

## 5. Decision outcomes and combination rules

For illustration, this lesson uses three outcomes. Real products may use different names or response models.

| Outcome | Meaning | What is the PEP allowed to do? |
|---|---|---|
| `DENY` | Request is prohibited, lacks required data, or cannot be evaluated safely | Block privileged action and log appropriate reason |
| `PENDING` | Request lacks completable prerequisites, such as step-up MFA or approval | Guide completion of prerequisites; do not grant privilege, return secret, or open session |
| `ALLOW` | Request accepted within defined scope and conditions | Execute only after applying all mandatory obligations |

In this lesson's model, **deny is the default**. Policies must also specify how multiple matching rules combine. For example, choosing "explicit deny overrides allow": a suspended account remains blocked even if it still belongs to the operations group.

This is a design choice that must be declared and tested, not an assumption that all engines evaluate order identically. Avoid letting a broad allow rule accidentally shadow production safeguards.

### Mandatory obligations and explanatory info

Decisions must distinguish between:

- **Mandatory obligations:** required proxy, session recording, JEA profile, expiration time, no credential export, file-transfer limits.
- **Explanatory info:** reasons, rule IDs, handling hints, or operator descriptions.

The PEP must not ignore unsupported obligations. If policy requires session recording yet the recorder is unavailable, receiving `ALLOW` from the PDP is still insufficient to open the session.

An illustrative response:

```json
{
  "decision_id": "dec-8812",
  "request_id": "req-7421",
  "effect": "ALLOW",
  "policy_version": "pam-prod-v17",
  "subject_id": "user:linh",
  "resource_id": "server:payments-prod-02",
  "account_id": "account:payments-operator",
  "action": "session.start",
  "profile": "service-restart",
  "activate_before": "2026-11-26T02:01:00Z",
  "access_expires_at": "2026-11-26T02:15:00Z",
  "audience": "pam-session-proxy",
  "obligations": {
    "record_session": true,
    "credential_export": false,
    "file_transfer": false,
    "revoke_on_high_risk": true
  },
  "reason_codes": ["ROLE_MATCH", "CHANGE_APPROVED", "CONTEXT_ACCEPTED"]
}
```

`activate_before` is the deadline to begin executing the decision; `access_expires_at` is when privilege ends. Activating near the expiration mark must not automatically extend access by another 15 minutes. The PEP must check identity, scope, audience, integrity, validity, and anti-replay per the designed protocol.

The JSON response above is not inherently tamper-resistant. Transmitting and consuming decisions requires an authenticated channel or a verification mechanism such as signatures with proper key management and anti-replay. Merely adding a `decision_id` field does not prevent reuse.

## 6. JIT grant and JEA enforcement flow

A complete flow for a production service-restart request might proceed as follows:

1. User authenticates. The gateway resolves identity from a trusted session and normalizes the requested resource, account, and action.
2. PDP retrieves needed attributes from PIP; verifies source and freshness per policy.
3. If step-up MFA or approval is needed, PDP returns `PENDING`. The system waits for prerequisites to complete without creating usable privileges yet.
4. Once prerequisites are satisfied, PDP re-evaluates the entire request against current context. A prior approval does not bypass this step.
5. PDP returns `ALLOW` with scope, JEA profile, activation deadline, access expiration, and obligations.
6. PEP verifies the decision. The provisioner creates temporary access; the system confirms target-side revocation and constraints can be enforced. If preparation fails, the flow must not be considered granted; partially created permissions must be rolled back or routed to remediation.
7. Proxy prepares session recording, applies file-transfer limits, and connects with a managed credential. The user receives only capabilities within the permitted profile.
8. Session launch, privilege usage, risk changes, and termination events are correlated back to the initial decision.
9. Upon expiration or a revocation event, the system removes temporary access and handles sessions/tokens per enforcement capability. A reconciler verifies target state rather than merely trusting that a revocation job was dispatched.

JIT access expiring in the orchestrator does not guarantee open sessions lose access. For instance, removing a member from a group may not strip privileges already cached in an active login session or token. The architecture must define whether to close sessions, invalidate tokens, remove target rights, or combine methods.

Similarly, changing a password usually does not terminate all already-authenticated sessions. Credential rotation is one part of the access lifecycle; session termination and privilege revocation require dedicated design.

## 7. Policy evaluation pseudocode

The pseudocode below illustrates the order of reasoning, not directly deployable code. Data-fetching functions require authentication, timeouts, error handling, and explicit freshness contracts.

```text
evaluate(request, trusted_context):
    if not valid_request_shape(request):
        return DENY("INVALID_REQUEST")

    subject = resolve_authenticated_subject(trusted_context)
    resource = resolve_managed_resource(request.resource_id)
    if subject is UNKNOWN or resource is UNKNOWN:
        return DENY("UNRESOLVED_IDENTITY_OR_RESOURCE")

    facts = load_authoritative_facts(subject, resource, request.action)
    if missing_or_stale_required_facts(facts):
        return DENY("REQUIRED_CONTEXT_UNAVAILABLE")

    if explicitly_denied(subject, resource, request.action, facts):
        return DENY("EXPLICIT_DENY")

    profile = resolve_permitted_profile(subject, resource, request.action)
    if profile is NONE or not request_within_profile(request, profile):
        return DENY("OUT_OF_SCOPE")

    if facts.risk == HIGH or facts.device_state == NONCOMPLIANT:
        return DENY("CONTEXT_REJECTED")

    if subject.type == HUMAN:
        if not fresh_required_mfa(facts):
            return PENDING("STEP_UP_REQUIRED")
    else:
        if not valid_bound_workload_identity(facts):
            return DENY("WORKLOAD_IDENTITY_REJECTED")

    if approval_required(profile):
        if approval_expired_cancelled_or_wrong_scope(facts):
            return DENY("APPROVAL_INVALID")
        if approval_not_yet_granted(facts):
            return PENDING("APPROVAL_REQUIRED")

    if not enforcement_capabilities_available(profile, facts):
        return DENY("ENFORCEMENT_UNAVAILABLE")

    expires_at = minimum_of(
        requested_end_time(request),
        profile_maximum_end_time(profile),
        approved_window_end(facts),
        applicable_credential_or_identity_expiry(facts)
    )
    if expires_at <= now():
        return DENY("NO_VALID_ACCESS_WINDOW")

    return ALLOW(bound_scope(request, profile), expires_at,
                 mandatory_obligations(profile), policy_version())
```

In the pseudocode, non-applicable bounds are excluded from the minimum calculation; missing mandatory bounds must fail validation earlier. Never treat "missing data" as an infinite lifetime to bypass a required limit.

`ALLOW` still requires final verification at the PEP. State changes can happen between evaluation and usage; critical conditions must be bound into the decision or re-checked right before execution.

## 8. Policies for service accounts and workloads

Human flows cannot be copied verbatim to services. A background application should not use a human admin account or receive a permanent MFA exemption merely because no human clicks approve.

The policy engine must evaluate verified workload identities and corresponding constraints:

- Which environment does the workload belong to, who owns it, and from what source was it deployed?
- Is the identity bound to the exact workload or execution environment via available mechanisms?
- Which secrets may the service use, which resources may it connect to, and which actions may it perform?
- What lifetime do credentials have, how are they rotated, and how does the application handle credential changes?
- Is plaintext secret retrieval allowed, or may only a broker connect on its behalf?
- When a workload is flagged as compromised, what mechanism blocks further issuances and handles existing privileges?

For example, `workload:invoice-batch-prod` may only request credentials for a reconciliation-table reader role on a registered database. It cannot use this permission to open an SSH session or retrieve secrets from another environment. The database read permission itself must still be configured on the database, not merely written in policy engine metadata.

For automated rotation, restrict the identity calling rotation tasks separately. Permission to rotate a secret does not necessarily include permission to view the secret value or access applications with the rotated secret.

## 9. Changing signals, re-evaluation, and revocation

Evaluation at session open is necessary but insufficient for prolonged privileged access. An account may be suspended, a ticket canceled, or a device flagged compromised after access was granted.

Complementary approaches include:

- **Periodic re-evaluation:** bounds how long an old decision can be used, though not instantaneous.
- **Event-driven evaluation:** processes change signals from identity, ticketing, or detection systems; requires reliable delivery and reconciliation for missed events.
- **Short-lived decisions or leases:** shrinks privilege lifetime when conditions can no longer be confirmed; must account for connectivity-loss impact.
- **Enforcement-point revocation:** closes sessions or strips permissions where ongoing activity can actually be stopped.

Example workflow upon receiving a high-risk device signal:

1. Block new privileged requests from the affected identity or device.
2. Correlate the signal with active leases, sessions, and temporary privileges.
3. Issue revocation decisions per policy; dispatch requests to PEPs and target systems.
4. Verify session closure, privilege removal, and token invalidation where supported.
5. Alert when actions fail; isolate via pre-designed alternate measures if needed.
6. Record detection, decision, execution timestamps, and remaining privileges for incident response.

Do not mark "revoked" simply because a message was queued. Distinguish between request dispatched, PEP acknowledged, and target state verified. Revocation latency must be observed and factored into design risk limits.

## 10. Caching, dependency failures, and availability

Because the policy engine sits on the authorization path, its failure can impact operations. Improving availability must preserve control boundaries.

### Policy caching and decision caching are different

Caching an integrity-checked policy bundle allows a PDP to evaluate locally if policy distribution is interrupted. However, dynamic facts like suspension status or tickets still have separate freshness rules. A valid policy bundle does not make stale facts valid.

Caching `ALLOW` decisions risks reusing access out of context. If decision caching is permitted, keys and usage conditions must cover all relevant factors: subject, auth session or workload, resource, account, action, profile, policy version, lifetime, and governing attributes. Policy must define cache invalidation; for sensitive tasks, not reusing authorization decisions is often the right choice.

| Scenario | Example design behavior |
|---|---|
| PDP cannot evaluate new request | Do not grant new privileged access; return trackable error |
| Cannot retrieve required ticket status | Block ticket-dependent request; do not treat as approved |
| Cannot download new policy bundle | Use verified bundle only within defined validity window; block new requests past limit |
| Recorder unavailable when session recording is mandatory | Do not open sessions requiring recording |
| Cannot write required pre-grant evidence | Block grant unless a policy-approved durable buffer exists |
| Control connection lost during active session | Apply pre-defined active-session policy, such as short lease or terminate past deadline |

"Fail closed" must be defined per action and phase. Blocking new grants does not automatically dictate terminating all active sessions immediately. Behavior for active sessions must balance security and operational needs, be pre-approved, and be enforced consistently.

For availability, deploy multiple PDPs, distribute versioned policies, authenticate service communications, set finite timeouts, monitor attribute sources, and synchronize clocks. These reduce outages without permitting failures to silently convert into `ALLOW`.

### Emergency access

Break-glass is a pre-designed emergency access path with protected identities or credentials, minimal scope, and appropriate evidence. It is not a `catch` branch returning `ALLOW` when the PDP or PIP fails.

The design must specify trigger conditions, authorized users, how access is obtained when central components are down, durable local logging, lifetimes, notifications, and post-use reconciliation. Approval rules must fit expected emergency scenarios; do not assume approvers or ticketing systems will always be reachable. Afterward, check for residual permissions and rotate credentials per established procedure.

## 11. Policy lifecycle governance

Changing policy changes infrastructure access capabilities. Permission to edit policies must be controlled proportionally to the privileges policies can grant.

A release workflow can include:

1. Document purpose, resource owner, and affected scope.
2. Author policy with clear semantics for denies, missing attributes, conflicts, and enforcement obligations.
3. Require independent review based on sensitivity; prevent someone from expanding their own access and self-approving.
4. Test allow, deny, and dependency-failure cases on secret-free test data.
5. Assess impact via simulation or observe-only mode if supported; during this phase, existing controls must continue enforcing live access.
6. Deploy versioned policies, monitoring anomalous denial rates and obligation enforcement.
7. Maintain rollback to known versions and handle grants, leases, or sessions issued under prior versions separately.

Policy rollback does not automatically revoke grants issued under a faulty policy. If a release over-granted access, locate affected decisions and sessions, re-evaluate, revoke, or handle via incident response.

Never place secrets in policies, logs, or test datasets. Policies should reference credential or resource IDs; secret values belong in secret-storage and usage mechanisms.

## 12. Audit evidence and explainability

A record saying "user was permitted access" is rarely enough to explain why and prove privileges were used within bounds. Decisions must connect to execution and termination state.

| Evidence group | Suggested fields or content |
|---|---|
| Correlation | Request ID, decision ID, session ID, lease ID, ticket or approval ID |
| Subject and scope | Stable user/workload ID, target account, resource, action, and profile |
| Decision | Outcome, reason codes, policy version, matched rules |
| Evaluation context | Attribute sources, observation timestamps, freshness, and values needed for explanation |
| Timing | Request, evaluation, activation, expiration, and revocation timestamps |
| Enforcement | Handling PEP, applied obligations, errors, and confirmation results |
| Session and incident | Session recording reference, risk events, termination decision, and residual access |

Evidence collection must minimize data by purpose and retention policy. Do not log passwords, tokens, private keys, or full sensitive payloads merely to explain a decision. Session recordings can also contain sensitive data and require access controls, integrity protection, and retention management.

User-facing messages and investigative logs may differ in detail. Requesters need to know next actions, such as completing MFA; they do not need internal rule details or lists of privileged accounts they lack access to view.

A concrete audit question is: "Why was user Linh allowed to restart the service on the payments server at 09:00?" The system should point to the policy version, ticket scope, verified conditions, enforced profile, and how access terminated.

## 13. Common design mistakes

| Mistake | Consequence | Better design approach |
|---|---|---|
| Checking only admin group membership | Broad access untied to specific purpose or resource | Combine group/role with resource scope, action, and conditions |
| Trusting client-supplied attributes | Callers can escalate their own privileges | Use authenticated identities and attributes from authoritative sources |
| Treating approval as permanent grant | Old tickets reused after context changes | Bind approvals to scope, lifetime, and re-evaluate before activation |
| PEP ignoring unsupported obligations | Policy looks strict while actual access remains broad | Check enforcement capability and block if mandatory obligations lack support |
| Merging session-launch and secret-read permissions | Credentials extracted for unmonitored out-of-band use | Separate actions, permissions, and respective access paths |
| Caching `ALLOW` keyed only by user ID | Decisions reused for wrong resource or task | Bind full scope and expiration, or do not cache decisions |
| Removing only group membership on JIT expiry | Active sessions or tokens retain permissions | Combine target revocation, session/token handling, and state verification |
| Allowing access on dependency failures to avoid disruption | Loss of control during degraded operation | Predefined failure behavior, HA, and controlled emergency path |
| Not recording policy version | Difficult to reconstruct decision rationale | Store version ID and minimal required input evidence |
| Unprotected policy administration | Policy editors can grant themselves stronger privileges | Control edit rights, require approval, and audit policy changes |

## 14. Practice scenario

Suppose an operations team has three request types on the production payments cluster:

- `service.status`: view service status using a read-only profile.
- `service.restart`: restart the exact designated service.
- `credential.read`: extract administrative credential values outside PAM.

An illustrative policy permits the operations team to request the first two actions via proxy from compliant devices with fresh MFA. Restart requires an accurately scoped ticket and independent approval. Both profiles are time-bounded and recorded per policy. `credential.read` is denied to this group. Assume conditions unmentioned in each row below are met.

| Request or event | Expected outcome | Explanation |
|---|---|---|
| View status with read-only profile, conditions met | Scoped `ALLOW` | Privilege excludes restart or credential export |
| Restart, ticket not yet approved | `PENDING` | No privileged grant created or session opened |
| Restart, ticket approved for another server | `DENY` | Approval does not cover requested resource |
| Restart, account just suspended | `DENY` | Explicit deny overrides allow conditions |
| Retrieve plaintext admin credential | `DENY` | Outside the group's permitted scope |
| Open session when proxy cannot record mandatory session | Session not opened | Enforcement obligation unsatisfied |
| High-risk signal arrives during active session | Trigger revocation workflow | Must confirm outcomes at PEP and target system |
| Permission removal sent but target unresponsive | Revocation not yet confirmed | Log incomplete state and trigger remediation |

When designing your own policy, answer these questions:

1. Which source confirms a resource belongs to the production payments cluster, and how long is that data considered fresh?
2. What actually prevents the engineer from opening a shell outside the granted profile?
3. How are partially created permissions rolled back if session launch fails?
4. Which events invalidate a decision early, and how is permission removal verified?
5. From a session ID, can you trace back to the approver, policy version, and execution evidence?

The policy engine proves its worth when every decision ties tightly to permission scope, contextual evidence, and enforcement capability. In PAM architecture, the chain of decision, temporary grant, task restriction, session monitoring, and revocation verification creates operable and auditable privileged access control.
