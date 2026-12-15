# Adaptive Challenge: Tailoring Authentication to Risk

> **Chapter:** Risk-based authentication  
> **Scope:** Module **SECURITY_AUTHENTICATION_FUNDAMENTALS** covers identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson focuses on adaptive challenges: using context and risk signals to decide when to allow continuation, when to require step-up, and when to restrict or deny, while keeping assurance requirements and access controls consistent.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain risk-based authentication and adaptive challenges; distinguish risk signals from identity authentication evidence.
2. Identify risk signals from account, device, network, behavior, session, and transaction data.
3. Design policies combining baseline assurance, risk level, and action sensitivity.
4. Select appropriate challenges such as passkey, security key, TOTP, or re-authentication based on phishing resistance and transaction binding.
5. Avoid lowering security requirements merely because a risk score is low or device signals look familiar.
6. Design `ALLOW`, `STEP_UP`, `RESTRICT`, and `DENY` decisions along with error, timeout, and abuse handling.
7. Reduce false positives, protect privacy, and evaluate unfair impacts of risk signals.
8. Implement a policy engine (PDP) and enforcement (PEP) in Java/Spring, and build a test matrix.

## 2. What is risk-based authentication?

**Risk-based authentication (RBA)** is an approach that tailors authentication requirements based on request context and risk signals. The system assesses the degree to which a request exhibits unusual indicators or high impact, then chooses an appropriate action.

Examples:

- User signs in from a regularly used device, then views a normal profile page: can continue with the current valid session.
- User signs in from a new environment and then requests changing the recovery email: can require re-authentication with a strong method.
- A session exhibits unusual behavior and attempts to add a new authenticator: can temporarily restrict operations or require additional verification.
- Credentials are confirmed compromised or the request shows clear signs of attack: can deny and trigger account protection workflows.

An adaptive challenge is the policy component that selects **which challenge, for which action, and for what duration**. It is not an independent measure of identity. The risk score is only an input supporting the decision; authentication evidence must still be verified according to protocol.

## 3. RBA does not replace authentication and authorization

Three questions must remain separate:

| Layer | Question | Example |
|---|---|---|
| **Authentication** | Did the subject prove control over a registered authenticator? | Valid WebAuthn assertion |
| **Risk assessment** | What anomalous indicators or risk level does the request/session show? | New IP, credential stuffing pattern, transaction anomaly |
| **Authorization** | Does the subject have permission to perform this action on this resource? | User has permission to edit invoices belonging to their tenant |

A low-risk request does not mean the user is authorized to access a resource. A request that passes step-up is also not automatically allowed to perform any action. After the challenge, the API must still verify principal, audience, scope, tenant, ownership, and policy.

Conversely, high risk does not necessarily mean the identity is false. Legitimate users may travel, change phones, or use a new corporate network. Policy must react according to risk level and action impact, rather than automatically labeling the user an attacker.

## 4. Risk dimensions to consider

A risk engine can combine multiple signal groups:

| Category | Examples | Limitations |
|---|---|---|
| **Account** | Account age, recent recovery, password change, new authenticator | Should not use account age as proof of identity |
| **Credential** | Credential stuffing, leaked passwords from threat intelligence, failure counts | Do not log or store passwords to compute risk |
| **Device** | Registered device, managed status, key/device attestation if available | Fingerprints can change or be spoofed |
| **Network** | New IP/ASN, proxy/Tor signal, reputation, estimated location | Shared IPs, VPNs, and roaming cause false positives |
| **Behavior** | Interaction speed, action sequence, timing, automation patterns | Requires data minimization and avoiding excessive profiling |
| **Session** | Session age, `auth_time`, privilege changes, session anomalies | An older session does not automatically mean compromise |
| **Transaction** | Amount, new recipient, payment info change, irreversible actions | Needs binding to server-side transaction data |
| **Threat intelligence** | Credential leaks, bot sources, known malicious infrastructure | Data sources have latency and inaccuracies |

Not every signal carries the same value across every use case. A new IP may matter little when viewing public documentation, but becomes much more important when paired with a recent recovery and a request to transfer high-value funds.

