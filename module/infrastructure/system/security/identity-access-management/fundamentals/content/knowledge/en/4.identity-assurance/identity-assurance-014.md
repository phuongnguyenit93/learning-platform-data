# Risk-Based Assurance: Identity Assurance Grounded in Risk

## 1. Why Successful Authentication Is Not Enough

An employee signs in to the admin portal using valid account credentials. That answers part of the question "how did the accessing party prove right to use the account?" It does not fully answer other questions:

- To what extent has the identity bound to that account been verified?
- Is the current authentication evidence strong enough and fresh enough for the upcoming operation?
- Do the device, session, and receiving application show signs of compromise?
- If this operation is performed without authorization, how severe would the consequences be?
- Is the account actually permitted to perform that operation?

**Risk-based assurance** is determining and requiring an assurance level matched to the risk of each access or action. The system combines resource sensitivity, action impact, existing identity and authentication evidence, and contextual signals to decide whether additional controls are needed.

For example, the same signed-in account:

| Scenario | Illustrative Handling |
|---|---|
| Reading routine internal documents from a familiar device | Allow if permissions and current evidence satisfy policy |
| Changing payroll bank account | Require fresh additional authentication, change notification, and appropriate anti-abuse controls |
| Exporting a large customer dataset from an unmanaged device | Block export or route to an approval flow per policy |
| Granting administrative privileges in a session showing signs of compromise | Deny, handle the session, and escalate the event to operations |

These decisions are design examples, not mandatory rule sets for every system. An organization must define policies based on its actual resource types, threats, and impact levels.

In IAM, this approach connects authentication, MFA, session management, RBAC/ABAC, SSO, and privilege management. It creates no new permissions: someone passing additional authentication must still hold permission for the requested resource and action.

## 2. Distinguishing Risk, Assurance Levels, and Permissions

### 2.1. Risk Is Potential Loss

A useful mental model is:

> Risk depends on the likelihood of unauthorized behavior and the impact if that behavior succeeds.

This is a conceptual model. In practice, likelihood is typically estimated via rules, statistics, or models. A risk score of 80/100 does not automatically mean an 80% probability of account takeover.

Two requests from the same session can carry different risks. Reading a general announcement and altering administrator permissions carry vastly different impacts, despite sharing the same network address and device.

### 2.2. Assurance Levels Reflect Strength of Evidence

Assurance levels relate to what evidence the system holds and how far it can rely on it:

- **Initial identity verification:** through which process and with what evidence was the account bound to a person or organization?
- **Authentication:** how does the accessing party prove control over authentication factors? Do those factors resist relevant threats?
- **Identity federation:** via which mechanism does the application receive authentication results from an identity provider, and how did it verify those results?
- **Session continuity:** is evidence from an earlier login still suitable for the current request, or has it grown stale or been weakened by new events?

When encountering terms like IAL, AAL, and FAL, understand that they describe different facets of identity assurance. One should not collapse them into one aggregate score and infer that multi-factor login compensates for a weak initial identity-binding process.

A passkey or security key can provide strong authentication evidence for an account. Using it alone does not prove the account owner's legal name or employment status was thoroughly verified.

### 2.3. Permissions Define Which Actions Are Allowed

RBAC can specify which roles an employee holds. ABAC can evaluate department, data classification, device, or resource attributes. Risk-based assurance adds conditions on assurance levels and context when enforcing those permissions.

Access grant conditions can be expressed as:

```text
Allow when simultaneously satisfied:
  identity/account remains valid
  AND permitted for the action and resource
  AND satisfies policy minimum assurance level
  AND context satisfies access conditions
  AND no mandatory blocking condition applies
```

For example, an accountant has permission to propose a payment but lacks permission to self-approve an item they created. Completing extra MFA must not override this separation-of-duties rule.

## 3. Determining Required Assurance from Resources and Actions

Design should start from the resources and actions needing protection. Starting solely from "does this login look suspicious?" easily misses sensitive operations occurring inside an otherwise normal-looking session.

For each action group, determine:

1. Which data or privileges can be exposed, modified, or granted?
2. Are consequences reversible, and how long does remediation take?
3. Which people or workloads are permitted to execute it?
4. What minimum authentication evidence, freshness, and device conditions apply?
5. When risk signals rise or data is missing, how far may the system degrade access?

