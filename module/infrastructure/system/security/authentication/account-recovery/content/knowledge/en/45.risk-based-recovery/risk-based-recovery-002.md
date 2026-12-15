# Risk signal weighting

## 1. Why assign weights to risk signals?

In account recovery, the same request can contain conflicting signs: a user opens the page from a familiar browser but just changed their phone number; their IP address changed because they are traveling; a valid recovery code is submitted from a never-before-seen device. **Risk signal weighting** is the method for determining how much each signal should influence a request's risk assessment, within the specific recovery context.

The goal is to choose an appropriate level of verification and restriction when a user loses a password, MFA, passkey, or authentication device. A low risk score does not by itself prove the requester is the account owner. A high score also does not by itself prove they are an attacker.

OWASP describes adaptive authentication based on contextual attributes such as location, IP address, and device traits. Applying those attributes to recovery requires also considering the history of recovery channel changes and the privileges the flow is about to re-grant. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#adaptive-or-risk-based-authentication)

This lesson builds an illustrative design model for weighting. **All coefficients, scores, time windows, and thresholds below are examples to explain the approach; they are not standard values or ready-to-use production configurations.**

## 2. Separate three questions before scoring

A recovery decision needs to answer three separate questions:

| Question | Quantity to examine | Example |
| --- | --- | --- |
| To what extent does the request show signs of abuse? | Request risk | A wave of recovery attempts across multiple accounts |
| What has the requester proven? | Evidence and assurance level | Verified a previously issued recovery code |
| What is the damage if access is re-granted mistakenly? | Account and operation sensitivity | Removing an administrator's MFA differs from resetting a regular account's password |

Do not force all three answers into a single addition. For instance, an administrator account does not mean the request is definitely fraudulent; it means the policy must be more cautious about the consequences of mistakenly granting access.

A decision can be expressed as:

```text
decision = policy(
    request_risk,
    verified_evidence,
    operation_type,
    sensitivity_level,
    data_completeness,
    mandatory_conditions
)
```

Mandatory conditions may include that the token is valid, unused, bound to the right account, and bound to the right purpose. Do not allow favorable points from an IP or browser to compensate for an expired token.

NIST SP 800-63B-4 specifies recovery methods and requirements based on an account's assurance level. Therefore, if a system applies this standard, the scoring engine only helps select a handling branch among permitted methods; it does not replace the corresponding recovery requirements. [NIST SP 800-63B-4, Section 4.2](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

## 3. A signal needs content and provenance

A value like `deviceKnown=true` is not enough to assess reliability. It is necessary to know whether the device was recognized by a cookie, a mutable fingerprint, or by proving control over a pre-bound key.

A signal structure can include:

```text
Signal {
    name
    observedValue
    source
    observedAt
    collectedAt
    accountBinding
    integrityStatus
    confidence
    missingReason
    dependencyGroup
}
```

Where:

- `source` indicates whether the data was recorded by the server, sent by a provider, or self-reported by the client.
- `observedAt` is when the event actually occurred; `collectedAt` is when the system received it.
- `accountBinding` determines whether the signal is definitively tied to the exact account or merely shares an IP.
- `integrityStatus` reflects the result of integrity or source authentication checks.
- `confidence` reflects the measurement's reliability level, not implicitly the probability of a legitimate user.
- `dependencyGroup` helps avoid treating multiple manifestations of the same phenomenon as multiple independent pieces of evidence.

Do not take an IP sent by the client in an arbitrary header as a trusted source IP. For systems with proxies, define the trusted proxy chain and how the source address is extracted at the system boundary.

## 4. Choose weights by security meaning

A signal deserves a higher weight when it clearly relates to an account takeover path, comes from a trusted source, and is hard for the requester to fabricate.

| Signal group | Example | Interpretation when setting weights |
| --- | --- | --- |
| Device and environment | New browser, missing familiar cookie | Indicates an environment change; common for real users who just lost a device |
| Network and location | New IP, data center network, country change | Useful for context; must consider VPNs, mobile networks, and geolocation inaccuracies |
| Request behavior | Repeated code attempts, switching multiple methods, multiple accounts from same source | May reflect automation or probing behavior |
| Security history | Recently changed recovery email, recently removed an authentication method | Directly tied to takeover chains if reliably recorded |
| Channel status | Reliable information about an incident affecting the channel in use | May render that channel ineligible for the operation |
| Verified evidence | Valid recovery code, still-held authenticator | Fed into the evidence verification step; avoid converting arbitrarily into negative points |