## 5. Risk signals are not identity proof

Certain signals only describe the environment and do not prove the actor is the rightful user:

- An IP address is not an identity; many people may share NAT or a proxy.
- `User-Agent` is easily spoofed and is not a secret.
- A device fingerprint is not cryptographic proof of device control.
- Geolocation is only a network or device estimate; it should not be treated as an exact location.
- Long-lived cookies can be copied; a "familiar device" does not guarantee the session has not been stolen.
- A prior successful sign-in does not prove the current request is safe.

Stronger device signals can come from device-bound keys, managed-device attestation, or sender-constrained credentials, though they still must be verified against the trust model and endpoint compromise resistance.

Policy should specify whether each signal is:

1. Cryptographically verifiable protocol evidence.
2. Authoritative server-side state.
3. A risk signal with defined confidence and expiration.

Do not add a weak fingerprint into a score and claim the device has been verified.

## 6. Adaptive challenge decision model

A sound policy combines **mandatory baseline assurance** with risk assessment:

1. Check whether the request has a valid credential/session.
2. Identify principal, client, resource, and action.
3. Determine the baseline assurance required by the action.
4. Collect relevant risk signals and assess the confidence of each signal.
5. Determine the risk band and mandatory rules.
6. Select `ALLOW`, `STEP_UP`, `RESTRICT`, or `DENY`.
7. If `STEP_UP`, choose an authenticator meeting the baseline and bind the challenge to the request.
8. After the challenge succeeds, re-evaluate policy and authorization before executing the action.

~~~mermaid
flowchart TD
    A["Incoming request"] --> B["Validate session/token and identify principal"]
    B --> C["Resolve client, resource and action"]
    C --> D["Check mandatory baseline assurance"]
    D --> E["Collect trusted risk signals"]
    E --> F["Evaluate policy and risk band"]
    F --> G{"Decision"}
    G -->|"ALLOW"| H["Continue to authorization"]
    G -->|"STEP_UP"| I["Issue context-bound challenge"]
    G -->|"RESTRICT"| J["Limit action or require review"]
    G -->|"DENY"| K["Reject and record security event"]
    I --> L{"Challenge verified?"}
    L -->|"Yes"| M["Re-evaluate policy and authorization"]
    L -->|"No / expired"| K
    H --> N["Execute only if resource policy allows"]
    M --> N
~~~

Baseline assurance must not be lowered simply because the risk score is low. For example, if an administrative action mandates phishing-resistant MFA, a familiar device cannot turn a password alone into sufficient assurance.

## 7. Policy decisions

| Decision | Meaning | Example |
|---|---|---|
| **ALLOW** | Allow continuation if authentication and authorization are valid | Reading low-sensitivity data, low risk |
| **STEP_UP** | Require stronger or fresher authentication evidence | Adding a passkey, changing recovery, high-value action |
| **RESTRICT** | Limit capabilities or require review | Allow viewing status while blocking funds transfer |
| **DENY** | Reject request per mandatory rule or unacceptable risk | Revoked credential, invalid proof, clear compromise indicators |

`RESTRICT` can take forms such as:

- Read-only access, temporarily blocking security changes.
- Limiting transaction count or amount.
- Requiring a waiting period after recovery.
- Routing to manual review.
- Revoking the current session and requiring re-login from a trusted channel.

Do not use `DENY` solely on a single weak signal if doing so causes widespread wrongful lockouts. However, mandatory rules such as invalid tokens, revoked credentials, or bad challenge signatures must always be denied.

## 8. Risk scores and risk bands

Some systems generate numeric scores or risk bands such as `LOW`, `MEDIUM`, and `HIGH`. Scores can inform policy, but there is no universal scale valid for all organizations.

Illustrative example:

~~~text
Risk signals:
  unfamiliar_network       = true
  recent_account_recovery  = true
  known_credential_abuse   = false
  high_value_action        = true

Policy result:
  risk_band = HIGH
  decision  = STEP_UP or RESTRICT
  required_assurance = PHISHING_RESISTANT
