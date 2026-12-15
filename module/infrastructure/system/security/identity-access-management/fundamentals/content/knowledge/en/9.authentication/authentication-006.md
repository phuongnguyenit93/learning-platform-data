# Adaptive authentication

A user logging in from a familiar device to view personal information does not create the same context as an access from a new environment to modify administrative privileges. Adaptive authentication adjusts authentication requirements based on context, rather than applying an identical sequence of steps to every access. This approach is also known as risk-based authentication. [OWASP: Adaptive or Risk Based Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#adaptive-or-risk-based-authentication).

The goal is not to prompt for MFA as little as possible or to block every unusual behavior. The goal is to match requirements to the risk and impact of the operation while maintaining the system's minimum protection level. A sound design must be able to explain why it allowed continuation, required additional authentication, or denied a transaction.

## 1. The problem adaptive authentication solves

Suppose a SaaS service has business users and per-tenant administrators. An initial static policy requires a password at login and maintains a session for a period of time. Once a user has a session, the system allows any action permitted by their role.

That design leaves a gap: the same session can be used under very different circumstances. The user might have just recovered the account, switched devices, exhibited signs of session hijacking, or initiated an action with a far higher impact than viewing a dashboard.

Adaptive authentication adds a layer of context evaluation at necessary points. In this lesson's example, those points include login, adding an authenticator, changing recovery methods, exporting data, and modifying administrative roles.

However, this layer does not fix every other flaw. If the backend fails to check the tenant, strong authentication can still accompany cross-tenant access bugs. If permission data was revoked yet the API reads stale cache, a low risk score does not make the old permission valid.

## 2. Distinguishing risk, authentication evidence, and access rights

Three questions must be handled separately:

| Aspect | Question | Example data |
|---|---|---|
| Risk | What suspicious indicators does this situation show? | New device, unusual network source, recent security events |
| Authentication evidence | Which authentication mechanism did the subject perform and when? | Verified method, authentication timestamp, user verification result if any |
| Authorization | Is the subject permitted to perform this action on this resource? | Role, permission, tenant, assignment status |

A familiar IP address is a contextual signal, not an independent authentication factor. NIST also distinguishes fraud indicators from authenticators: indicators do not replace authentication factors or alter a transaction's assurance level on their own. [NIST SP 800-63B: Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b.html#aal).

From that, the lesson's design keeps one rule: favorable context does not create an authenticated identity. Users must still have valid login evidence or an accepted session before reading private data.

Similarly, `riskScore = 10` does not mean the user “has completed MFA”, and `riskScore = 90` does not prove with certainty the person is an attacker. A score is a decision input whose meaning depends on the specific model, data, and policy.

## 3. Input signals and their limitations

Commonly used signal groups include network, location, device, access time, behavior, and account security events. OWASP outlines these signal categories in guidance on risk-based authentication. [OWASP: Adaptive or Risk-Based Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#adaptive-or-risk-based-authentication).

For the illustrative service, the following evaluation table can be built:

| Signal | Question to ask | Limitation to handle |
|---|---|---|
| Access network | Does the network source differ from history or show abuse signs? | VPNs, NAT, and proxies cause many users to share or change IPs |
| Device or browser | Are there significant changes compared to known data? | Many attributes can be modified or match across machines |
| Estimated location | Does it conflict with recent history? | IP geolocation does not accurately reflect physical location |
| Time | Does the access time differ from habits? | Shift work, travel, and time zone changes create legitimate variance |
| Account events | Were there recent recoveries, password changes, or added authenticators? | A legitimate event still needs context; it does not equal takeover |
| In-session activity | Are speed or action sequences unusual? | Legitimate jobs, assistive tools, and role changes can shift patterns |
| Action impact | Does the upcoming operation carry high impact? | This is a business requirement, not merely a signal about the user |

An “impossible travel” label must be interpreted cautiously. Two distant geolocations can stem from proxies or network routing changes rather than proving someone traveled at unrealistic speed. In the illustrative design, this signal triggers additional evaluation; it does not permanently lock the account by itself.

Useful signals must include provenance, observation timestamp, and confidence. If there is only a raw value without knowing when it was measured or who supplied it, the system cannot use it safely.

## 4. Establishing data trust boundaries

A browser can send OS info or a device label, but the client must not self-declare that the device is trusted. Likewise, a header set arbitrarily by a caller is not the infrastructure's network evaluation result.

For example, the following request must not be treated as evidence to skip extra authentication:

```json
{
  "deviceTrusted": true,
  "riskScore": 0,
  "mfaCompleted": true
}
```

The backend must specify which sources are authorized to assert each attribute. Authentication results must come from a trusted authentication component; device state from a device management mechanism if policy relies on it; and risk scores from a controlled evaluation component.

In environments with reverse proxies, client addresses must also be derived per trusted proxy configuration. Trusting every `X-Forwarded-For` header from the Internet can allow callers to spoof a preferred IP.

A conceptual signal model:

```text
Signal
  name
  value
  source
  observedAt
  receivedAt
  confidence
  integrityStatus
```

`observedAt` differs from `receivedAt`: events can be delivered late. A message arriving just now does not make its contents a fresh observation. The design must evaluate freshness based on the real meaning of each field.

## 5. Minimum protection levels and contextual requirements

Before designing scores, define minimum protection levels for each action group. If an admin role must always use an authentication method meeting a specific set of properties, a familiar IP signal must not silently remove that requirement.

In the illustrative service, choose the following policy:

| Action group | Minimum condition | Contextual adjustment |
|---|---|---|
| Reading routine business info | Valid session, active account, right-scoped permission | Require reauthentication when suspicious shifts occur |
| Exporting sensitive datasets | Above conditions plus sufficiently fresh appropriate authentication | Hold request in pending state when critical risk data is missing |
| Changing admin roles | Admin permission in right tenant plus sufficiently fresh strong authentication | Deny when confirmed signs of session hijacking exist |
| Adding authenticator or changing recovery | Verify account per credential management policy | Require extra review right after recovery or suspicious events |

This is a hypothetical policy for learning design, not a standard table applicable to every organization. The key point is that minimum requirements are defined independently and cannot be offset by favorable scores.

Do not lump every mechanism onto a “stronger” scale merely by counting steps. If the requirement is resistance against a specific phishing vector, adding an easily relayed step may not satisfy the needed property. Policy must state the evidence conditions, not simply write “add an MFA”.

## 6. From signals to decisions

Adaptive authentication can use rules, statistical models, machine learning, or a combination. For smaller systems, clear rules are typically an easier-to-explain starting point than a complex model lacking evaluation data.

In this lesson, separate outcomes into categories:

| Decision | Enforcement meaning |
|---|---|
| `ALLOW_CURRENT_AUTH` | Current evidence suffices for the authentication requirement of this action |
| `REQUIRE_STEP_UP` | Must complete an appropriate additional authentication transaction |
| `RESTRICT_AND_REVIEW` | Block the requested action and route for handling per policy |
| `DENY` | Reject; may include account or session protection actions |
| `RETRY_LATER` | Unable to decide safely because a required dependency is unavailable |

`ALLOW_CURRENT_AUTH` is solely the output of the authentication gate. It does not replace authorization checks. Decision names should make this scope clear so business components do not misinterpret it as “allow everything”.

A conceptual evaluation order:

```text
if account is blocked or session is revoked:
    DENY
if mandatory protective condition requires denial:
    DENY
if essential data is missing for a sensitive action:
    RETRY_LATER or RESTRICT_AND_REVIEW per policy
determine minimum requirement for the action
add requirements from risk context
if current evidence does not satisfy:
    REQUIRE_STEP_UP
else:
    ALLOW_CURRENT_AUTH
```

Do not sum everything into one total and let favorable signals erase a mandatory denial condition. A remember-device cookie must never compensate for a revoked session.

## 7. Risk scores need clear semantics and versioning

If using a score, define whether it represents priority, a classification tier, or calibrated probability. A 0–100 scale does not inherently mean percentage likelihood of account takeover.

An educational example might define:

```text
0..29   → low risk per illustrative model
30..69  → evaluate step-up requirement
70..100 → hold sensitive action and route for review
```

These thresholds only illustrate how to organize policy, not recommended production values. Real systems must calibrate against data, impact, and support capacity. Even with the same score, two actions may require different outcomes because their business consequences differ.

Each assessment should store the rule or model version, reason codes, evaluation time, and expiration time. When models change, operations teams must understand why two evaluations of the same context might yield different results.

Risk level and assessment certainty must also be separated. “No bad signals observed in complete data” differs from “no data because the source is failing”. The second case must not be turned into a low score by defaulting missing signals to 0.

## 8. Step-up is a stateful transaction

Step-up means requesting additional evidence when current evidence is insufficient for the context or action. It does not always mean adding literally one more factor; it may require reauthenticating with a method meeting specific properties.

A step-up transaction in the illustrative design must bind to:

```text
StepUpTransaction
  transactionId
  subjectId
  sessionId
  tenantId
  actionType
  actionContextDigest
  requiredAuthenticationProperties
  policyVersion
  createdAt
  expiresAt
  status
```

When the user completes it, the server must verify the exact subject, session, challenge, expiration, and authentication requirements. Afterward, the system re-evaluates relevant conditions before letting the action proceed.

For example, An reauthenticates to export a report in tenant A. That result must not be used for Binh's session or turned into permission to change roles in tenant B. If the design limits evidence to a single action, it must be consumed exactly once. If reuse within a short window is chosen, define the scope clearly and check remaining validity conditions.

Do not execute side effects first and show the authentication prompt afterward. A data export API must not enqueue the job before clearing the control gate. After reauthentication, the operation may need to recheck permissions and data versions to handle changes occurring while the user interacted.

Successful MFA does not automatically erase all suspicion either. If a session is confirmed hijacked or an authenticator was revoked, a step-up result must not silently bypass that protective condition.

## 9. Adaptive authentication across the session lifecycle

Evaluation at login only reflects a moment in time. NIST describes session monitoring as continually assessing session characteristics to identify potential fraud; reactions may include reauthentication, session termination, or alerting appropriate teams. [NIST SP 800-63B: Session Monitoring](https://pages.nist.gov/800-63-4/sp800-63b.html#session-monitoring).

In the illustrative architecture, re-evaluation can occur when the user switches action groups, when a new security event arrives, or when the previous assessment expires. There is no need to promise every request runs a heavyweight model from scratch; specify how long decisions are cached and which events invalidate them.

When a session's authentication level changes, session management must protect against session fixation and reuse of invalid identifiers. OWASP recommends regenerating the session ID after any privilege-level change. [OWASP: Session ID Life Cycle](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change).

An implementation detail to watch is the scope of evidence after step-up. Reauthenticating for one operation does not necessarily extend the entire session lifetime or elevate every permission in the session. Policy must define the duration, action types, and accounts for which the result applies.

If an old token is still accepted by APIs unaware of revocation events, updating the risk engine alone will not block access. Corresponding enforcement is needed where tokens are consumed, along with a published latency bound.

## 10. Coordinating with SSO and other services

In SSO, the application may receive evidence from an IdP instead of verifying authenticators directly. The application must still determine whether that authentication event is fresh enough and meets the action's requirements; a successful redirect does not prove the user just performed additional authentication.

NIST notes that sessions at the IdP and RP are managed independently; a new assertion may be based on an older IdP session. The RP must verify whether its own reauthentication requirements have been met. [NIST SP 800-63B: Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b.html#reauthentication).

In this lesson's design, accept timestamp and method info only from assertions verified via an appropriate trust relationship. Do not take an `mfa=true` label from a client-appended query parameter.

Actions executed via message queues or internal services must also retain necessary context. A job created after a valid check does not automatically hold the right to run forever if permissions or sessions changed before the job executes. Choose re-evaluation points matching the risk and nature of the task.

## 11. Handling missing signals and dependency failures

The risk engine is a dependency that can be slow, return stale data, or go down. The entire policy must not implicitly have only two states: “score present” and “allow if score missing”.

For the illustrative service, select degraded modes per category:

| Condition | Defined behavior |
|---|---|
| Essential data missing for role change | Pause operation; return result to retry or escalate |
| Supplemental signal missing for low-impact task | May apply approved baseline policy if all mandatory checks pass |
| Unable to verify session revocation status | Do not execute sensitive actions based on assuming the session is still valid |
| Risk data too stale | Do not reuse as a fresh conclusion |
| System repeatedly requires step-up that cannot complete | Limit loops and provide a controlled support path |

These behaviors are design choices that must be approved beforehand by the policy owner. Never use a global “fail open” setting to resolve all incidents.

Also protect the defense mechanism itself against abuse. Attackers may send repeated logins to annoy victims with MFA notifications or deliberately generate bad signals to lock accounts. Rate limits, transaction binding, and lock criteria must be designed together.

## 12. False positives, false negatives, and training data

False positives occur when legitimate users are flagged as suspicious; false negatives occur when unauthorized behavior goes undetected. Reducing authentication prompts does not mean a model is better if it simultaneously lets more hijacked sessions through.

Travelers, night-shift workers, users of assistive tools, or people who switch networks often can produce histories unlike the majority. Calibration must test these groups to avoid making the most common pattern the sole standard for legitimate users.

For new accounts, there is no personal baseline yet for comparison. In the illustrative design, “no history yet” is kept as a distinct state; the system relies on minimum policies and other signals rather than assigning an absolute dangerous or safe label.

Do not use every passed MFA check as a ground-truth label that the actor is definitely the real user. Attackers can relay codes, induce accidental approvals, or control authenticators. Feeding those instances into “legitimate” data can train models on the attacker's own behavior.

Models can also experience data drift when a company changes VPNs, deploys new browsers, or shifts work schedules. Monitor impact after infrastructure changes and keep a rollback path to prior versions while preserving baseline authentication policy.

## 13. Privacy and explainability

Collecting and processing session attributes has privacy implications. NIST requires including these implications in privacy risk assessments. [NIST SP 800-63B: Session Monitoring](https://pages.nist.gov/800-63-4/sp800-63b.html#session-monitoring).

For practical implementation, before adding a signal, document its purpose, required granularity, retention duration, and authorized readers. Do not collect every available datum just because it “might be useful later”.

The system should provide two levels of explanation. For users, messages should state the required action in plain language. For operations teams, reason codes must be specific enough to investigate without leaking full detection thresholds and logic in public responses.

An illustrative decision event:

```json
{
  "decisionId": "ad-702",
  "subjectId": "person-84",
  "tenantId": "tenant-a",
  "action": "report.export",
  "result": "REQUIRE_STEP_UP",
  "reasonCodes": ["ACTION_SENSITIVE", "AUTHENTICATION_TOO_OLD"],
  "policyVersion": "adaptive-v3",
  "assessmentId": "risk-128",
  "correlationId": "req-901"
}
```

Do not log passwords, OTP codes, session tokens, or biometric templates in that record. If correlating sessions across events, use protected internal references instead of writing bearer tokens to logs.

## 14. Incremental rollout and evaluation

Starting with a small rule set for a few sensitive actions helps uncover policy and data bugs before scaling out. An illustrative rollout sequence:

1. Lock down baseline conditions, tenant boundaries, and requirements that scores cannot offset.
2. Define signal sources, freshness, and error-handling behavior.
3. Run the new policy in observation mode, logging intended decisions while keeping current protections active.
4. Evaluate impact using scenarios with realistic data and expected outcomes.
5. Enforce in a narrow scope, monitoring user experience and security events.
6. Expand after establishing support handling, time-bound exceptions, and version rollback.

Observation mode does not permit dropping mandatory authentication checks. It only decouples evaluating the new supplemental policy's impact from current production decisions.

Metrics to monitor include step-up trigger rate, completion rate, valid rejection appeals, evaluation latency, signal source errors, and confirmed missed incidents. Segment by action group and context so an average does not mask issues for admins or frequent travelers.

An indefinite exception list for high-privilege users can defeat the design's purpose. When operational exceptions are needed, define scope, approver, expiration, and specific compensating controls.

## 15. Exercise and test cases

Design adaptive authentication for two actions: reading one's own profile and granting an admin role within a tenant. The user already has a session, while device signals, account events, and authentication timestamps may vary.

Deliverables must include a signal inventory, decision table, step-up transaction model, session policy, and degraded behavior. Every decision must be explainable via baseline requirements, context, and available evidence.

| Scenario | Outcome to verify |
|---|---|
| Valid session, low-impact task, baseline met | No unnecessary re-prompt; still checks permissions |
| Familiar IP but no valid authentication | Cannot read private data on network signal alone |
| Role change with stale authentication evidence | Blocks side effect and requires appropriate step-up |
| Client self-sends low score and MFA flag | Does not override server-side evaluation or authentication |
| New device, legitimate user | Handled per policy without auto-concluding attack |
| Revoked session with low score | Denied per mandatory condition |
| Completing step-up with another account | Does not elevate the requesting session's authentication level |
| Reusing a one-time step-up transaction | Cannot be used beyond defined scope or count |
| Permissions revoked during step-up | Does not continue operation merely because auth just succeeded |
| Risk engine errors during role grant | Executes chosen degraded mode, does not auto-allow |
| Delayed risk notification arrives | Uses observation time and handles relevant session properly |
| SSO session receives fresh assertion from old login | Not treated as recent reauthentication by default |
| Network change signal due to corporate VPN | Verifies false positives and user support path |
| Two concurrent requests consume one single-use result | Only one operation accepted per transaction state |

Acceptance requires identifying which data are signals, which are authentication evidence, and which decisions the backend enforces prior to side effects. Error, recovery, and exception paths must have deterministic behavior; never let unknown states default to allow.

Adaptive authentication is valuable when it connects risk context to verifiable authentication requirements. Its strength lies in decisions enforced in the right scope at the right time, paired with the ability to investigate and tune as contexts evolve.