Distinguish between **weak but common signs** and **strong but rare signs**. Missing cookies happen frequently when changing phones. A recovery email change right before an MFA removal request may be closer to an attack path, yet it still requires checking who authenticated that change and what evidence the system holds.

"Hard to spoof" also does not mean "independent". Two pieces of data provided by the same compromised device can be affected together.

## 5. Normalization, quality, and time

Signals have different units: attempt counts, age of a change, geographic distance, or device classification labels. Before combining them, they must be transformed onto a scale with clear meaning.

An illustrative model for a signal's contribution:

```text
c_i = w_i × x_i × q_i × f_i

w_i : base weight of signal i
x_i : normalized anomaly level, from 0 to 1
q_i : measurement quality factor, from 0 to 1
f_i : time-relevance factor, from 0 to 1
```

Example:

```text
A recovery channel change:
w = 30, x = 1, q = 0.9, f = 1
illustrative contribution = 27
```

These coefficients help explain the calculation, but they do not turn the model into a validated probability estimate.

### 5.1. Normalize according to the nature of the data

For failure counts, stepped tiers and a maximum score cap can be used. There is no need to let one million requests make the score grow infinitely.

For the age of a security change, business-meaningful time intervals can be used. For example, "recently changed", "past stabilization period", and "no relevant change" are easier to explain than an arbitrarily applied decay formula.

For location, both accuracy and network context must be accounted for. A city inferred from an IP is not the user's GPS coordinates.

### 5.2. Do not let low quality create false safety

If a data source reports `unknown`, do not force it to `x=0` and treat it as no risk. Similarly, lowering `q` to 0 only drops the arithmetic contribution; the policy still needs to know it is missing an important measurement.

Additional status should be returned:

```text
riskScore = 18
coverage = INCOMPLETE
missingCriticalSignals = [RECOVERY_CHANNEL_HISTORY]
```

Then, the policy can request additional data or switch to another method. Do not automatically permit the operation simply because the score is still low.

### 5.3. Do not use the same decay for every event

A burst of code attempts from several days ago may lose predictive value. An authenticator confirmed to be compromised still needs handling until an explicit remediation event occurs. The passage of a time interval does not automatically restore trust in a compromised key.

## 6. Avoid double-counting correlated signals

Suppose a request arrives from a new IP, a new ASN, and a new country. If all three originate from a single network change, adding all three large weights can amplify the same event.

A simple approach is grouping and capping contributions:

```text
networkRisk = min(networkCap, ipRisk + asnRisk + geoRisk)
deviceRisk  = min(deviceCap, browserRisk + cookieRisk)
historyRisk = min(historyCap, emailChangeRisk + factorChangeRisk)

R = min(100, networkRisk + deviceRisk + historyRisk + abuseRisk)
```

Group caps make the model easier to control, but do not guarantee all correlation is eliminated. Device history and network history can still depend on each other; it is necessary to review how signals are generated.

Interactions can be added for a meaningful sequence:

```text
If recovery channel was recently changed
and immediately followed by a request to remove MFA:
    add the event-sequence contribution
```

Only add an interaction when it provides new information beyond the component signals. If an extra term merely repeats the same conclusion, the model suffers from double-counting under another name.

## 7. Scoring and branch-selection example

Consider a password reset request in the illustrative model. Contributions already normalized for quality and time:

| Signal | Group | Contribution |
| --- | --- | ---: |
| New IP | Network | 10 |
| New ASN | Network | 8 |
| Country differs from history | Network | 12 |
| Familiar browser markers absent | Device | 12 |
| Recovery email recently changed | Security history | 30 |
| Multiple attempts in observation window | Abuse | 15 |

If added directly, the result is 87. Suppose the network group cap is 20:

```text
networkRisk = min(20, 10 + 8 + 12) = 20
deviceRisk  = 12
historyRisk = 30
abuseRisk   = 15

R = 20 + 12 + 30 + 15 = 77
```

An illustrative routing table:

| Score R | Handling when data is complete and no mandatory condition is violated |
| --- | --- |
| 0 to under 25 | Continue baseline recovery method permitted by policy |
| 25 to under 55 | Require appropriate additional evidence or switch to another method |
| 55 to 100 | Hold sensitive operation, review manually, or use a stronger method per policy |