~~~

Do not treat this example as production thresholds. Thresholds must be calibrated using data, the threat model, false positive/negative costs, and monitored testing.

### Mandatory rules vs. scores

Separate:

- **Hard constraints:** invalid token signature, revoked session, confirmed credential compromise, challenge replay, disabled account. These conditions must not be offset by a low risk score.
- **Risk score/band:** aggregates imperfect signals to select challenges or restrictions.
- **Action baseline:** minimum assurance level based on action/resource sensitivity.

Never use score addition to allow a request that violates a hard constraint.

## 9. Selecting the right adaptive challenge

The challenge must meet mandatory assurance levels and align with the risk:

| Method | Characteristics | When to consider |
|---|---|---|
| **Passkey/WebAuthn** | Can resist phishing via origin/RP ID binding and key proof | Step-up for sensitive actions if credential and policy align |
| **Security key** | Hardware authenticator, typically supports phishing-resistant WebAuthn | Privileged accounts or high assurance |
| **TOTP** | Time-based code relying on shared secret | Step-up when policy permits; vulnerable to phishing/relay |
| **Push approval** | Confirmation via registered app | Requires number matching/context, push fatigue protection |
| **Password re-entry** | Re-verifies knowledge factor | Insufficient if phishing-resistant MFA is required |
| **Recovery code** | One-time backup code | Recovery per policy; not equivalent to strong authenticators by default |
| **mTLS/DPoP** | Binds token to client certificate/key | Workload/API sender-constraining; not a typical interactive user challenge |

Simply adding another factor does not linearly increase assurance. Two methods may depend on the same device, the same channel, or the same compromised factor. Policy must evaluate independence and phishing resistance against the chosen standard/definition.

### Do not downgrade challenges to weaker methods

If an action requires phishing-resistant authentication, an unavailable passkey should not automatically lead to an SMS or email code. Options include:

- Requiring another registered security key/passkey.
- Routing to recovery with equivalent assurance and additional review.
- Holding the operation until the user has an appropriate method.

Fallbacks are part of the threat model. Attackers routinely target fallback paths that are weaker than the primary path.

## 10. Challenges must bind to the exact request

Successful step-up should not be just a boolean flag saying MFA passed. The challenge/grant must bind to:

- Principal (issuer + subject/account).
- Session ID/version and client.
- Resource/tenant.
- Specific action.
- Transaction digest/version if it is a transaction.
- Accepted assurance/method.
- Authentication timestamp and grant expiration.
- Whether it has already been consumed.

Example:

~~~text
Step-up context:
  principal = user-104
  session = current-session-version
  client = banking-web
  resource = account-A104
  action = TRANSFER
  transaction_digest = SHA256(canonical_transaction)
  required_assurance = PHISHING_RESISTANT
  expires_at = short-deadline
  consumed = false
~~~

If the amount, recipient, currency, or transaction version changes after user confirmation, the old challenge must become invalid.

## 11. Session freshness and re-authentication

Risk policy must distinguish:

- **Token issuance time (`iat`):** when the token was issued.
- **Authentication time (`auth_time`):** when the user actually authenticated per claim/profile.
- **Session creation time:** when the local session was created.
- **Step-up time:** when the additional challenge completed.

A newly issued token does not necessarily mean the user just re-authenticated; a token may have been refreshed from an old authentication event. For sensitive operations, policy should rely on verified `auth_time`/step-up events and enforce freshness limits.

Examples:

- Viewing a profile page: a non-expired session may suffice.
- Changing password or authenticator: require recent re-authentication.
- High-value funds transfer: fresh step-up, transaction binding, and account permission checks.
- Admin accounts: phishing-resistant method and stricter freshness.

## 12. Context-aware policy must not become device fingerprint authentication

A previously seen device can raise context confidence, but is not sole proof of authentication:

- Device cookies can be copied.
- Fingerprints can change after browser updates or privacy settings changes.
- Multiple users may share a machine.
- Attackers may use the same VPN/proxy or spoof `User-Agent`.
- Even a registered device can be controlled by malware.

