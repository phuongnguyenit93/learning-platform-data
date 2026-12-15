# Risk-based authentication — Risk-Based Authentication

A user opens an application from a familiar device to view daily reports. A few minutes later, the same account requests to change an authentication factor from a new device while the system is observing multiple anomalous login attempts. If both requests are handled identically just because the password or cookie is still valid, the application ignores critical contextual differences.

Risk-based authentication, abbreviated RBA, uses information about the session, device, behavior, and context to adjust authentication requirements or access handling. The goal is to add verification where risk is high while reducing unnecessary reauthentication. RBA must operate on top of clear authentication and authorization policies, not replace them with a single score.

## 1. What does RBA decide?

An RBA mechanism may issue outcomes such as proceeding under existing policy, requiring reauthentication, adding a stronger method, holding a transaction for review, or blocking a session showing signs of takeover. OWASP describes adaptive authentication based on environmental and contextual attributes, noting that IP, device fingerprint, and remember-device cookies are risk signals, not replacements for authentication. See [OWASP Authentication Cheat Sheet — Adaptive or Risk Based Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#adaptive-or-risk-based-authentication).

Three questions must be kept separate:

| Question | Primary mechanism | Example |
| --- | --- | --- |
| Does the subject control the account's authenticator? | Authentication | Verifying evidence from a registered method |
| Does the current context require additional evidence or a different reaction? | Risk assessment and adaptive policy | Requiring fresh authentication upon device switch and factor change |
| What may the principal do on which resources? | Authorization | A viewer cannot delete invoices |

A low risk score does not authenticate a user who lacks valid evidence. Nor does a low risk score grant extra roles, tenants, or admin privileges. Likewise, passing an MFA check does not validate an unauthorized transaction or a revoked session.

In some products, “adaptive authentication” covers a wide range of context-based adjustments, whereas “risk-based authentication” emphasizes risk evaluation. When implementing, read the policy semantics and actual actions rather than relying purely on feature names.

## 2. Establish baseline policy before scoring risk

Baseline policy defines conditions that cannot be lowered by scoring outcomes. In this article's scenario:

- Disabled accounts must not create new sessions.
- Credentials known to be revoked must not continue to be used.
- Administrators must satisfy approved MFA requirements.
- Changing an authenticator requires fresh verification via an accepted method.
- All business operations must still be authorized on the server side.

These conditions are design choices for the example, not a mandatory threshold set for every system. The key point is defining what is mandatory upfront, then letting RBA add requirements on top of that baseline.

The relationship can be expressed as a set of requirements:

```text
Final requirement =
    baseline authentication requirement
    combined with operation-type requirement
    combined with additional requirement from risk assessment
```

“Combined” here means satisfying all necessary conditions, not necessarily adding scores or picking the maximum of an integer. Two methods may differ in phishing resistance, freshness, and device binding; do not map them blindly onto a point scale and treat all combinations as equivalent.

A remember-device cookie must not downgrade policy from “admin needs MFA” to “admin only needs username”. If a mechanism allows reusing valid MFA results, its scope and duration must be defined by policy.

## 3. Usable signals and their limitations

### 3.1. Signal categories

| Category | Examples | Questions to ask |
| --- | --- | --- |
| Network | IP, ISP traits, sources with past abuse | Was the IP obtained from a trusted network point? Do VPN, proxy, or NAT distort interpretation? |
| Device | New device, management state, device-bound credential | Are attributes verified or merely self-reported by the browser? |
| Session | Session age, latest authentication time, changes in session traits | Is the data still fresh and bound to the right session? |
| Behavior | Access frequency, multiple failures, usage pattern shift | Is there enough history, and can it distinguish rare legitimate behavior? |
| Account | Recent recovery, factor change, takeover alert | Which source emitted the event and how trustworthy is it? |
| Operation | Viewing info, downloading sensitive data, changing factors, elevating privileges | Is sensitivity determined by the server or claimed by the client? |

You do not need to collect every signal type for a useful design. Pick data with a clear purpose, sufficient quality, and defined handling when unavailable.

### 3.2. A signal is not a conclusion

A new device could simply be a newly replaced phone. A different network address could be mobile data or a corporate VPN. Geolocation inferred from IP is not the user's proven physical location.

“Impossible travel” describes two activity events in inferred locations incompatible with realistic physical travel within that interval. It is an indicator to check, not conclusive proof of account compromise. Proxies, faulty geolocation data, or routing systems can produce similar signals.

Conversely, an attacker might use a compromised device, a familiar network path, or a stolen cookie. Seeing no anomaly does not prove the legitimate user is present.

### 3.3. Provenance and freshness matter more than volume

If the system sits behind a proxy, trust client IP info only when forwarded through a configured trusted proxy chain. A header set arbitrarily by an Internet caller does not automatically become an authoritative source address.

For device state, distinguish info attested by an agent or device management platform from a `User-Agent` string. Device names and browser fingerprints are easier to change or spoof than properly verified cryptographic proof.

Each signal should carry provenance, observation timestamp, confidence level, and availability status. Expired data, unknown provenance, or misbound subject info must not be silently interpreted as “no risk”.

## 4. RBA processing architecture

```mermaid
flowchart TD
    A[Login or sensitive operation request] --> B[Verify request, account, and authoritative context]
    B --> C{Any prohibition conditions?}
    C -- Yes --> D[Deny or isolate per runbook]
    C -- No --> E[Determine baseline and operation requirements]
    E --> F[Collect signals and assess quality]
    F --> G{Sufficient data per policy?}
    G -- No --> H[Apply policy for missing data or dependency errors]
    G -- Yes --> I[Evaluate risk under policy version]
    I --> J[Choose continue, step-up, hold, or block]
    H --> J
    J --> K[Enforce decision on the server]
    K --> L[Check resource authorization and log audit]
```

The risk engine can be a centralized service, an IdP component, or logic inside the application platform. Regardless of placement, separate where decisions are made from where they are enforced. A `STEP_UP` decision has no effect if the business endpoint still executes the operation before the user completes the evidence.

If the client receives a step-up prompt, that is only part of the UX. The server must hold transaction state or an equivalent protected mechanism, binding it to the principal, session, and pending request.

## 5. Illustrative scoring model

### 5.1. Use scores to explain policy, not masquerade as probability

Suppose the system uses the following weights in a pilot model:

| Qualified signal | Assumed score contribution |
| --- | ---: |
| Device not recognized in relevant history | 20 |
| Network outside usual pattern, no clear abuse indicator | 10 |
| Network source with credible abuse signal | 30 |
| Two events forming an impossible-travel suspicion after noise filtering | 25 |
| Recent failure pattern matching attack signs | 20 |

In the example, the two network signals are mutually exclusive branches for evaluating the network source, not stacked mechanically. Check correlations among other signals to avoid double-counting the same phenomenon.

```text
score = min(100, sum of accepted signal scores)
```

A value of 60 does not mean “60% probability of account takeover”. It is solely a decision convention in the example. Weights and thresholds must be validated against real data, risk, and user experience prior to rollout.

### 5.2. Mapping scores to actions

| Illustrative tier | Score range | Intended action |
| --- | ---: | --- |
| Low | 0–24 | Proceed if baseline and operation requirements are already satisfied |
| Elevated | 25–59 | Require fresher or stronger evidence per policy |
| High | 60–100 | Hold or block sensitive operation and route to appropriate verification/handling flow |
| Unknown | Insufficient data | Apply dedicated policy; do not assign score 0 |

High tier here does not default to permanent account lockout. Actions can differ between viewing a report and changing an authenticator. Nor does an account known to be revoked wait for score 60 to be denied: that is an independent baseline condition.

### 5.3. Calculation and interpretation example

Lan has a valid session, using a new device and an unusual network pattern. Both signals have sufficient quality for evaluation, with no network abuse alert:

```text
score = 20 + 10 = 30
tier = elevated
```

The outcome can trigger fresh authentication via an accepted method. If Lan performs an operation that already mandates fresh authentication, that requirement remains even if the score is 0.

In another case, a new device plus an abusive network source plus a failure pattern yields `20 + 30 + 20 = 70`. The application may hold the authenticator replacement request and guide safe verification. Do not automatically permit adding a new factor merely because the caller answered an easily guessed question or received a code via the very channel suspected of compromise.

## 6. Designing step-up so decisions are enforced

### 6.1. Additional requirements must bind to the exact context

A step-up transaction must bind to the principal and active session. For sensitive operations, include purpose or relevant transaction content so evidence for one action cannot be used for another.

Illustrative simulated internal data:

```json
{
  "transactionRef": "stepup-example-92",
  "subject": "user-example-427",
  "sessionRef": "session-reference-only",
  "purpose": "authenticator.replace",
  "targetRef": "pending-change-example-81",
  "requiredMethodPolicy": "approved-strong-method",
  "policyVersion": "rba-policy-example-4",
  "expiresAfterSeconds": 120,
  "state": "PENDING"
}
```

120 seconds is a hypothetical illustrative value, not a universal lifetime for step-up. These references are not real session cookies or credentials. Authoritative values are kept server-side or protected by design; never accept client-modified JSON back as proof of completion.

The server checks the evidence, expiration conditions, and transaction state. The transaction must be consumed in a way that prevents reuse, even under two concurrent requests. The pending operation must only execute after all necessary conditions pass.

If operation details change after step-up—such as switching from replacing one factor to adding a different factor—do not implicitly reuse the prior result outside its bound scope. Also recheck permissions and account state at the proper execution point to avoid acting on stale decisions.

### 6.2. Selecting methods that satisfy exact requirements

Step-up is not just “send another code”. Determine whether you need fresher evidence, an independent factor, or a method with stronger properties. Fallback methods must be evaluated under the same policy, because a weak fallback can undermine the primary method.

If phishing resistance is required, do not assume every form of OTP qualifies. Method selection must rest on protocol characteristics, authenticators, and actual configuration. Guidance on factor lifecycles, replacement, and per-method risks is available at [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

Fresh authentication at an IdP must also be interpreted accurately by the application. Redirecting through SSO and getting back a result from an old IdP session does not prove the user just actively authenticated. Check timestamps and evidence levels per supported federation contract.

### 6.3. Attempt limits and anti-MFA-fatigue controls

An attacker might deliberately trigger risk signals so the system sends repeated confirmation prompts to the user. Therefore, limiting challenge creation, notifications, and evidence attempts is part of the RBA flow.

Do not treat a user accidentally approving a prompt after repeated harassment as sufficient reason to lower risk across all activities. Provide clear context, a “this wasn't me” reporting channel, and a response plan when the user denies a request.

## 7. Server-side processing flow example

The following pseudocode describes an operation requiring the user to already have a valid session. New login endpoints must still authenticate under baseline policy; never use this pseudocode to let an unauthenticated principal access private data.

```text
handleProtectedAction(request):
    session = verifyAuthenticatedSession(request)
    account = loadAuthoritativeAccount(session.subject)
    action = classifyActionAtServer(request)

    if account is disabled or session is revoked:
        return denyAndRecord("IDENTITY_NOT_ELIGIBLE")

    baseline = loadMandatoryAuthenticationRequirements(account, action)
    signals = collectSignalsFromApprovedSources(session, request, action)

    if signals are insufficient or riskEngine is unavailable:
        decision = applyApprovedDegradedPolicy(baseline, action)
    else:
        risk = evaluateWithVersionedPolicy(signals)
        decision = combineBaselineActionAndRisk(baseline, action, risk)

    recordDecisionWithoutSecrets(decision)

    if decision requires hold or deny:
        return holdOrDenyWithoutExecutingAction()

    if verifiedAuthenticationContext does not satisfy decision:
        return createBoundStepUpTransaction(session, action, decision)

    recheckCurrentEligibilityAndRelevantPolicy(session, action)
    authorizeCurrentPrincipalForResource(session.subject, action)
    return executeWithRequiredTransactionControls(action)
```

Validation steps must halt processing on failure. `recordDecisionWithoutSecrets` does not make an unenforced decision safe; the key remains never reaching the business action when additional requirements are unsatisfied.

The application must not read `riskScore=0`, `mfaCompleted=true`, or `deviceTrusted=true` from client parameters and use them directly. If an evaluation comes from another service, authenticate the sender, check integrity, and bind the outcome to the exact transaction, subject, and expiration.

## 8. Risk can change during a session

RBA does not only run at the login screen. A session can develop new indicators: access patterns shift, sensitive resource downloads spike, an authenticator was just changed, or the network source enters an alert state.

NIST describes session monitoring as continually evaluating session properties to detect potential fraud, mentioning responses such as reauthentication or session termination alongside privacy implications. See [NIST SP 800-63B — Session Monitoring](https://pages.nist.gov/800-63-4/sp800-63b.html#session-monitoring).

In application design, define meaningful evaluation points:

- Upon new login or session refresh per policy.
- Before sensitive operations like changing factors or granting special privileges.
- Upon receiving signals of account or credential compromise.
- When session traits shift significantly enough under the approved model.

You do not need to force MFA on every request to call it “continuous”. Signal polling frequency and response latency must match risk, system load, and disruption tolerance.

If session hijacking risk is detected, merely requiring the user to log in next time is insufficient for the active session. Decide whether to block, terminate, or restrict the active session and related tokens. Blocking new token issuance does not automatically revoke access tokens validated locally by APIs.

## 9. Missing signals, dependency errors, and stale decisions

### 9.1. Do not collapse UNKNOWN into LOW

Risk engine timeouts, missing device data, or unreachable history can leave assessments without sufficient basis. That outcome differs from completing a full check and observing no anomalies.

Degraded policy must specify how each operation type is handled. Hypothetical examples:

| Situation | Behavior considered in design |
| --- | --- |
| Routine data viewing with valid session, no known revocation | May continue within a limited window per approved policy |
| Changing authenticator when risk cannot be evaluated | Hold operation or require predefined verification workflow |
| Account locked per authoritative source | Deny; never use a risk engine error to bypass |
| Unable to verify session or mandatory evidence | Do not treat request as authenticated |

No single fail-open or fail-closed choice fits every dependency and every action. However, degraded mode must never silently skip credential verification or lower mandatory authentication requirements.

### 9.2. Decisions also expire

A risk assessment ties to context at a specific point in time. If caching results, cache keys and TTLs must reflect the principal, session, operation type, and relevant bindings. Do not apply a “low” decision from session A to session B or to every action of the same account.

Invalidate or re-evaluate when significant events occur, such as session revocation, authenticator replacement, or mandatory policy updates. Cache TTL and signal propagation delay form part of real response latency, not merely a performance detail.

## 10. Error rates, adversarial behavior, and user experience

### 10.1. False positives and false negatives

A false positive flags legitimate activity as suspicious, causing unnecessary step-up, holds, or denials. A false negative misses attack activity, allowing the system to proceed with insufficient requirements.

Examples:

| Observation | Legitimate possibility | Attack possibility |
| --- | --- | --- |
| New device | User replaced device | Credentials used on attacker's machine |
| Familiar network | User working normally | Internal device compromised |
| Access outside history | User traveling or changed shifts | Account used without authorization |
| “Remembered” device | User kept old session | Browser cookie or profile copied |

Do not optimize solely for login success rate, since letting every request through achieves a great rate. Do not optimize solely for block counts, since blocking waves of legitimate users makes the service unusable and creates pressure for exceptions.

### 10.2. Evaluating data and models

A rule-based model makes initial actions explainable but may oversimplify. Machine learning models can capture richer patterns yet still require data quality, error evaluation, versioning, and fallback operations when unavailable.

An MFA result is not an absolute label that the preceding transaction was legitimate: users can be phished, coerced into approving, or use compromised devices. Similarly, abandoning a challenge does not by itself prove an attack. Incorporate investigation outcomes and feedback rather than training models on overly simplistic assumptions.

History can also be poisoned. If every newly observed activity becomes the “new normal”, an attacker can gradually shift the baseline. Control how history is built, trust weights, and ensure events cannot bootstrap trust for themselves.

### 10.3. Supporting users who are misclassified

Users need clear enough messages to complete next steps or request help, without receiving internal weights and rules. A message can explain that the operation needs extra verification because the access context changed, alongside an authenticated support path.

Support staff should not be allowed to disable all controls based solely on a phone call claiming account ownership. Support workflows need authorization, proof, exception expiration, and proper auditing.

## 11. Data protection and decision observability

RBA may collect device, network, behavioral, or inferred location history. Minimize data to specific purposes, restrict access, enforce retention limits, and assess privacy impact. Do not collect every browser attribute merely because it is technically possible.

Decision logs should aid explainability without storing secrets:

```json
{
  "event": "risk.decision",
  "subjectRef": "user-example-427",
  "sessionRef": "internal-session-reference",
  "action": "authenticator.replace",
  "riskTier": "ELEVATED",
  "signalQuality": "SUFFICIENT",
  "reasonCodes": ["NEW_DEVICE", "NETWORK_CHANGE"],
  "decision": "STEP_UP",
  "policyVersion": "rba-policy-example-4",
  "correlationId": "request-example-18"
}
```

Do not log bearer tokens, session cookies, passwords, or verification codes. Reason codes and references also require access control because they can reveal security logic or user behavior.

Track challenge rates across relevant user groups, completion rates, held transactions, risk engine latency, and degraded-mode triggers. Combine these with confirmed takeover incidents and support feedback. Know which policy version drove a decision so you can analyze changes and roll back when needed.

## 12. Scoped rollout and testing

### 12.1. Introducing policy incrementally

First, identify flows to protect, baseline authentication requirements, and target risks. Pick signals with clear provenance and define actions for valid, missing, and error data.

You may start in observation mode: log simulated decisions to compare impact before enforcement. This mode does not mean RBA is protecting you yet; existing mandatory controls must stay active. When enabling enforcement, use controlled rollout scopes with owners, monitoring, and a rollback plan to the prior policy without disabling baseline requirements.

### 12.2. Required test cases

| Test case | Outcome to verify |
| --- | --- |
| Low score without valid session or credential | Denied access to private data |
| Low score on disabled account | Denied per baseline condition |
| New device and network change trigger elevated tier | Actually blocks action until step-up completes |
| Client sends `riskScore=0` or `mfaCompleted=true` | Does not alter authoritative outcome |
| Using step-up result from another principal or session | Rejected |
| Reusing completed or expired transaction | Rejected per anti-reuse mechanism |
| Two concurrent requests complete the same one-time transaction | Does not execute beyond designed semantics |
| Risk engine timeout or missing signals | Applies degraded policy; never defaults to score 0 |
| Authenticator changed after prior decision cached | Re-evaluates or invalidates decision per policy |
| Spoofed IP header or device string | Cannot bypass trusted signal-source boundary |
| Legitimate user over VPN or new device | Has appropriate verification and support path |
| Step-up completed but missing resource permission | Authorization still denies |

This is a test design list, not results run on a real system. When executing, record the policy version, simulated signal data, expected action, and actual server-enforced action.

## 13. Limits to keep clear

RBA does not guarantee catching every account takeover. It depends on signal quality, freshness, enforcement, and response capability. An attacker mimicking normal behavior can still pass evaluation; a legitimate user may still face extra prompts.

Nor does RBA replace authorization, identity lifecycle management, session protection, or recovery design. In IAM, its role is to adapt requirements and responses to context while preserving mandatory constraints.

A sound design explains where signals originate, what remains unknown, which request a decision binds to, and where the server enforces it. When those answers are clear, risk-based authentication becomes a verifiable control layer rather than an opaque score governing every access.