With R = 77, the request does not go straight to the password change step using only the newly added email. However, exact handling still depends on what evidence the user actually holds and the account's requirements.

If the user provides a valid recovery code, do not subtract 50 points to bring the request into the medium band. The system needs to record the code as verified evidence and then evaluate whether the combination of evidence is sufficient for a permitted recovery branch.

OWASP notes that when account compromise is suspected, one should not rely solely on newly added or changed recovery information; previously established evidence should be examined and compromised methods handled. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise)

## 8. Favorable signals are not a pass to skip verification

A familiar device, a commonly used IP address, and a history of few failures can help choose a reasonable verification level. However, these signs have limitations:

- Cookies or browser sessions can be stolen.
- An IP can be shared by many users.
- A familiar computer can be remotely controlled.
- A first-time targeted account may not yet have a history of failures.

If using risk-reducing points for favorable signs, cap the total reduction and specify clearly which signals are allowed to reduce risk. Mandatory conditions must still be checked separately.

An easier-to-understand design uses favorable signs to choose between two branches that share the same minimum evidence requirement. For example, it may affect whether extra review is needed or the processing delay; it does not by itself allow skipping the code verification step.

## 9. Missing data and lost authentication methods are normal situations

Recovery often happens right when the user no longer has their familiar environment. Therefore, "no old device" must not be interpreted the same as "evidence that the new device belongs to an attacker".

At least the following states should be distinguished:

| State | Example | Handling |
| --- | --- | --- |
| Not applicable | Account has not registered a phone number | Do not demand SIM data for that account |
| User no longer has method | Lost phone containing cookies and authenticator | Use the recovery branch designed for lost devices |
| Provider failed to return data | Network signal service errored | Flag degraded observability |
| Late or stale data | Email change event not yet synced | Check authoritative source or switch to a more cautious branch |
| Anomalously missing data | Required request information was stripped | Handle per validity check or tampering indicators |

A good fallback method maintains assurance requirements while still giving the user a way to complete recovery. If the user has lost MFA, the recovery branch cannot simply repeat the prompt "please use the lost MFA".

## 10. Placing scoring in the recovery flow

A design flow can go through the following steps:

```mermaid
flowchart TD
    A[Receive recovery request] --> B[Collect server-side signals]
    B --> C[Check source, freshness, and missing data]
    C --> D[Score by groups and interactions]
    D --> E[Apply evidence policy and mandatory conditions]
    E --> F[Select appropriate recovery method]
    F --> G[Verify evidence]
    G --> H[Re-read critical state and signals]
    H --> I{Does policy allow completion?}
    I -->|Yes| J[Complete change and handle sessions]
    I -->|Not yet| K[Add evidence or review]
```

Evaluating at the start is not enough. While the user is entering a code, the account's email could be changed, a recovery method could be revoked, or a new abuse event could appear.

Before completion, re-check the account state version, evidence validity, and critical events since the previous evaluation. If changes occurred, re-score or halt the transaction to resolve.

Consuming one-time tokens and updating state must be coordinated so that two parallel requests cannot succeed using the same evidence. Risk scores do not solve race condition bugs.

## 11. Pseudocode separating scoring from re-granting access

The snippet below illustrates boundaries of responsibility, not complete implementation code:

```text
function planRecovery(request, account, policy):
    context = collectServerSideSignals(request, account)
    validated = validateSignalSourcesAndFreshness(context)

    if requestIsInvalid(request):
        return genericInvalidRequestResponse()

    score = scoreGroupedSignals(validated, policy.weights)
    evidencePlan = policy.allowedRecoveryMethods(
        account.assuranceRequirements,
        request.operation
    )

    return policy.chooseRecoveryRoute(
        score,
        validated.coverage,
        account.sensitivity,
        evidencePlan,
        validated.mandatoryRestrictions
    )

function completeRecovery(transaction, presentedEvidence):
    verified = verifyEvidenceForTransaction(
        transaction,
        presentedEvidence
    )

    if not verified.valid:
        return genericFailureWithoutAccountDetails()

    latest = loadCurrentAccountAndCriticalSignals(transaction)
    decision = reevaluatePolicy(transaction, verified, latest)

    if not decision.permitsCompletion:
        return decision.safeNextStep

    return commitWithConcurrencyProtection(
        transaction,
        verified,
        expectedAccountVersion = latest.accountVersion
    )
```