If strong device binding is needed, use appropriate proof-of-possession/attestation mechanisms and understand the trust model. Even attestation does not prove the user has permissions on a resource; authorization remains a separate step.

## 13. Abuse controls for challenges

Adaptive challenges themselves can be abused to cause annoyance or lock out accounts:

- **MFA fatigue/push bombing:** sending repeated pushes hoping the user accidentally approves.
- **OTP brute force:** trying multiple codes within the time window.
- **Challenge flooding:** generating large numbers of challenges to increase load or cause confusion.
- **Recovery abuse:** exploiting weak challenges to swap authenticators.
- **Step-up downgrade:** deliberately choosing a weaker fallback.
- **Enumeration:** differing responses revealing whether an account exists or which methods it has enrolled.

Controls:

- Rate limit by account, session, IP/network, and challenge ID; avoid limiting solely by IP.
- Limit pending challenges and their time-to-live.
- Cooldown/backoff and push fatigue detection.
- Number matching or clear context display for push prompts.
- Do not leak excessive information in error responses.
- Log challenge issued/approved/denied/expired events with a correlation ID.
- Provide a workflow for users to report prompts they did not initiate.
- Limit fallback attempts and disallow fallbacks weaker than the baseline.

Rate limits must be balanced so they do not easily cause denial-of-service for legitimate users. When temporarily locked, provide a safe recovery path and clear messaging.

## 14. Privacy, fairness, and risk signal quality

The risk engine may process IPs, estimated locations, device attributes, behavior, and account data. This data can be sensitive or create disparate impact across user groups.

Principles:

1. Collect signals necessary for the specific protection purpose.
2. Do not retain detailed location history if a coarse-grained signal suffices.
3. Set retention and access controls for risk telemetry.
4. Do not use sensitive attributes or their proxies as discriminatory signals.
5. Measure false positives/negatives across cohorts and usage conditions as permitted by law/policy.
6. Provide review/appeal workflows for users wrongly blocked.
7. Explain at a safe level: inform users of the required action without revealing detailed anti-fraud rules.
8. Monitor drift as user behavior, networks, or the threat landscape evolve.

A model with high overall accuracy can still produce varying false-challenge rates across groups or network regions. Quality must be evaluated by real-world impact, not a single aggregate metric.

## 15. Policy engine architecture: PDP and PEP

A common design separates:

- **Policy Decision Point (PDP):** receives principal, action, resource, authentication context, and risk signals; returns a decision along with assurance/challenge requirements.
- **Policy Enforcement Point (PEP):** enforces the decision at the gateway, controller, or service.
- **Signal providers:** deliver risk signals with source, timestamp, confidence, and expiry.
- **Challenge service:** creates and verifies context-bound challenges.
- **Session/token service:** checks state, freshness, and revocation.
- **Audit/telemetry:** records decision IDs, reason codes, and outcomes without storing secrets.

~~~mermaid
flowchart LR
    REQ["Request"] --> PEP["PEP / API gateway"]
    PEP --> PDP["Policy Decision Point"]
    PDP <-->|"Signals + confidence + age"| SIG["Risk signal providers"]
    PDP <-->|"Session, auth_time, assurance"| SES["Session / identity service"]
    PDP --> DEC["ALLOW / STEP_UP / RESTRICT / DENY"]
    DEC --> PEP
    PEP --> CH["Challenge service"]
    CH --> AUTH["Registered authenticator"]
    PEP --> API["Resource authorization + action"]
    PDP --> AUD["Decision audit"]
    CH --> AUD
~~~

Decisions should include:

- `decision_id` for correlation.
- `decision` and `reason_codes`.
- `required_assurance` and `allowed_methods`.
- `challenge_purpose`/`transaction_binding` if step-up.
- `expires_at` and policy version.

Do not return full rules or fraud thresholds to clients; reason codes suffice for operations and user support.

## 16. Error handling and fail-open/fail-closed

The risk service may fail, slow down, or return stale data. Policy must predefine how to respond:

