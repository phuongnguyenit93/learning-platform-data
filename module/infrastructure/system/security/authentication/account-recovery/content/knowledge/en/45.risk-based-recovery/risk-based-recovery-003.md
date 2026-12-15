# Risk threshold policy — Risk Threshold Policy in Account Recovery

## 1. What problem does a threshold policy solve?

In an account recovery flow, the system must decide whether to allow the requester to reset a password, replace MFA, register a new passkey, or regain access. These decisions can hand over control of an account to someone who has not logged in through normal methods.

A risk score only describes an assessment outcome. A **risk threshold policy** is the policy that turns that outcome into permitted actions, along with verification conditions, privilege scopes, and handling when information is insufficient.

For example, two requests with the same risk score of 25 may receive different decisions:

- A user still has a registered passkey and only needs to reset their password.
- A user has lost all authentication methods, requests changing the code-receiving phone number, and deleting MFA.

The second request modifies more control points. A single shared threshold across all operations can turn the recovery flow into a bypass for account takeover.

The goal of this lesson is to design a policy that clearly answers four questions:

1. Which conditions must be true before evaluating the score?
2. Given the current risk level, does the system allow, require additional verification, hold the request, or reject?
3. For which operation and how long is the decision valid?
4. What forces the system to re-evaluate before completion?

## 2. Distinguish score, thresholds, and verification evidence

### 2.1. Risk score

Suppose an evaluation engine returns a score in the range 0–100, where a larger score indicates higher risk. This is an example convention; other systems may use different scales or directions.

Output specifications must state clearly:

| Attribute | Meaning |
| --- | --- |
| Score scale and direction | Which score indicates higher risk? |
| Evaluator version | Which model or rule set generated the score? |
| Evaluation timestamp | Is the result still fresh enough to decide? |
| Missing signals | Which data could not be collected? |
| Evaluation scope | Is it assessing the request, the account, or a specific operation? |

A score of 80 does not automatically mean an 80% attack probability. Only interpret a score as a probability when the output has been designed, calibrated, and evaluated for that purpose. Thresholds from an old version also do not automatically fit a new version.

### 2.2. Risk thresholds

A threshold is a boundary that changes the decision. If a policy uses a threshold of 30, it must specify exactly which branch a score of 30 belongs to.

A non-overlapping convention is:

- `0 ≤ score < 30`.
- `30 ≤ score < 60`.
- `60 ≤ score < 80`.
- `80 ≤ score ≤ 100`.

Beyond arithmetic boundaries, the policy also needs separate branches for invalid, stale, or uncomputable scores. Do not force these cases into a valid score interval.

### 2.3. Verification evidence

Risk signals and verification evidence serve two different roles:

- A familiar IP or commonly used device can reduce suspicion.
- Completing a challenge with a registered method can provide evidence of controlling that method.
- A valid recovery token can prove permission to perform the exact operation for which the token was issued.

**A low score does not replace mandatory evidence.** A requester who has not proven the minimum conditions is still not allowed to reset a password even if the risk score is 0.

Conversely, a valid token does not force the system to accept a request where signs of account takeover have appeared. The token proves one condition in the flow; the final decision still depends on account state, policy, and the requested operation.

## 3. Specify policy via conditions and actions

A decision should be a structured object rather than just `allowed = true`.

Example:

```text
decision: STEP_UP
allowedAction: NONE
requiredEvidence: APPROVED_PREEXISTING_AUTHENTICATOR
reasonCodes:
  - NEW_DEVICE
  - RECENT_RECOVERY_CONTACT_CHANGE
policyVersion: recovery-policy-v7
assessmentId: assessment-123
evaluatedAt: server timestamp
validUntil: decision expiration timestamp
```

This is an example internal representation. Do not return the full score, reason codes, or threshold details to an unverified user's browser.

### 3.1. Handle blocking conditions before applying the threshold table

Certain conditions should not be "compensated" by favorable signals:

- Required evidence or token is missing, incorrect, expired, already used, or mismatched in purpose.
- The request has been canceled or the recovery transaction has ended.
- The account has a recovery hold due to an incident response workflow.
- The requested operation is outside the permitted scope of the transaction.
- Direct evidence exists that invalidates the method currently being used for verification.

For example, a familiar device does not make an already-used token valid again. The policy must verify token validity independently of scoring.

Blocking conditions also need to specify concrete consequences: rejecting the current attempt, holding the transaction for review, or switching to another verification workflow. Do not lock the entire account permanently by default just because of a suspicious request; attackers can exploit that behavior to cause denial of service.

### 3.2. Illustrative decision table