Example of an internal policy matrix:

| Action | Baseline Conditions | Illustrative Assurance and Additional Controls |
|---|---|---|
| View internal announcements | Account active, has read permission | Active session and no blocking conditions |
| View sensitive HR data | Within assigned data scope | Accepted authentication method; apply device conditions if policy requires |
| Change authentication factor | Valid user in account management flow | Appropriate verification via existing factor or controlled recovery flow; change notification |
| Grant administrative role | Permitted to propose or approve grants | Recent strong auth, independent approval if needed, time-bound permissions |
| Bulk data export | Permitted to export exact dataset | Quotas, device controls, monitoring, and approval by impact level |

Baseline conditions are a **mandatory floor**. Low risk scores must not lower minimum authentication requirements for privileged features.

Factors like authentication freshness, privilege elevation duration, or change waiting periods should be configured per action group. No single timeout fits every business function.

## 4. Risk Signals: Useful, Yet Limits Must Be Understood

### 4.1. Common Signal Categories

| Signal Category | Examples | Limits to Remember |
|---|---|---|
| Account and lifecycle | Account locked, recently recovered, newly received new role | Locks or revoked permissions can be direct blocking rules, not merely risk-score additions |
| Authentication evidence | Method used, authentication timestamp, step-up results | "Has MFA" does not sufficiently describe phishing resistance or how factors combine |
| Device | Management state, device attestation, compliance status | A device-recognition cookie is not equivalent to proof of a managed device |
| Network | IP address, corporate network, inferred location, proxy signals | VPNs, NAT, mobile handoffs, and geolocation errors can reduce signal accuracy |
| Behavior | Data download frequency, unusual operation sequences, habit changes | Legitimate job changes can trigger anomalies; history may also be sparse |
| Resource and action | Data sensitivity, permission grants, bulk actions | Business impact must be defined by policy and resource context |
| Session and security events | Reported lost device, suspected token leak, revoked factor | Must know whether events affect a specific account, session, or token |

An "impossible travel" location between two accesses is a sign to investigate. It does not by itself prove account compromise, since two requests might exit through different network egress points.

Similarly, logging in from the internal network does not prove the device is safe. A valid device also does not prove every action from the session was intentionally performed by the right person.

### 4.2. Signal Quality Is Part of the Decision

Each signal should carry source metadata and observation time, alongside states such as `known`, `unknown`, or `stale`. The system must clearly distinguish:

- "Device non-compliant."
- "Compliance data unavailable."
- "Compliance data expired past acceptable age."

These three states can lead to different handling. A failing device-check service must not automatically turn devices into "safe."

Not all sources are equally trustworthy. Client-submitted attributes can only be used within corresponding trust bounds; clients must not self-declare `risk=low`, `managed=true`, or `mfa_passed=true` to decide access permissions.

### 4.3. Avoid Mechanical Score Addition

Signals can be correlated. "New IP," "new country," and "new network" may all stem from turning on a VPN once. Summing all three as independent evidence easily generates excessive false alerts.

Conversely, a signal that an account is suspended must not be neutralized by multiple favorable signals. Mandatory states must be enforced via separate policy rules before considering risk-based adjustments.

## 5. From Signals to Control Actions

A useful five-step decision flow:

1. **Identify the request:** subject, session, client, action, resource, and organization scope.
2. **Check baseline conditions:** account status, active permissions, business limits, and blocks.
3. **Determine required evidence:** authentication type, freshness, device conditions, or approvals.
4. **Evaluate context:** risk signals, data quality, and anomalous situations.
5. **Enforce decision:** allow, request additional steps, restrict, deny, or escalate.

```mermaid
flowchart TD
    A[Access or operation request] --> B{Account and permissions valid?}
    B -- No --> C[Deny and record reason]
    B -- Yes --> D[Determine required assurance level]
    D --> E[Evaluate evidence and context signals]
    E --> F{Mandatory blocking condition?}
    F -- Yes --> C
    F -- No --> G{Evidence sufficient and fresh?}
    G -- Yes --> H[Allow within granted scope]
    G -- No --> I{Suitable supplemental flow exists?}
    I -- Yes --> J[Controlled step-up or approval]
    J --> K[Re-evaluate request]
    K --> B
    I -- No --> L[Restrict or deny per policy]
```