| Situation | Recommended behavior |
|---|---|
| Risk service timeout on low-sensitivity read | Use baseline assurance and defined fallback policy; log degraded mode |
| Risk service timeout on high-value transfer | Restrict or step-up per baseline; do not default to low risk |
| Authenticator verification error | Reject challenge; do not allow action |
| Signal provider returns stale data | Lower confidence or drop signal per TTL; do not treat stale as fresh evidence |
| Challenge service unavailable | Hold sensitive operations; do not bypass challenge |
| Session revoked | Deny even if risk score is low |
| Policy engine unavailable | Use approved per-action fallback policy; prefer fail-closed for privileged actions |

**Fail-open** can only be appropriate for low-sensitivity actions when baseline authentication and authorization are still guaranteed, scope/time windows are bounded, and auditing is active. Fail-open never means bypassing signature checks, token validation, session revocation, or authorization.

## 17. Java: modeling risk assessment and decisions

The following example illustrates separating risk signals from baseline assurance and policy decisions:

~~~java
enum Assurance {
    PASSWORD_ONLY,
    MFA,
    PHISHING_RESISTANT
}

enum Decision {
    ALLOW,
    STEP_UP,
    RESTRICT,
    DENY
}

record RiskSignals(
    boolean credentialAbuseConfirmed,
    boolean recentRecovery,
    boolean unfamiliarNetwork,
    boolean unusualTransaction,
    Instant observedAt
) {}

record AuthContext(
    String principalId,
    String sessionId,
    String clientId,
    String audience,
    Assurance currentAssurance,
    Instant authenticatedAt
) {}

record AccessIntent(
    String action,
    String resourceId,
    Assurance requiredBaseline,
    boolean highImpact
) {}

record PolicyDecision(
    Decision decision,
    Assurance requiredAssurance,
    Set<String> allowedMethods,
    Set<String> reasonCodes
) {}
~~~

Policy engine:

~~~java
final class AdaptiveAuthenticationPolicy {

    PolicyDecision evaluate(
            AuthContext auth,
            AccessIntent intent,
            RiskSignals risk,
            Instant now) {

        if (risk.credentialAbuseConfirmed()) {
            return decision(
                Decision.DENY,
                intent.requiredBaseline(),
                Set.of(),
                "CONFIRMED_CREDENTIAL_ABUSE"
            );
        }

        boolean riskSignalFresh = risk.observedAt() != null
            && !risk.observedAt().isAfter(now)
            && !risk.observedAt().isBefore(now.minus(Duration.ofMinutes(2)));

        if (!riskSignalFresh && intent.highImpact()) {
            return decision(
                Decision.RESTRICT,
                intent.requiredBaseline(),
                Set.of(),
                "RISK_SIGNAL_MISSING_OR_STALE"
            );
        }

        if (auth.authenticatedAt() == null
                || auth.authenticatedAt().isAfter(now)) {
            return decision(
                Decision.STEP_UP,
                intent.requiredBaseline(),
                methodsFor(intent.requiredBaseline()),
                "AUTHENTICATION_CONTEXT_INVALID"
            );
        }

        if (intent.highImpact()
                && auth.authenticatedAt().isBefore(
                    now.minus(Duration.ofMinutes(5)))) {
            return decision(
                Decision.STEP_UP,
                intent.requiredBaseline(),
                methodsFor(intent.requiredBaseline()),
                "AUTHENTICATION_NOT_FRESH"
            );
        }

        if (strength(auth.currentAssurance())
                < strength(intent.requiredBaseline())) {
            return decision(
                Decision.STEP_UP,
                intent.requiredBaseline(),
                methodsFor(intent.requiredBaseline()),
                "BASELINE_ASSURANCE_NOT_MET"
            );
        }

        if (risk.recentRecovery() && intent.highImpact()) {
            return decision(
                Decision.RESTRICT,
                intent.requiredBaseline(),
                Set.of(),
                "RECENT_RECOVERY_HIGH_IMPACT"
            );
        }

        if (risk.unusualTransaction() && intent.highImpact()) {
            return decision(
                Decision.STEP_UP,
                Assurance.PHISHING_RESISTANT,
                methodsFor(Assurance.PHISHING_RESISTANT),
                "UNUSUAL_HIGH_IMPACT_TRANSACTION"
            );
        }

        if (risk.unfamiliarNetwork() && intent.highImpact()) {
            return decision(
                Decision.STEP_UP,
                intent.requiredBaseline(),
                methodsFor(intent.requiredBaseline()),
                "UNFAMILIAR_NETWORK_HIGH_IMPACT"
            );
        }

        return decision(
            Decision.ALLOW,
            intent.requiredBaseline(),
            Set.of(),
            "BASELINE_AND_POLICY_SATISFIED"
        );
    }