The table below applies to **a specified operation type**, after initial mandatory conditions have passed. The numbers only illustrate how to specify the policy, not recommended configurations for production deployment.

| Condition | Decision | Consequence |
| --- | --- | --- |
| Blocking condition present | `REJECT_ATTEMPT` or `HOLD_FOR_REVIEW` | Do not make credential changes |
| Missing critical signal, stale result, or evaluator unavailable | `UNKNOWN` branch | Use an approved fallback plan; do not assume low risk |
| `0 ≤ score < 30` | `ALLOW_SCOPED_RECOVERY` | Only permit the verified operation within transaction scope |
| `30 ≤ score < 60` | `STEP_UP` | Require appropriate additional evidence before deciding further |
| `60 ≤ score < 80` | `HOLD_FOR_REVIEW` | Do not modify the account yet; require handling via a workflow with clear conditions |
| `80 ≤ score ≤ 100` | `REJECT_ATTEMPT` | Terminate or reject the attempt per anti-abuse policy |

`STEP_UP` is a request for additional verification, not a granted recovery privilege. If the user no longer has an eligible method, the system must switch to a permitted handling branch or reject; do not silently downgrade to a weaker method so that the flow always succeeds.

Similarly, `HOLD_FOR_REVIEW` does not mean "wait long enough and then auto-approve". Waiting time does not by itself generate identity evidence.

## 4. Thresholds must bind to the operation and damage level

### 4.1. Different recovery scopes need different policies

The following operations should not default to using the same threshold:

| Operation | Policy question to answer |
| --- | --- |
| Reset password when a registered strong authentication method remains | Is current evidence sufficient for changing the password? |
| Replace lost MFA | Who is permitted to invalidate the old MFA, and based on what evidence? |
| Register replacement passkey when all devices are lost | How to re-establish control without bypassing verification requirements? |
| Change recovery email address or phone number | Can the new channel be used immediately to verify that very change? |
| Recover an account with administrative privileges or sensitive data | Do the consequences of false acceptance require an additional layer of control? |

The same risk evaluator can be shared while mapping to different decision tables. What matters is that the action scope and mandatory evidence are declared explicitly.

A session granted permission only to reset a password does not automatically gain permission to disable MFA, change email, or create a new passkey. If scope expansion is needed, a separate decision is required for the new operation.

### 4.2. Do not let self-reported requester data decide the threshold

The server must obtain account type, administrative privileges, authentication method history, and sensitivity level from trusted sources. Do not accept `accountType = normal` or `risk = low` directly from the request to select an easier policy.

Exceptions for specific account groups need a business justification, an accountable owner, and explainability. Arbitrary grouping can create a weak recovery path that attackers actively select.

## 5. End-to-end example: recovery when MFA phone is lost

Suppose Lan loses the phone containing her MFA app but still controls her previously registered recovery email. Lan submits a request from a new computer.

### Step 1: Identify the exact purpose

The transaction's purpose is to restore MFA usability, not to delete all authentication methods. The server creates a separate transaction bound to the account, purpose, expiration, and attempt budget.

### Step 2: Verify initial conditions

Lan opens the link sent to the registered email. If the token is valid and usable, the system records evidence of controlling the email channel at that time.

This evidence is not implicitly sufficient to replace MFA. Email may serve as the workflow initiation method while the MFA replacement policy requires an additional registered method or another verification process.

### Step 3: Apply the operation-specific decision table

The evaluator gives a score of 47 on the illustrative scale. Policy selects `STEP_UP`.

If Lan still has a valid recovery code and policy permits using this type of evidence for the requested operation, the system verifies and consumes the code per one-time-use rules. If Lan has no suitable evidence left, the transaction routes to the designed review workflow.

The system does not send multiple additional codes to the same email and treat the count of successful codes as multiple independent factors.

### Step 4: Re-evaluate before replacing MFA

While the transaction is pending, the system detects that the recovery email was just changed from a suspicious session. The new signal may render the verification method ineligible or force the transaction to be held.

The earlier approval decision is not a permanent permit. Before writing the MFA change, the server must re-verify state, evidence validity, and applicable policy.

### Step 5: Complete within the permitted scope

Only after a valid final decision is reached does the system execute the exact approved change, consume the recovery grant, and apply corresponding session rules. Privileges such as changing email or registering additional credentials outside this scope require a separate flow.

## 6. Missing, conflicting, and correlated signals

### 6.1. Do not turn "unknown" into "safe"

If the device evaluation service does not respond, that value is `UNKNOWN`, not "trusted device".

Distinguish among:

- Signal with normal value.
- Signal with abnormal value.
- Signal could not be collected.
- Signal too stale to use.
- Signal from an untrusted source.