Outcomes are not just "pass" or "prompt MFA":

| Outcome | When Useful | Enforcement Condition |
|---|---|---|
| Allow | Permissions, evidence, and context all comply | Permit only the evaluated action and scope |
| Step-up | Missing evidence can be supplied via an appropriate flow | Accept only policy-permitted methods |
| Restrict | Can offer a less sensitive subset of features | Restrictions must be enforced at server/API |
| Hold for approval | Business requires authorized reviewer check | Do not execute action prior to valid approval |
| Deny or revoke | Blocking condition or severe compromise indicator | Enforce at relevant enforcement points and log event |

Business approval and additional authentication solve two different problems. Having an expense approver does not mean the initiator met authentication requirements; completing MFA also does not replace an independent approver.

## 6. Step-Up Must Supply the Exact Missing Evidence

**Step-up authentication** requests additional authentication evidence when current evidence does not cover the current operation. A proper design must answer: what is missing, what does the supplemental flow compensate for, and within what scope does the result remain valid?

### 6.1. Require Methods Matched to Threats

Prompting to re-enter a password can refresh one piece of evidence, yet does not create multi-factor authentication. Entering the same secret type twice also does not implicitly create two independent factors.

When the threat is credential phishing, policy should consider the phishing resistance of deployed authentication methods. An extra push prompt that users can accidentally approve still carries its own limits.

Users should not be allowed to pick any convenient method if some methods do not meet requirements for the operation. If suitable methods are missing, a controlled separate handling flow is needed rather than lowering operation requirements.

### 6.2. Distinguish Recent Authentication from Newly Refreshed Sessions

A recently extended session or newly issued token does not necessarily mean the user just reauthenticated. Policy must rely on authentication evidence and actual authentication timestamps, per semantics supplied by the identity system.

For example, the rule "granting admin rights requires appropriate authentication within 5 minutes" must be checked against an authentication event satisfying that rule. The 5-minute figure here is merely an illustrative choice; re-issuing a token an hour later must not turn old evidence into fresh evidence.

### 6.3. Scope Results and Re-Evaluate After Step-Up

Completing step-up should not unlock every sensitive feature indefinitely. Validity can be scoped by action, resource, session, time, or single use.

After step-up, the server must re-check active permissions and conditions. While the user was completing additional authentication, roles may have been revoked or resources modified.

For high-impact transactions, clarify exactly which content the user is confirming. If monetary amounts, recipients, or grant scopes change, earlier confirmation outcomes should not automatically carry over to the new request. Authentication step-up and transaction-content binding are two pieces that must be designed together.

### 6.4. Enrollment and Recovery Must Not Become Shortcuts

Adding a new MFA factor, changing a recovery email, or resetting a password are all sensitive actions. Someone controlling a weak session may attempt these actions to persist access.

Enrollment or recovery flows need appropriate evidence and controls—such as verification via an existing factor, additional checks, notices via known channels, or restriction windows for especially sensitive changes. A factor freshly added from a weak flow should not immediately satisfy all high-assurance requirements.

## 7. End-to-End Example: Granting Admin Roles via SSO

Suppose a company runs an admin portal using SSO. User Lan holds a role allowing permission requests and wants to grant an admin role to a colleague for two hours.

Illustrative policy requires:

- Requester and approver must be distinct.
- Requester must authenticate using a method accepted for privileged operations, within a policy-defined freshness window.
- Device must show valid management evidence.
- Grantee must be an active account within the proper administrative scope.
- Grant must carry a reason, duration, and audit trail.

Processing flow:

1. API receives request, identifies Lan's account, grantee, and requested role.
2. Server checks request permission, organizational scope, and status of both accounts.
3. Decision engine observes the current SSO session lacks sufficient authentication evidence, returning a step-up requirement.
4. Application starts an additional authentication flow with the IdP and maintains secure binding to the pending request.
5. After callback, application validates the response and returned authentication evidence, then re-evaluates the request on the server.
6. The request moves to pending approval only once all necessary conditions are met. Step-up does not grant roles automatically.
7. Upon valid approval, the provisioning service re-checks relevant conditions and creates time-bound permissions.
8. Upon expiration or revocation command, the system updates permissions and enforces effectiveness per designed mechanisms.