    private int strength(Assurance assurance) {
        return switch (assurance) {
            case PASSWORD_ONLY -> 1;
            case MFA -> 2;
            case PHISHING_RESISTANT -> 3;
        };
    }

    private Set<String> methodsFor(Assurance assurance) {
        return switch (assurance) {
            case PASSWORD_ONLY -> Set.of("PASSWORD");
            case MFA -> Set.of("TOTP", "PUSH_WITH_NUMBER_MATCHING");
            case PHISHING_RESISTANT -> Set.of("WEBAUTHN", "SECURITY_KEY");
        };
    }

    private PolicyDecision decision(
            Decision decision,
            Assurance assurance,
            Set<String> methods,
            String reason) {
        return new PolicyDecision(
            decision,
            assurance,
            methods,
            Set.of(reason)
        );
    }
}
~~~

This is an illustrative policy, not a production risk model. Real systems must verify the session/token before invoking policy, check the age and source of each signal, handle missing/stale signals, define action baselines, and avoid treating a method list as guaranteed assurance if the verifier has not performed full checks.

### Enforcement after challenge

The PEP must not execute the action simply because a challenge endpoint returned HTTP 200. It must verify a server-side signed/stored grant, matching principal/session/action/resource/transaction, non-expiration/non-consumption, and that authorization still permits the request.

## 18. Adaptive challenge testing matrix

| Test | Expected result |
|---|---|
| Invalid session/token | `DENY`, independent of risk score |
| Confirmed credential compromise | `DENY` or containment per incident policy |
| Baseline assurance higher than current session | `STEP_UP` |
| Low risk but action requires phishing-resistant MFA | Still `STEP_UP` |
| Familiar device but session revoked | `DENY` |
| Single new IP with low-sensitivity action | Do not lock account automatically; apply defined policy |
| Recent recovery and request to change authenticator | `RESTRICT`/`STEP_UP` per recovery policy |
| Unusual high-value transaction | `STEP_UP` and transaction binding |
| Challenge for action A used on action B | Reject |
| Challenge of account A used on account B | Reject |
| Expired or replayed challenge | Reject |
| Two requests consume the same grant concurrently | Only one request succeeds |
| Passkey assertion with wrong origin/RP ID | Reject |
| TOTP requested in place of phishing-resistant baseline | Do not downgrade |
| Push approval without number matching when policy requires it | Reject |
| Stale risk signal or missing timestamp | Lower confidence/drop signal per policy, do not default to low risk |
| Risk service timeout on sensitive action | `RESTRICT`/`STEP_UP`/fail-closed per policy |
| Risk service timeout on low-sensitivity action | Fallback only if baseline and authorization remain valid |
| Low risk score but user lacks resource permission | Authorization denies |
| Transaction amount/beneficiary changed after step-up | Old grant becomes invalid |
| User reports uninitiated push prompt | Ability to deny, contain, and audit |
| Multiple consecutive challenges | Rate limit/cooldown, no push bombing |
| `User-Agent`/IP changes while cryptographic proof is valid | Do not treat proof as invalid solely due to those signals |
| Policy version changes while challenge is pending | Challenge handled per clear version/expiry policy |

Test both the decision and side effects: never execute the action prior to challenge completion, never create new sessions/credentials on failure, and audit logs must record the decision/reason codes without storing secrets.

## 19. Analytical scenarios

### Scenario A: familiar device with anomalous transaction