Missing a secondary signal might allow continuing under a conservative fallback policy. Missing a core verification condition might force the transaction to stop. These two cases must be specified separately.

When the risk system experiences an outage, the fallback plan should preserve a valid handling path for users while still protecting sensitive operations. Automatically accepting every request to avoid disruption is a security policy change, not a harmless technical choice.

### 6.2. Conflicting signals need precedence order

Examples:

- Familiar device, but the token has been revoked.
- Commonly used IP, but there is an alert that the recovery channel is compromised.
- Low-score transaction, but the account is on hold per an incident workflow.

In these cases, the policy needs to specify which conditions block and which conditions only contribute points. A summation must not accidentally negate a revocation command or a decisive alert.

### 6.3. Do not double-count evidence from the same source

"Familiar IP", "familiar location", and "commonly used network" may all originate from a single network indicator. Treating them as three independent pieces of evidence can cause risk to be underestimated.

Similarly, an email OTP and a recovery link sent to the same mailbox do not automatically become two independent verification factors. Policy should track evidence provenance and dependencies between signals.

## 7. Select thresholds based on error costs

### 7.1. Two categories of errors

- **False acceptance:** an unauthorized person completes recovery and takes over the account.
- **False friction or false rejection:** the legitimate account owner is required to take extra steps, wait, or cannot recover.

These two categories have different costs depending on operation, account, and context. A policy optimizing solely for completion rate may set thresholds too low. A policy optimizing solely for block rate may cause real owners to lose access long-term.

### 7.2. Interpretation via expected loss

If a calibrated attack probability estimate `p` exists, a simple model can assist design:

```text
expectedLoss(allow) = p × lossIfTakeover

expectedLoss(stepUp) =
    p × residualLossAfterStepUp
    + (1 - p) × legitimateUserFrictionCost
    + operatingCost
```

This model only helps compare costs; it does not replace mandatory verification conditions. An action is only entered into the comparison when that action is already eligible under policy.

Hypothetical example: a 1% attack probability and a takeover loss of 20,000 cost units yield an expected loss of 200 units if allowed immediately. The same probability with a loss of 200 units yields only 2 expected units.

Therefore, an identical probability does not force every operation to have the same decision. Real figures must be based on appropriate data, uncertainty levels, and the system's risk tolerance limits.

### 7.3. Data quality directly affects thresholds

A "no complaints" label does not guarantee a request was legitimate. Victims may report late or may not yet realize their account was compromised.

In addition:

- Blocked requests often do not reveal with certainty what would have happened if accepted.
- Historical data may reflect old policies and not represent traffic after changing thresholds.
- High-privilege accounts may have few samples yet cause major damage.
- New devices can be common among users who just lost a device; anomaly does not equate to attack.

When describing a rate, specify the numerator, denominator, time window, and how outcomes are determined. An undefined "0.1% fraud rate" is insufficient for choosing thresholds.

## 8. Structure of the server-side decision engine

The example below is pseudocode expressing decision ordering, not a complete implementation:

```text
decideRecovery(transaction, requestedAction, evidence, assessment, policy):
    require transaction is active
    require requestedAction belongs to transaction.allowedPurpose

    if mandatoryEvidenceIsInvalidOrMissing(evidence, requestedAction, policy):
        return REJECT_ATTEMPT

    if hasBlockingCondition(transaction, evidence, policy):
        return policy.decisionForBlockingCondition

    if assessment is missing, stale, invalid, or for another transaction:
        return policy.unknownRiskDecision

    if assessment.version is not supported by policy:
        return policy.unknownRiskDecision

    score = assessment.score

    if score < 30:
        return ALLOW_SCOPED_RECOVERY(requestedAction)

    if score < 60:
        return STEP_UP(policy.requiredAdditionalEvidence)

    if score < 80:
        return HOLD_FOR_REVIEW

    return REJECT_ATTEMPT
```

The validation function must reject out-of-scale scores and non-finite numeric values before passing through the comparison chain. If an errored score falls through to the allow branch due to a default mechanism, the threshold table on paper becomes meaningless.

Other constraints that need to be in the design:

- The server selects the policy and version; do not trust a version requested by the client.
- Evidence is bound to the exact account, transaction, purpose, and expiration.
- Attempt counts and request rates are controlled separately, not just contributing a small amount to the total score.
- Step-up results are recorded on the transaction; the system re-evaluates evidence and risk rather than subtracting a fixed number of points.
- A blocking condition that has not been legitimately cleared remains in effect after the user completes an additional step.

If additional verification cannot resolve the root cause of risk, repeating the same challenge does not make the transaction safer.