If Lan completes step-up yet device data shows the device fails conditions, the request must still not proceed. Strong authentication does not fix device compliance state.

### Notes on Passing Evidence via OAuth/OIDC

OAuth concerns access delegation; OIDC adds an identity authentication layer on top of that mechanism. One should not infer a user satisfied a specific assurance level merely because an application holds an access token or logged in via SSO.

Concepts encountered in OIDC integrations:

| Component | Role in Design | Mistakes to Avoid |
|---|---|---|
| `acr` | Expresses authentication context class per bilateral agreement | Treating every `acr` string as an identically ordered tier across all IdPs |
| `amr` | Describes authentication methods per supplied semantics | Inferring factor combinations or phishing resistance the IdP never committed to |
| `auth_time` | Indicates authentication timestamp per protocol and IdP semantics | Using token issuance time to substitute for authentication time |
| `acr_values`, `max_age` | Can be used to request context or freshness in supported flows | Assuming sending a request guarantees the result met requirements |
| Issuer, audience, and protocol checks | Help confirm response came from right party, for right recipient, and right flow | Trusting a claim in isolation from token/response validation and session binding |

Applications must verify actual outcomes per integration contract, including response validity, protocol bindings, and claim semantics. Values sent in requests only express what the application wants to receive; they do not replace checking what was received.

APIs must validate tokens intended for them and enforce API-specific permissions. Do not use ID tokens as a default substitute for API access tokens. If an API needs assurance evidence, that evidence must arrive via a designed trusted mechanism—such as agreed claims or server decisions bound to the request.

## 8. Re-Evaluation During Session Lifecycle

Evaluating risk once at the login screen protects only a single point in time. Afterward, events may occur:

- User switches devices or moves to another access environment.
- Account is suspended or leaves the organization.
- Privileges are added, expire, or are revoked.
- Authentication factor is reported lost or reset.
- System detects data-abuse signals within the active session.

Therefore, evaluation should occur at meaningful points: sign-in, token issuance or refresh, starting sensitive operations, privilege elevation, and upon receiving relevant security events. Not every request needs a remote risk-service call; verified data and caches with explicit lifetimes can be used.

Decision validity must be designed separately for each credential type:

- Revoking a session at the IdP does not guarantee all application sessions end immediately.
- Revoking a refresh token does not automatically invalidate all already-issued access tokens.
- Self-contained tokens can remain accepted until expiration if resources lack suitable status updates or revocation checks.

Token lifetimes, status checks, revocation events, and resource-side re-evaluation can be coordinated. Choices must match latency requirements for revocation and availability. Systems must know the maximum window a revoked permission could still remain usable.

Cached risk decisions must also bind to the exact account, session, client, action, and resource scope. Do not reuse a "can view profile" decision to permit "export all profiles."

## 9. Enforcement Points and Policy Pseudocode

An architecture typically separates these responsibilities, even if consolidated into the same service:

- Signal providers: IdP, device services, account status, and security events.
- Decision point: combines permissions, required assurance, signals, and policies.
- Enforcement point: gateway, API, or resource-owning service.
- Recording point: stores events needed to explain, investigate, and measure decision quality.

The UI can display step-up prompts, yet hiding buttons is not access control. APIs must deny if conditions remain unmet.

The pseudocode below illustrates processing order, not a scoring algorithm or complete implementation code:

```text
evaluate(request, account, session, evidence, signals, policy):
    if account.is_disabled or session.is_revoked:
        return DENY("ACCOUNT_OR_SESSION_INVALID")

    if not authorized(account, request.action, request.resource):
        return DENY("PERMISSION_MISSING")

    required = policy.requirements_for(request.action, request.resource)

    if violates_mandatory_rule(request, account, signals, required):
        return DENY("MANDATORY_RULE_VIOLATED")

    context = assess_context(signals, request, policy)

    if context.requires_block:
        return DENY("CONTEXT_BLOCKED")

    if context.has_unusable_required_signals:
        return policy.decision_when_signals_unavailable(request)

    effective_required = policy.strengthen_requirements(required, context)

    if not evidence.satisfies(effective_required):
        if can_obtain_acceptable_evidence(account, effective_required):
            return STEP_UP(effective_required)
        return DENY("ASSURANCE_INSUFFICIENT")

    if effective_required.needs_approval:
        if not valid_approval_for_current_request(request):
            return HOLD("APPROVAL_REQUIRED")

    return ALLOW(scope=request.scope, obligations=effective_required.controls)
```