An signs in from a laptop she has used for months. The session is valid, but An adds a new recipient and initiates a high-value transfer completely different from her history.

**Analysis:** a familiar device is only one signal. A high-impact action and new transaction can require phishing-resistant step-up, transaction binding, and transaction limit checks.

### Scenario B: IP change during business travel

A user signs in from a hotel network in another country. The system relies solely on geolocation and locks the account.

**Analysis:** estimated locations can be wrong due to VPN, roaming, or NAT. Combine multiple signals, evaluate the action, and allow an appropriate challenge; avoid using IP as sole evidence.

### Scenario C: recovery recently completed

A user just recovered their account via a backup process, then immediately attempts to add a passkey and change the recovery email.

**Analysis:** recent recovery increases the risk of persistent takeover. Require additional verification, delay/hold, or review; do not let weak recovery open a direct path to adding authenticators.

### Scenario D: push bombing

An attacker knows the password and sends repeated push approvals. The fatigued user approves a request they did not initiate.

**Analysis:** rate limiting, number matching, context display, deny/report buttons, and push fatigue detection are required. Push approval without clear context should not be a fallback for high-value operations.

### Scenario E: risk engine outage

The risk service times out while a user performs a profile read and a funds transfer.

**Analysis:** fallback policy can differ by action. For low-sensitivity reads, the request can proceed if session, baseline, and authorization are valid; for funds transfers, hold the action or require an approved challenge. Never default all requests to low risk when the service fails.

## 20. Design and operations process

Before releasing adaptive challenges, verify:

1. Which actions/resources have mandatory baseline assurance?
2. Which risk signals have clear source, timestamp, confidence, and TTL?
3. Which signals are cryptographic evidence, server-side state, or merely risk context?
4. Which hard constraints always `DENY` regardless of risk score?
5. With what data and tests were risk bands/thresholds calibrated?
6. Do `ALLOW`/`STEP_UP`/`RESTRICT`/`DENY` decisions include reason codes and policy versions?
7. Do selected challenges satisfy baseline, phishing resistance, and independence?
8. Does fallback have equivalent assurance or does it create a downgrade path?
9. Do step-up grants bind principal/session/client/resource/action/transaction and expiry?
10. Do challenges enforce one-time consumption, replay defense, and concurrency control?
11. How are risk service timeouts/stale signals handled for each action?
12. Are rate limits, cooldowns, push fatigue protections, and recovery abuse controls in place?
13. How are privacy, retention, fairness, false positives, and appeals evaluated?
14. Are dashboards monitoring challenge rate, completion, denial, false positives, and account takeover?
15. Have drills been run for session theft, recovery abuse, push bombing, risk service outage, and transaction mutation?

## 21. Key Takeaways

- **Risk signals support decisions; they do not prove identity.** IP, `User-Agent`, and fingerprints do not replace cryptographic proof.
- **Baseline assurance is mandatory.** Low risk must never lower an action's minimum authentication level.
- **Adaptive challenges choose an appropriate response.** `ALLOW`, `STEP_UP`, `RESTRICT`, and `DENY` must have clear semantics.
- **Select challenges by assurance and phishing resistance.** Do not let weaker fallbacks undermine the primary method.
- **Step-up must bind to the exact principal, session, client, resource, action, and transaction.** Do not use a single global MFA flag across all endpoints.
- **If the transaction changes, the old challenge expires.** Bind a canonical digest/version from server-side data.
- **Risk engines can fail or make mistakes.** Hard constraints, fallback policies, and sensitivity-based fail-open/closed rules are essential.
- **Rate limiting and anti-fatigue protect both the system and users.** Challenges must not become a tool for harassment or account lockouts.
- **Privacy and fairness are operational requirements.** Minimize data, monitor false positives, and provide review workflows.
- **Authentication, risk assessment, and authorization are three separate layers.** Passing a challenge still requires checking permissions on the resource.

Adaptive challenges are effective when they supply the exact missing evidence for a specific action. Combining baseline assurance, sourced risk signals, phishing-resistant challenges, context binding, and separate authorization reduces abuse while maintaining a reasonable experience for legitimate users.