## 9. Decisions must be bound to the transaction lifecycle

```mermaid
flowchart TD
    A[Recovery request] --> B[Check transaction and mandatory evidence]
    B --> C{Blocking condition?}
    C -->|Yes| D[Reject or hold request]
    C -->|No| E[Assess risk]
    E --> F[Apply operation-specific policy]
    F --> G[Allow with scope]
    F --> H[Additional verification]
    F --> I[Hold for review]
    F --> J[Reject attempt]
    H --> K[Update evidence and re-evaluate]
    K --> B
    G --> L[Re-check before writing change]
    L --> M{Still eligible?}
    M -->|Yes| N[Execute and consume recovery grant]
    M -->|No| D
```

Between evaluation and credential modification, many events can occur: the token is used in another request, the user cancels recovery, the account is placed on hold, or the verification method is revoked.

To avoid applying an old decision to a new state:

1. Store assessment ID, policy version, action scope, and validity expiration on the server side.
2. Before completion, cross-check current state and events that invalidate the decision.
3. Execute checks, credential modification, and one-time grant consumption using a transaction or equivalent consistency mechanism.
4. For repeated submissions, return the appropriate completion status; do not re-execute the sensitive change.

When policy changes mid-transaction, define one of the handling approaches in advance: continue under the still-permitted version, re-evaluate under the new version, or terminate old transactions. An emergency change aimed at addressing a vulnerability should not be invalidated merely because an old decision has not expired.

Post-recovery, session policy must correspond to the incident type: revoke relevant sessions or tokens as needed, avoid immediately creating a full-privilege session beyond the verified scope, and require login or re-authentication per the flow's design.

## 10. Operate the policy and explain decisions

Each policy version should specify at minimum:

| Component | Content to specify |
| --- | --- |
| Scope | Operation types and applicable account groups |
| Mandatory conditions | Minimum evidence and blocking conditions |
| Thresholds | Boundaries, branch at threshold equality, score scale |
| Unknown states | Missing data, stale data, evaluator errors |
| Lifecycle | Decision validity and events forcing re-evaluation |
| Post-recovery | Session scope, notifications, and access changes |
| Ownership | Policy owner and exception process |

When deploying a new threshold, proposed decisions can be observed in shadow mode alongside active decisions to estimate impact. Observation mode must not automatically grant access, send extra challenges, or modify the account.

Useful metrics include legitimate user completion rate by branch, step-up rate, wait times, count of requests in unknown state, post-recovery complaints, and confirmed account takeover incidents. Both damage and friction must be viewed together, accounting for outcome label delay.

Decision logs should record transaction ID, action, decision, internal reason codes, and policy version. Minimize sensitive data, set retention limits, and enforce access control. Do not log plaintext recovery tokens, recovery codes, or authentication secrets.

For the requester, messages should guide the next step without revealing whether the account exists, scoring engine details, or how to bypass thresholds. Security notifications after changes should be sent over a sufficiently trusted channel per policy, avoiding complete reliance on contact details newly changed within the same transaction.

Support-agent exceptions must have a dedicated workflow: verification basis, operation scope, expiration, authority, and decision trail. An agent having permission to click a support button does not by itself create evidence that the requester is the account owner.

## 11. Common design mistakes

| Mistake | Consequence | Appropriate design direction |
| --- | --- | --- |
| Letting low scores go straight to credential change | Bypasses mandatory possession evidence | Check evidence before the threshold table |
| Using one threshold for password change and MFA deletion | Fails to reflect granted privilege and damage level | Bind policy to operation |
| Defaulting score to 0 when risk service fails | Turns missing data into a safety signal | Have an explicit unknown branch |
| Adding multiple signals from the same source as independent evidence | Creates an illusion of overconfidence | Track provenance and correlation |
| Auto-approving when wait time expires | Confuses delay with identity verification | Only proceed when defined conditions are met |
| Reusing an old decision after expanding the operation | Password reset privilege is used to replace MFA | Bind decision to purpose and scope |
| Recomputing threshold without checking before write | Accepts expired evidence | Check state and consume grants consistently |
| Rejecting attempts by locking the entire account indefinitely | Creates denial-of-access opportunities | Distinguish attempt, transaction, and account status |

## 12. Key takeaways

A good threshold policy does not only answer "what score triggers a block". It connects verification evidence, risk level, operation sensitivity, and transaction lifecycle into a decision with a clear scope.

The core principles are: a low score does not replace verification; blocking conditions are not offset by favorable points; missing data needs a separate branch; and recovery permissions must be re-verified before modifying the account. Arithmetic thresholds only have meaning when these conditions are preserved.