`strengthen_requirements` may only adjust within policy-permitted bounds and must never weaken mandatory floors. `evidence.satisfies` must apply explicit rules on evidence type, trusted source, freshness, and subject/session binding, rather than arbitrary string comparison.

An `ALLOW` decision may carry obligations like dataset limits, audit logging, or single-use allowance. The enforcement point must be able to fulfill those obligations; otherwise, the decision must not be treated as fully enforced.

When a request requires step-up or approval, re-evaluate before producing final side effects. Services must also prevent the same confirmation result from being reused across multiple requests beyond permitted scope.

## 10. Workload Identities and Privileged Accounts

### 10.1. Workloads Cannot Be Handled Like Interactive Users

A background service cannot tap MFA confirmations like a human. For workloads, appropriate evidence may come from the runtime platform, certificates, workload identities, federation mechanisms, or short-lived credentials.

For example, a report-export job runs in its declared environment, uses an identity permitted only to read one dataset, and receives tokens with the exact audience. If that same identity appears in an unexpected environment or requests broader permissions, the system can deny token issuance, restrict rights, or require deployment approval flows.

Conditions must tie to trusted evidence sources. An `environment=production` field self-declared by the workload is insufficient to prove it runs in production.

The goal remains least privilege: separate per-workload identities where appropriate, narrow access scopes, managed credentials, and clear issuance/revocation lifecycles. Do not apply user assurance tiers directly to workloads without an appropriate model.

### 10.2. Privileges Need High Assurance Floors and Explicit Durations

For administrative accounts or actions, strong authentication, just-in-time elevation, approvals, time-bound permissions, and monitoring can be combined. Low risk should not turn a regular account into a standing administrator.

Emergency access accounts need a dedicated policy: who may use them, when, which limits apply, and who reviews afterward. Activation must be logged and alerted by design. Do not use "emergency" as a blanket exception dropping all conditions without accountability.

## 11. When Signal or Step-Up Services Fail

Risk-service outages are operational scenarios that must be designed beforehand. Distinguish:

- Risk evaluated as low.
- Unable to compute risk.
- Required signals are stale.
- Step-up method temporarily unavailable.

All four should not map to "allow." A graceful-degradation policy may preserve low-sensitivity reads within defined scopes while pausing permission grants, sensitive data exports, or recovery info changes when mandatory evidence is missing.

Operational principles:

- Set timeouts and latency budgets for dependent services.
- Use cached decisions only within permitted scopes and durations.
- Never let a cached decision bypass known revocation events.
- Never silently downgrade from a mandatory authentication method to a weaker one upon error.
- Provide controlled support or recovery paths for legitimate users.
- Maintain rollback capability to known-good policy versions while keeping necessary baseline controls.

Choosing deny when mandatory conditions are missing does not mean locking down the entire system because an auxiliary signal failed. Decisions must be scoped to the action and the conditions that action genuinely requires.

## 12. Logs, Privacy, and Explainability

A decision should carry enough trail to answer: what was requested, which policy applied, did evidence comply, and why did the system allow or block?

Minimized record example:

```json
{
  "decision_id": "dec-example-014",
  "subject_ref": "user-ref-42",
  "action": "admin.role.grant.request",
  "resource_ref": "role-ref-7",
  "policy_version": "example-v3",
  "decision": "STEP_UP",
  "reason_codes": ["AUTHENTICATION_TOO_OLD"],
  "signal_state": {
    "device_management": "known",
    "network_context": "unknown"
  }
}
```

This is an illustrative structure. Account, session, or resource references can still be sensitive data requiring access control. Do not log passwords, OTPs, recovery codes, session cookies, access tokens, or refresh tokens in decision logs.

Collecting behavioral and location signals requires specific purposes, granularity limits, retention periods, and restricted access. Do not collect every available datum simply because a model might use it.

User notices should be clear enough to show the next step, such as "You need to reauthenticate to modify admin permissions." Investigation details and sensitive detection rules belong to appropriate operational roles. When wrong decisions occur, a review mechanism is needed without turning customer support into an authentication bypass.

## 13. Measuring Effectiveness and Phased Rollout

