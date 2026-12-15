# Recovery risk score

## 1. What is an account recovery risk score used for?

A recovery risk score is an aggregated signal score about an account recovery request, used to select an appropriate level of control before allowing credential changes. In this lesson, the score scale runs from 0 to 100; a higher score indicates a more concerning context.

Users may forget their password, lose the phone containing TOTP, lose a security key, or no longer have access to a passkey. These legitimate situations themselves often create a new device, a new network address, and a lack of familiar authentication factors. The system needs to detect account takeover while still providing a viable recovery path for the account owner.

The score helps answer: **what additional conditions does this request need before it can proceed?** Permission to change a password, reset MFA, or register a new passkey must be based on evidence and the policy specific to the operation.

According to NIST SP 800-63B-4, fraud indicators do not replace authentication factors and do not by themselves change the AAL level of a transaction. Therefore, a familiar IP and a low score cannot turn an unverified request into a request with sufficient evidence. [NIST SP 800-63B-4, Section 2](https://pages.nist.gov/800-63-4/sp800-63b.html#aal)

**Illustrative scope:** the weights, score thresholds, time windows, and state names below are hypothetical designs for learning purposes. They are not formulas from NIST or OWASP and must be calibrated for the actual service.

## 2. Separate three questions before building a formula

| Question | Data to inspect | Result |
| --- | --- | --- |
| Does the request show signs of abuse? | Frequency, device, network, recent changes, fraud signals | Risk score and reason codes |
| What has the requester proven? | Verification results of recovery codes, still-usable authenticators, accepted verification processes | Evidence record with scope and expiration |
| What is the damage if recovery is wrong? | Administrative privileges, data access permissions, ability to transfer assets | Minimum control level by operation and account |

Do not collapse all three questions into a single number and then allow all operations when that number is low.

For example, an administrator account and a news-reader account with the same score of 18 can still follow two different workflows. The administrator account is subject to a higher minimum control level because the consequence of a wrong decision is greater.

Similarly, an OTP sent to an email just verified only proves access to the mailbox at that point in time. This evidence scope does not implicitly include permission to remove MFA or replace the account's passkey.

A recovery decision can be modeled as follows:

~~~text
Decision =
    mandatory conditions of the operation
    + verified evidence
    + account impact level
    + current risk assessment
    + recovery case state
~~~

## 3. Select signals and identify trusted sources

Before assigning weights, it is necessary to know who provides each signal, when it is measured, and to what extent it can be spoofed.

| Signal group | Example | Interpretation |
| --- | --- | --- |
| Device and environment | Never-before-seen device; automation indicators | A new device increases uncertainty; a fingerprint is not proof of possession |
| Network | IP associated with abuse; unusual location | Used as a contextual signal; VPN, NAT, and network switching can cause false alerts |
| Recovery channel | Email or phone number recently changed; SIM swap alert | Evaluate channel history on the server; do not trust the claim "this is my old number" |
| Frequency | Multiple wrong code entries within a time window | Combine by case, account, and request source |
| Security changes | Just added an authenticator then requested deletion of the old factor | Inspect the event sequence and the evidence that authorized each change |
| Level of access loss | Lost one factor or lost all factors and backup channels | Reflects the difficulty of recovery; does not conclude user fraud |
| Data quality | Signal source expired, timed out, or has no history yet | Record missing-data state; do not treat as safe |

### 3.1. Only the server constructs decision inputs

The browser may send supporting information, but the server must verify and normalize it before passing it into the evaluation engine.

Values such as "trustedDevice=true", "riskScore=0", or "emailVerified=true" in a client request have no evidentiary value. The server retrieves verified events from its own data store and trusted signal services.

The IP address also needs to be determined through the configured proxy chain. Do not arbitrarily read headers sent by the client and treat them as the real IP.

### 3.2. Separate unknown state from no-risk state

A signal should have at least the following states:

~~~text
PRESENT(value, observedAt, source)
ABSENT(observedAt, source)
UNKNOWN(reason)
STALE(lastObservedAt, source)
~~~

"No SIM swap event found in a data source that returned a valid response" is different from "the SIM swap check service is timing out". The second state does not provide evidence that the phone number is safe.

Not every service has carrier data or device history. For signals not yet implemented, the policy must clearly specify fallback handling paths and applicability limits.

## 4. Build an explainable scoring model

Starting with a simple rule-based model often helps the operations team understand decisions. An illustrative model:

~~~text
R = min(100, 10 + E + C + V + H + L + U)

E: device and network environment, from 0 to 25
C: recovery channel uncertainty, from 0 to 30
V: abuse level by frequency, from 0 to 25
H: recent security changes, from 0 to 25
L: loss level of authentication methods, from 0 to 15
U: required evaluation data missing or expired, 0 or 15
~~~

Example rules for calculating components:

| Component | Illustrative rule |
| --- | --- |
| E | New device adds 15, suspicious network adds 15; group cap 25 |
| C | Channel recently changed adds 20, potential channel takeover alert adds 30; group cap 30 |
| V | Based on failed verification attempts in a 15-minute window: 0–2 attempts is 0; 3–5 attempts is 10; 6 or more attempts is 25 |
| H | Sensitive security change within 24 hours before the request adds 20 |
| L | Loss of all usable authenticators adds 15 |
| U | Missing or expired signal required by policy adds 15 and flags for uncertainty handling |

Capping scores per group reduces the effect of adding multiple indicators that stem from nearly the same cause. However, correlation between groups must also be considered. For example, the same email change event might appear in both C and H; a deliberate decision must be made whether to treat it as a single signal or a combination that genuinely increases risk.

In this model, a familiar device does not subtract points to offset a channel showing signs of takeover. If score-reducing factors are added later, the reduction cap must be bounded and mandatory conditions must remain intact.

### 4.1. A score of 70 does not mean a 70% probability of fraud

A rule-based score scale only represents priority order and control levels defined by the system. Do not call a score of 70 a 70% probability unless there is a calibrated and validated model against a clear outcome definition.

If using a probabilistic model, the predicted event must be defined, such as "request confirmed as account takeover within 30 days". This probability still differs from expected damage: a request with low likelihood of fraud but very large consequences still requires strong controls.

### 4.2. Place mandatory conditions outside addition

Certain events make the current self-service path no longer eligible, regardless of the total score:

- Invalid, expired, or already-used token: reject the operation using that token.
- Insufficient evidence for changing MFA: continue verifying using a method permitted by policy.
- Code delivery channel confirmed compromised: stop using that channel for the case and switch to an independent path.
- Account with special control requirements: apply the defined minimum workflow, which may include manual processing.
- Verified compromise report exists: route to the incident response workflow.

Do not confuse an unverified report from a stranger with sufficient evidence to lock an account. Attackers can exploit the recovery entry point itself to cause denial of service.

## 5. Translate scores into finite actions

Suppose the system uses the following policy table:

| Score | Illustrative handling branch | Condition to continue |
| --- | --- | --- |
| 0–24 | Continue standard recovery path | Evidence must meet the requirements of the exact operation |
| 25–59 | Require additional verification | An additional method is available and sufficiently independent |
| 60–100 | Route to enhanced control workflow | Manual verification or approved alternative workflow |
| Any score but required data is insufficient | Pause self-service decision | Re-collect data or switch to a controlled alternative path |
| Any score but violates mandatory condition | Do not execute current operation | Address the exact cause; do not use the score to bypass |

"Continue" may simply mean allowing navigation to the new password entry screen. It does not by itself grant a full login session, allow fund transfers, or delete all authentication factors.

Additional verification must match what the user still has. If the user lost their TOTP phone, requiring a TOTP from that same phone does not create a useful recovery path. The system can switch to previously issued recovery codes, another still-controlled authenticator, or an appropriate alternative workflow.

Two codes sent to the same mailbox still depend on the same mailbox. Sending another OTP through that channel does not create two independent pieces of evidence.

OWASP recommends treating MFA changes as high-risk operations, re-checking authentication rather than relying solely on an open session, and notifying the user when factors change. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

## 6. Scoring examples and decision interpretation

### Case A: Lost password but still has another method

The user uses a familiar device, has no network alerts, the channel has not recently changed, there are no recent failed attempts, and data is complete.

~~~text
R = 10 + 0 + 0 + 0 + 0 + 0 + 0 = 10
~~~

The system can continue the standard path. The user must still complete the evidence required by the password reset policy. If a valid strong authenticator remains, prefer using it per the service's policy.

### Case B: Lost all authenticators and using a new machine

New device, non-suspicious network, recovery channel not recently changed, four failed verifications in the measurement window, no other security changes.

~~~text
E = 15
C = 0
V = 10
H = 0
L = 15
U = 0

R = 10 + 15 + 0 + 10 + 0 + 15 + 0 = 50
~~~

The recommended branch is additional verification. If no sufficiently strong method remains available, the system switches to another handling path per policy; do not lower requirements just to complete the case.

### Case C: Channel recently changed and signs of takeover

New device and suspicious network; recovery email recently changed and channel has an alert; seven failed verifications; recent security change; lost all authenticators.

~~~text
E = min(25, 15 + 15) = 25
C = min(30, 20 + 30) = 30
V = 25
H = 20
L = 15
U = 0

R = min(100, 10 + 25 + 30 + 25 + 20 + 15) = 100
~~~

If the channel's compromised status has been confirmed, the mandatory condition blocking use of that channel is applied first. The score of 100 helps prioritize review, while the reason for stopping the current path is that the channel is no longer suitable.

### Case D: Unable to retrieve data

Available signals are not unusual, but the required security change history source is timing out.

~~~text
R = 10 + 15 = 25
dataComplete = false
~~~

The incomplete-data branch is applied; 25 is not treated as sufficient to use a single OTP step to replace all checks. Bounded retries or switching to another workflow may be used; avoid waiting indefinitely.

## 7. Java example: policy router

The code snippet below only illustrates separating the score from mandatory conditions. It does not verify tokens, perform identity proofing, or modify the account. Inputs must be generated by the server after normalizing data.

~~~java
public final class RecoveryRiskPolicy {
    public enum Route {
        REJECT_CURRENT_PROOF,
        INCIDENT_REVIEW,
        RESTRICTED_CHANNEL_REVIEW,
        INCOMPLETE_DATA_REVIEW,
        PRIVILEGED_ACCOUNT_REVIEW,
        MANUAL_REVIEW,
        COLLECT_REQUIRED_PROOF,
        STEP_UP,
        CONTINUE_STANDARD_FLOW
    }

    public record Signals(
            boolean newDevice,
            boolean suspiciousNetwork,
            boolean recoveryChannelRecentlyChanged,
            boolean channelTakeoverWarning,
            int failedVerificationsInWindow,
            boolean recentSecurityChange,
            boolean allAuthenticatorsLost,
            boolean requiredDataComplete) {
        public Signals {
            if (failedVerificationsInWindow < 0) {
                throw new IllegalArgumentException("Negative failure count");
            }
        }
    }

    public record Gates(
            boolean currentProofInvalid,
            boolean confirmedAccountCompromise,
            boolean confirmedRecoveryChannelCompromise,
            boolean privilegedAccountRequiresReview,
            boolean minimumProofSatisfied) {}

    public record Decision(int score, Route route) {}

    public static int score(Signals s) {
        int environment = Math.min(25,
                (s.newDevice() ? 15 : 0)
                + (s.suspiciousNetwork() ? 15 : 0));
        int channel = Math.min(30,
                (s.recoveryChannelRecentlyChanged() ? 20 : 0)
                + (s.channelTakeoverWarning() ? 30 : 0));
        int velocity = s.failedVerificationsInWindow() >= 6 ? 25
                : s.failedVerificationsInWindow() >= 3 ? 10 : 0;
        int history = s.recentSecurityChange() ? 20 : 0;
        int loss = s.allAuthenticatorsLost() ? 15 : 0;
        int uncertainty = s.requiredDataComplete() ? 0 : 15;
        return Math.min(100,
                10 + environment + channel + velocity
                + history + loss + uncertainty);
    }

    public static Decision evaluate(Signals s, Gates g) {
        int risk = score(s);
        Route route;

        if (g.currentProofInvalid()) {
            route = Route.REJECT_CURRENT_PROOF;
        } else if (g.confirmedAccountCompromise()) {
            route = Route.INCIDENT_REVIEW;
        } else if (g.confirmedRecoveryChannelCompromise()) {
            route = Route.RESTRICTED_CHANNEL_REVIEW;
        } else if (!s.requiredDataComplete()) {
            route = Route.INCOMPLETE_DATA_REVIEW;
        } else if (g.privilegedAccountRequiresReview()) {
            route = Route.PRIVILEGED_ACCOUNT_REVIEW;
        } else if (risk >= 60) {
            route = Route.MANUAL_REVIEW;
        } else if (!g.minimumProofSatisfied()) {
            route = Route.COLLECT_REQUIRED_PROOF;
        } else if (risk >= 25) {
            route = Route.STEP_UP;
        } else {
            route = Route.CONTINUE_STANDARD_FLOW;
        }

        return new Decision(risk, route);
    }

    private RecoveryRiskPolicy() {}
}
~~~

The example uses records, requiring Java 16 or higher. The "review" branches are routing outcomes; a support agent must still follow the workflow and record evidence, and must not arbitrarily bypass conditions.

The external orchestrator needs to manage step-up completion, evidence scope, and case state transitions. Do not repeatedly call `evaluate` and ask the user to repeat the same challenge endlessly. After step-up, the system checks whether the requirements of the elevated branch have been satisfied; the base score may still remain high.

If multiple priority conditions apply simultaneously, all relevant reason codes must be recorded in the audit log. The single `Route` in the example only represents the next action.

## 8. Evaluation across the case lifecycle

~~~mermaid
flowchart TD
    A[Recovery request] --> B[Create case and anti-abuse controls]
    B --> C[Collect data and assess risk]
    C --> D{Permitted handling path}
    D --> E[Standard verification]
    D --> F[Additional verification]
    D --> G[Enhanced control or pause]
    E --> H[Re-evaluate before change]
    F --> H
    G --> H
    H --> I{Sufficient evidence and current conditions met?}
    I -->|Yes| J[Execute change in transaction]
    I -->|Not yet| K[Collect more or close case]
    J --> L[Notify and control sessions]
~~~

Rejected or paused paths only reach the re-evaluation step after the corresponding cause has been resolved.

Evaluate at least upon case intake, after new significant evidence is provided, and immediately before a sensitive change. Between two points in time, the user might report account takeover, a channel might be changed, or the case might expire.

An assessment snapshot should include:

~~~text
caseId
evaluatedAt
validUntil
policyVersion
accountSecurityRevision
recoveryChannelRevision
score
reasonCodes
dataQuality
requiredProofs
route
~~~

This is an internal record bound to the case. Do not send the entire snapshot to the client as a self-modifiable permit.

For example, a request is evaluated at 10:00, but at 10:02 an email change is recorded on the account. When the user submits the code at 10:03, the server checks the revision and re-evaluates instead of using the 10:00 result. If required data is unavailable at that moment, apply the incomplete-data branch.

### 8.1. A score does not prevent race conditions

Before completion, a transaction or equivalent concurrency control mechanism must ensure:

1. The case is still valid and not yet completed.
2. Evidence is bound to the exact account, exact case, and exact purpose.
3. Current conditions still match the decision.
4. One-time tokens are marked as used together with the credential change.
5. Security state and session control requirements are updated consistently.

Revision checks can be used to detect concurrent changes. When the revision differs from expected, reload state and re-evaluate; do not silently apply the old decision.

If notifications or session invalidation reside in another system, persist a durable event alongside the transaction, such as a transactional outbox, and process it with retries and idempotency. Permission restrictions must take effect in line with security requirements before the account can be used fully.

## 9. Maintain foundational controls at every score level

A low score does not permit bypassing token integrity or anti-abuse measures. OWASP recommends that reset tokens be cryptographically randomly generated, sufficiently unpredictable, stored securely, have an expiration, and be single-use; initiation responses should be consistent to limit account enumeration. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

For the design in this lesson:

- Only allow a token to perform its bound purpose; do not use a password reset token as permission to remove MFA.
- Limit code attempts and resends across multiple dimensions; IP-only rate limits easily affect users sharing a network and can be bypassed with multiple IPs.
- Keep public responses to what is necessary for the user; do not return detailed weights, account lookup results, or internal fraud signals.
- Stop or throttle suspicious requests within an appropriate scope; do not lock legitimate logins just because someone sends many reset requests.
- After changes, apply session and refresh token policies according to incident type; a takeover incident requires a stronger handling path than an ordinary forgotten password.
- Use a narrowly scoped recovery session when needed, and require appropriate authentication before subsequent sensitive operations.

NIST SP 800-63B-4 describes recovery method categories and notification requirements when recovery occurs. Specific choices must still match the assurance level and context of the account. [NIST SP 800-63B-4, Section 4.2](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

## 10. Calibrate the model with appropriate data

Start by running in observation mode: compute scores and log proposed decisions while the existing workflow still determines the outcome. Then evaluate by recovery type, account privilege, and user group.

Useful metrics include:

| Metric | Meaning |
| --- | --- |
| Post-recovery takeover rate | Evaluates confirmed incidents within a defined observation window |
| Legitimate case false-block rate | Measures impact on real account owners |
| Completion and drop-off rates | Detects recovery paths that are too difficult or unusable |
| Completion time and support volume | Evaluates operational cost |
| Missing-data rate by source | Identifies timeouts or low signal coverage |
| Score distribution by version | Detects anomalous shifts when deploying a new policy |

A completed request is not automatically a "legitimate" label. Account owners may discover a takeover days later. Blocked requests also often lack outcome labels because they had no chance to complete; data solely from approved cases suffers from selection bias.

If using a machine learning model, split data chronologically and control for the same account appearing in both training and evaluation sets. Do not use events only available after the decision as input features.

Review frequent travelers, VPN users, accessibility-assistive devices, and new users without history separately. Lack of history is not evidence of fraud. Thresholds must balance detection capability with legitimate recoverability, while preserving mandatory conditions for each operation.

During calibration, increasing difficulty on the self-service path must be accompanied by an alternative path that actually works; routing everything to manual support does not guarantee safety if support lacks procedures.

## 11. Audit, privacy, and explainability

Decision records must be sufficient to answer who or which component made the decision, based on data at what point in time, using which policy version, and why.

Reason codes such as `NEW_DEVICE`, `RECENT_CHANNEL_CHANGE`, `RECOVERY_FAILURE_BURST`, or `REQUIRED_SIGNAL_UNAVAILABLE` can be logged. For manual overrides, store the approver's identity, reason, referenced evidence, and permitted exception scope.

Do not log passwords, OTPs, recovery codes, or reset tokens. Location and device data need a clear usage purpose, access restrictions, and retention limits. Avoid collecting overly granular fingerprints just because they can be collected.

If historical records indicate the account was compromised, do not update devices or behaviors from that period into the trusted baseline. Only update the baseline through defined workflows to reduce the risk of attackers "acclimating" their behavior.

## 12. Mistakes that easily turn recovery into an account takeover path

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Allowing reset when score is below threshold despite insufficient evidence | Familiar context is treated as identity | Keep an independent evidence gate |
| Adding up many signals with the same root cause | Artificially inflated score | Group signals and check correlation |
| Letting good points offset severe warning points | One familiar sign masks an incident | Place mandatory conditions outside the score |
| Turning timeouts into a score of 0 | Infrastructure failure reduces protection | Represent unknown data explicitly |
| Reusing an old result throughout the case | Ignores changes occurring after assessment | Check revisions and re-evaluate |
| Lowering requirements because the user has no factors left | Creates an MFA bypass path | Provide a defined alternative workflow |
| Sending multiple codes to the same channel and treating it as step-up | Evidence still shares a single point of failure | Verify independence of methods |
| Locking the whole account due to abnormal reset requests | Attackers cause denial of service | Restrict only the specific request and recovery path |
| Support staff can bypass every gate | Manual workflow becomes a backdoor | Constrain authority, evidence, and audit |

A risk score is useful when it leads to clear, explainable actions and has a handling path for missing data. The conditions for completing recovery remain sufficient evidence, proper permission scope, valid current state, and consistently executed changes.