`verifyEvidenceForTransaction` must check that the evidence is bound to the exact account, transaction, and purpose. `commitWithConcurrencyProtection` must protect evidence consumption and state updates; do not simply check a `used=false` variable and update in a separate unprotected operation.

Public responses should avoid revealing whether the account exists, which methods are enabled, or why a signal was scored high. Decision details are reserved for internal systems with access control.

## 12. Select and calibrate weights with data

An explainable score can still produce poor decisions if the weights do not fit real users.

A calibration process can include:

1. Describe the takeover paths the model needs to detect.
2. Select relevant signals and document data sources.
3. Initialize conservative weights, keeping mandatory conditions separate.
4. Observe the model's output without automatically altering decisions in the initial phase.
5. Cross-reference with confirmed incidents, review outcomes, and user feedback.
6. Adjust weights, thresholds, and policy based on error costs.
7. Version changes and monitor after each update.

Both sides must be monitored:

- Fraudulent requests that successfully complete recovery.
- Legitimate users who are rejected, delayed excessively, or lack an appropriate method.

Do not assume every completed recovery is legitimate. Takeover incidents may only be discovered later. Also do not assume everyone who drops off is an attacker.

Monitor scenarios such as device changes, travel, VPN usage, or mobile networks separately. The goal is to detect coefficients that overly penalize normal usage circumstances. Collect only necessary data and restrict access permissions and retention duration.

If displaying "score 77", call it a policy score. Only interpret it as "77% fraud probability" when there is a probabilistic model and calibration evidence appropriate for the exact population, time period, and operation type.

## 13. Log reasons without leaking recovery secrets

An internal decision record can include:

```json
{
  "policyVersion": "recovery-risk-example-v1",
  "operation": "RESET_PASSWORD",
  "riskScore": 77,
  "coverage": "COMPLETE",
  "reasonCodes": [
    "NETWORK_CONTEXT_CHANGED",
    "RECOVERY_ADDRESS_RECENTLY_CHANGED",
    "RECOVERY_ATTEMPTS_ELEVATED"
  ],
  "route": "REQUIRE_ADDITIONAL_EVIDENCE",
  "evaluatedAt": "2026-11-23T14:00:00Z"
}
```

The example above is not information returned to the recovery requester. Real logs also need appropriate transaction identifiers for investigation, but must not record raw tokens, recovery codes, passwords, or authenticator secrets.

Store the weight version, policy version, and necessary contributions to explain decisions. Keep logging authority on the server side; do not trust `riskScore` or `reasonCodes` self-reported by the client.

Permission to continue a recovery method is also not permission for all subsequent operations. Removing MFA, changing a recovery address, or issuing a new session must follow the privileges of the current state and be evaluated at the corresponding boundary.

## 14. Design mistakes to recognize

| Mistake | Consequence | Better design approach |
| --- | --- | --- |
| Assigning high weights to every environment change | Users who just lost a device struggle to recover | Consider context and provide a lost-device branch |
| Adding IP, ASN, and country in full | Amplifies the same network change | Group, cap contributions, account for correlation |
| Turning a valid recovery code into a large negative score | Signals can offset non-compensable conditions | Separate evidence verification from risk score |
| Low score automatically removes MFA | Grants privileges beyond what was proven | Check operation-specific requirements |
| Errored data source treated as normal | Loss of observability leads to easier approval | Track coverage and degradation policy |
| Using the same threshold for all operations | Ignores differences in consequences | Separate thresholds and evidence requirements by operation |
| Locking the entire account due to high-score anonymous requests | Outsiders can cause denial of service | Prefer restricting the transaction and abuse source appropriately |
| Evaluating only at the start of the flow | Decisions rely on stale state | Re-evaluate before completion |
| Exposing detailed reasons and weights publicly | Helps attackers tune their requests | Use generic responses and internal reason codes |

## 15. Principles of application

Weighting is useful when each added point has a clear security meaning: where the signal comes from, how reliable it is, whether it remains relevant over time, and whether it duplicates information from another signal.

An explainable recovery design must keep risk scores, verified evidence, operation consequences, and mandatory conditions separate. As a result, the system can adjust verification levels while preserving re-granting boundaries for users who have proven eligibility.