The goal is not generating the maximum number of MFA prompts. The goal is reducing unauthorized access likelihood and impact while keeping legitimate flows usable.

Metrics should be examined together:

| Metric | What to Investigate |
|---|---|
| Step-up prompt rate and completion rate | Is excessive friction created, or do specific user groups repeatedly fail to complete? |
| Confirmed false-deny rate | Which rules or signal sources are disrupting legitimate access? |
| Incidents confirmed to bypass controls | Are signals missing, conditions wrong, enforcement points misplaced, or revocation delays too long? |
| Decision latency and missing/stale signal rate | Are dependent services making policy hard to enforce? |
| Effective revocation time | How long does it take revoked permissions or sessions to stop being accepted at resources? |
| Exception counts and support interventions | Are frequent workarounds or unresolved root causes present? |

High block rates do not prove good controls; low block rates also do not prove safety. Metrics must be correlated with verified events and usage context. When reliable incident labels are lacking, explicitly note limits in measuring true positives or misses.

A sensible rollout roadmap:

1. Inventory sensitive actions and define assurance floors per group.
2. Verify evidence sources, claim meanings, and policy enforcement points.
3. Shadow-observe new rules on permitted flows while continuing to enforce existing protections.
4. Roll out gradually to small scopes, monitoring errors and user impact.
5. Expand after establishing recovery, graceful degradation, and policy rollback paths.
6. Re-evaluate when new resource types, authentication methods, or threats emerge.

## 14. Design Mistakes Easy to Make

| Mistake | Consequence | Design-Level Fix |
|---|---|---|
| Treating low risk score as enough to grant all permissions | Violates least privilege and separation of duties | Enforce permissions and assurance floors independently of risk score |
| Treating all MFA as equivalent | Evidence mismatches the operation's threats | Define accepted methods and outcome verification |
| Evaluating risk only at login | Misses permission changes, revocations, and in-session abuse | Re-evaluate on sensitive operations and relevant events |
| Trusting browser-asserted outcomes | Clients can manipulate access conditions | Verify evidence at server and trusted sources |
| Successful step-up unlocks the whole session long-term | Usage scope exceeds the supplemental auth purpose | Scope results by duration, action, and resource |
| Treating missing data as safe | Service outages or stale signals weaken controls | Handle unknown/stale states via explicit policy |
| Assuming SSO logout immediately revokes all access | Application sessions or tokens remain accepted | Design and measure revocation effectiveness per resource |
| Ignoring recovery and factor enrollment flows | Side paths undermine primary assurance requirements | Bring factor lifecycles into the same assurance model |

## 15. Self-Check Through Scenarios

**Scenario 1: user traveling for business.** An employee authorized to view records triggers a new-location alert yet uses a managed device and compliant authentication method. Should the account be locked immediately?

One cannot conclude solely from a new location. Location signal quality, requested action, active evidence, and other signals must be weighed. If policy permits, additional authentication or restricting sensitive operations can apply. A single contextual signal should not be treated as absolute proof of account takeover.

**Scenario 2: accountant passes MFA without approval permission.** Should the payment be approved?

No. Compliant authentication evidence only satisfies the assurance condition. Approval permissions and separation-of-duties rules must still be checked.

**Scenario 3: token freshly issued, authentication occurred hours ago.** Does this count as just reauthenticated for an admin operation?

Not automatically. Evidence of an authentication event meeting requirements and its timestamp must be checked. Token issuance time does not replace authentication time.

**Scenario 4: risk service unresponsive when user requests sensitive data export.** Can it pass because the session is active?

Only if policy explicitly defines that existing evidence remains sufficient for the operation in that scenario. If mandatory conditions are missing, hold, restrict, or deny per design. An active session does not compensate for missing mandatory data.

**Scenario 5: background workload needs extra permissions.** Can an operator's MFA mechanism permanently elevate the workload's permissions?

The two identities should not be conflated. An operator can approve a change per workflow, while the workload must still receive permissions via its own identity, environment evidence, and credential lifecycle. Added permissions require appropriate scope and duration.

After this lesson, learners should be able to explain an access decision using four concrete elements: the action and its impact, current permissions, available assurance evidence, and contextual conditions. From there, they can choose fitting controls, locate enforcement points, and know when to re-evaluate.
