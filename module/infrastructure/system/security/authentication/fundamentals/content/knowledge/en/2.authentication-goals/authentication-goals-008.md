# Measuring Assurance in Authentication

> **Chapter:** Authentication Goals  
> **Scope:** Security Authentication Fundamentals — evaluating the trustworthiness of identities, authentication evidence, and session context to select appropriate protections.

## Learning Objectives

After this lesson, you can:

1. Explain **authentication assurance** and distinguish it from initial identity proofing, federation assurance, authorization, and risk evaluation.
2. Analyze factors determining assurance: authentication method, cryptographic binding, phishing/replay resistance, authenticator lifecycle, token issuer, and authentication freshness.
3. Use assurance-level models such as IAL, AAL, and FAL to discuss system requirements without turning them into arbitrary scores.
4. Define metrics, denominators, events to log, and monitoring thresholds to assess coverage, policy compliance, operational quality, and user impact.
5. Design a **step-up authentication** decision for sensitive actions while recognizing measurement biases and assurance-downgrade paths via account recovery.

## 1. What Is Assurance and Why Measure It?

In identity security, **assurance** is the justified level of confidence in an identity claim or an authentication event, evaluated within specific conditions, workflows, and controls. When a system receives a claim “I am account A,” one successful login only says **the evidence passed the applied set of checks**. Assurance indicates **how strong those checks are against the attacks under consideration**, and whether the evidence remains suitable for the current action.

For example, two users both log `login_success`, yet:

- The first user used a unique password verified over HTTPS, followed by a newly created session cookie.
- The second user authenticated using a passkey bound to the exact website, with a fresh server-issued challenge and on-device user verification.

Both “logged in successfully”; however, their resistance to phishing, replay, and credential compromise is **not the same**. Conversely, if support workflows allow resetting a passkey using easily guessable information, actual assurance across the account's full lifecycle can be lower than the protection at ordinary login.

**Measuring assurance** serves three primary purposes:

1. **Decision-making:** Is current evidence sufficient to perform this operation, or is re-authentication/step-up needed?
2. **Policy enforcement auditing:** What percentage of sensitive operations are genuinely protected by the right method, at the right time, and with the right bindings?
3. **System improvement:** Detecting weak bypasses, misconfigurations, defense failures, impacts on user access, and trends over time.

Assurance is **not** an absolute probability that the operator is the real-world person, nor a “100% secure” label. Operational observations only provide evidence that the system meets chosen criteria within measurable data.

## 2. What to Measure: Distinguishing Assurance Layers

A system can be trustworthy in one layer yet weak in another. Do not collapse everything into a single “trust score” without defining the question being answered.

| Layer to evaluate | Question | Example evidence / controls | Limitations to remember |
| --- | --- | --- | --- |
| **Identity assurance** | How reliably is the account record linked to the claimed person/organization? | Identity proofing workflows, verification sources, re-verification | A verified person can still have their account hijacked later |
| **Authentication assurance** | How strongly did the current user/request prove control of an authenticator? | WebAuthn, MFA, server-side verification evidence, anti-replay | Valid login does not imply permission for all operations |
| **Federation assurance** | Are authentication results/attributes received from the IdP to the app properly protected? | Issuer, audience, signature checks, token flow, assertion binding | Trusting an IdP does not mean blindly trusting every field in its response |
| **Session assurance / freshness** | Is the authenticated context still appropriate at the time of use? | `auth_time`, TTL, session status, risk signals, step-up policy | An unexpired session may not be fresh enough for large transactions |
| **Authorization** | Does this identity/context have permission to perform the specific action? | Role checks, resource permissions, business policy | This is a separate decision, irreplaceable by an assurance score |

Standards such as **NIST SP 800-63** use assurance level families:

- **IAL (Identity Assurance Level):** assurance in the identity verification process when binding a person to an account.
- **AAL (Authenticator Assurance Level):** assurance derived from the authentication method and process.
- **FAL (Federation Assurance Level):** assurance in mechanisms transmitting and protecting authentication results between federated parties.

Typically levels are tiered numerically (e.g., IAL1–IAL3, AAL1–AAL3, FAL1–FAL3), but **exact criteria depend on the standard version and applicable profile**. A level cannot be self-inferred merely because an app uses “two steps,” JWTs, TLS, or fingerprints. To claim compliance with a level, check **all mandatory requirements of that level**, including registration lifecycle, authenticator management, timeouts, session protection, and recovery, under the chosen standard version.

**Distinguishing example:** An account undergoes strict document checks at opening (high identity assurance) yet logs in daily with a phishable password (low authentication assurance). Tightening account-opening procedures **does not automatically** make daily logins stronger. Likewise, a pseudonymous account signing in with a passkey can still have strong authenticator-control evidence even though the user's legal identity is unverified.

## 3. Five Factor Groups Shaping Authentication Assurance

### 3.1. Quality and independence of evidence

Distinguish **what is verified** from what the user interface displays. A password is a shared secret; TOTP adds proof of possessing another authenticator; a passkey uses a private key to sign a challenge while the server holds only the public key. Entering codes twice from the same source does not necessarily equal independent two-factor MFA.

Minimum questions:

- How was the credential **enrolled and linked** to the right account?
- Are there enough authentication factors per policy? Are the factors genuinely independent?
- Can the secret or private key be copied, relayed, exported, or used outside its intended context?
- Is evidence verified by a trusted component, with policy version and outcome recorded?

Do not assume “biometric login” implies high assurance: sometimes an app only uses a fingerprint to unlock a locally stored key; sometimes biometrics unlock the local app without the server receiving any fresh cryptographic proof. Those two flows yield different assurance measurements.

### 3.2. Resistance to phishing, replay, and login abuse

**Phishing resistance** is the property that evidence cannot be captured or used by an attacker on a spoofed site to log into the real service. Valid WebAuthn/passkeys bind to the **RP ID/origin**, whereas passwords and many OTP types can be relayed by fake sites. Having “MFA enabled” does not prove that the factor is phishing-resistant.

**Replay resistance** means evidence intercepted during one interaction cannot easily be reused in another. A fresh, random, single-use challenge is a core mechanism; additionally, control time windows, context, and duplicate acceptance. For instance, TOTP codes have short lifetimes yet still require guess limits and reuse prevention within the acceptance window.

**Login abuse resistance** refers to defending against password guessing, credential stuffing, password spraying, MFA fatigue, and enumeration. This ensures **safe operational execution of authentication**, which cannot be inferred solely from strong signing algorithms.

### 3.3. Protocol bindings and verification points

Assurance depends on verifying the exact message, counterparty, and context:

- Web applications use **HTTPS/TLS** to protect transport channels and verify the exact endpoint.
- WebAuthn checks challenge, signature, RP ID, origin, and corresponding flags/policies; never trust a bare “device authenticated” response.
- Tokens must be checked for **signature, issuer (`iss`), audience (`aud`), expiration (`exp`), and applicable conditions**. A validly signed JWT issued for another API must not be accepted by the current API.
- For SSO/OIDC, the app must trust the exact IdP, validate anti-forgery flow parameters, and interpret IdP-attested evidence correctly; client-sent claims do not carry the same trust.
- For service authentication, certificates/mTLS or proof of key possession must be verified against trust chains, target identity, expiration, and key governance processes.

A strong method with flawed `aud` checks or missing origin bindings can still result in accepting off-target evidence.

### 3.4. Session freshness and continuity

Ask **“when did authentication last occur?”**, **“which context was that evidence for?”**, and **“what events invalidate trust?”**. A session valid for viewing a personal profile is not necessarily sufficient to change a payout bank account.

Several signals are used in policy:

| Signal | Meaning | Proper usage |
| --- | --- | --- |
| Trusted `auth_time` | Actual user authentication timestamp, if validly provided by issuer/context | Check maximum elapsed time since authentication for sensitive actions |
| `amr` in OIDC | Describes methods used, per IdP conventions | Supports evidence evaluation; **does not** replace policy checks |
| `acr` in OIDC | References authentication class/context declared by IdP | Use only with a mapping/meaning contract and a trusted IdP |
| Session/token expiry | Time window the context remains usable | Set TTL, check revocation, and bound persistence |
| Risk signals | Anomalous IP, new device, authenticator change, unusual behavior | Consider step-up, feature limits, or extra investigation |

**Freshness does not equal strength**: a freshly entered password is not inherently equivalent to a passkey used two minutes ago; a strong passkey from last week is not automatically fresh enough for every transaction. In design, check **both method level and freshness**.

### 3.5. Enrollment, recovery, and revocation

Assurance cannot meaningfully stay high if someone else can attach a new authenticator or recover access through a weak path. Specifically evaluate:

- What verification is required when registering the first passkey, linking a new IdP, or changing recovery phone/email?
- Can users bypass MFA via backup codes, manual support, or reset emails? Are the corresponding requirements acceptable for the account's risk level?
- Are there change alerts, audit logs, waiting periods, or step-up authentication for sensitive modifications?
- After device loss, credential leak, or offboarding, how are active sessions/tokens and authenticators revoked?

**Accurate assurance measurement** must cover **enrollment → authentication → session → account linking/recovery → revocation**, not just a successful login screen.

## 4. Translating Business Needs into Measurable Criteria

A goal like “login must be very secure” lacks testable conditions. Turn it into an **acceptance rule** for a specific action:

> For a high-value `approve_refund` action, allow only if the account has refund-approval permission, has a valid session, recent authentication satisfies phishing-resistant policy, no risk signals exceed thresholds, and it does not go through a prohibited recovery exception.

Each requirement should have four parts:

1. **Scope:** user groups, resources, flows, and expected impact if an account is compromised.
2. **Mandatory conditions:** accepted methods, service bindings, server-side checks, freshness, session status, recovery policy, and business permissions.
3. **Verification data:** trusted events/attributes enabling verification of whether conditions were enforced on every action.
4. **Response when evidence is missing:** deny, require step-up, escalate to support flow, or alert, per policy; never default to “allow” when data is missing.

Illustrative rule example (**5-minute threshold is a business assumption**, not a mandatory universal standard):

```text
function canApproveLargeRefund(request, action, now):
    principal = requireVerifiedLiveSession(request)
    if principal is absent:
        return DENY_UNAUTHENTICATED

    if not isAuthorized(principal, "approve_refund", action.refundId):
        return DENY_NOT_AUTHORIZED

    proof = loadServerVerifiedAuthenticationContext(principal.sessionId)
    if proof is absent or not proof.bindingValid:
        return REQUIRE_STEP_UP

    if not proof.phishingResistant or not proof.userVerificationSatisfied:
        return REQUIRE_STEP_UP

    if now - proof.authenticatedAt > 5 minutes:
        return REQUIRE_STEP_UP

    if recoveryRestrictionActive(principal) or riskTooHigh(request, action):
        return DENY_OR_MANUAL_REVIEW

    recordPolicyDecision(action.id, "refund-high-risk-v2", "ALLOW")
    return ALLOW
```

This is **policy-illustrating pseudocode**. Information like `phishingResistant` and `userVerificationSatisfied` must be **derived from evidence verified on the trusted side**, never read from Booleans arbitrarily attached by client apps. Returning `REQUIRE_STEP_UP` only works when a corresponding re-authentication flow exists; endless step-up loops must be prevented through clear session/transaction design. If the app federates identity via an IdP, use `acr`, `amr`, and `auth_time` only after verifying the token/assertion and claim meanings with the IdP.

## 5. Measuring Assurance with Practical Metrics

Metrics should cover **coverage**, **enforcement quality**, **attack protection**, and **usability**. Every metric needs a time window, measured population, numerator, denominator, deduplication rule, and target thresholds approved by owning teams.

| Metric | Reference formula/definition | What it reflects | Interpretation pitfalls |
| --- | --- | --- | --- |
| **Authenticator enrollment coverage** | In-scope accounts with at least one policy-compliant authenticator / total in-scope accounts | Readiness of intended methods | Being enrolled without using does not mean transactions are protected |
| **Phishing-resistant usage rate** | Login sessions verified as using phishing-resistant methods / total valid in-scope login sessions | Actual usage | Easily skewed if counting every token refresh as a login |
| **Protected sensitive-action rate** | **Allowed** sensitive actions with policy-compliant evidence / total allowed sensitive actions | Control enforcement on impactful actions | Excluding denied actions from denominator only fits when measuring quality of allowed actions; report block rate separately |
| **Policy violation / exception rate** | Actions allowed despite missing mandatory conditions / total allowed in-scope actions | Bypasses or misconfigurations | If exception events aren't logged, the rate looks artificially low |
| **Step-up completion rate** | Successfully completed step-up challenges / initiated step-up challenges | Ability to complete enhanced verification | Separate legitimate users from malicious automation when reliable data exists |
| **Recovery path usage** | Successful recoveries by method / total valid recovery requests as defined | Reliance on fallback channels | Low recovery is not automatically good: users may be getting permanently locked out |
| **Confirmed account takeover rate** | Confirmed compromised accounts / active accounts, often normalized per 10,000 accounts and period | Detected/verified damage | Affected by detection latency and investigation capacity; does not capture all attacks |
| **Authentication friction** | Completion time, retries, abandonment rate by user group/method | UX cost of policy | Reducing friction by dropping protections makes this look better while raising risk |

### Formulas Must Match the Question

Suppose in 7 days there are **10,000 high-value refund approval requests** and the system records:

- **9,200** requests allowed after verifying phishing-resistant evidence meeting the *freshness* condition.
- **300** requests allowed via a weaker exception branch that target policy aims to eliminate.
- **500** requests denied or blocked for failing policy.

Then:

| Question | Calculation | Result |
| --- | --- | --- |
| How many requests actually passed strong checks? | `9,200 / 10,000` | **92.0%** of total requests |
| Among **allowed** actions, how many met target policy? | `9,200 / (9,200 + 300)` | **≈ 96.84%** |
| Among **allowed** actions, how many went through a non-compliant exception? | `300 / 9,500` | **≈ 3.16%** |
| What is the blocked request rate? | `500 / 10,000` | **5.0%** |

This is **hypothetical data**. A 96.84% figure looks high yet still corresponds to **300 sensitive actions allowed over a weak path** during the window—an actionable finding. Conversely, not all 500 blocked requests can be assumed to be attacks: legitimate users might lack devices or hit system errors. Investigate root causes before concluding protection rose or fell.

### Do Not Turn Assurance into Arbitrary Point Addition

A spreadsheet like “HTTPS +10, password +20, MFA +20, token +10 = 60/100 security points” is highly misleading. TLS, credentials, nonce checks, permissions, and recovery are **heterogeneous conditions**. Some are mandatory: missing token signature verification or challenge checks cannot be compensated by extra config flags elsewhere.

Prefer **structured evidence records**:

```yaml
assurance_evidence:
  verified_authenticator: webauthn_passkey
  phishing_resistance: verified
  replay_protection: verified_challenge
  user_verification: verified
  authenticated_at: trusted_server_timestamp
  session: valid_and_not_revoked
  federation_context: not_applicable
  recovery_restriction: none_active
policy_decision:
  policy_id: approve-refund-high-risk-v2
  required_evidence_present: true
  decision: allow
```

This is an **example internal check representation**, not a WebAuthn standard schema or a claim of reaching a specific AAL. Many fields are best modeled with states `verified`, `missing`, `failed`, `unknown`, because **not observed** differs from **verified absent**.

## 6. Collecting Evidence: Logging Events in the Right Place

A great dashboard cannot fix untrustworthy input data. Assurance decisions should rely on **events emitted by the verifier, trusted IdP, or policy enforcement server**.

### Minimum event design

| Field | Purpose | Security notes |
| --- | --- | --- |
| `event_id`, `occurred_at`, `flow_id` | Deduplication, linking steps in one flow | Use random IDs or controlled identifiers |
| `subject_ref` | Aggregate by account/group without exposing user PII | Prefer pseudonyms or access-controlled internal IDs |
| `event_type` | `auth_started`, `auth_verified`, `step_up_required`, `policy_decided`, `recovery_completed`... | Consistent definitions across systems |
| `auth_method`, `verifier_result` | Actual method and verification outcome | Derived server-side; never trust client labels |
| `phishing_resistant`, `user_verified`, `auth_time` | Assess strength and freshness | Record verified result; may allow `unknown` state |
| `policy_id`, `action_type`, `risk_tier`, `decision`, `reason_code` | Trace why an action was allowed, blocked, or stepped up | Attach policy version for comparisons across changes |
| `recovery_path`, `factor_changed`, `session_revoked` | Assess weak paths and post-recovery effects | Store event type only, never recovery codes |

**Never log** plaintext passwords, OTPs, private keys, raw access/refresh tokens, session cookies, reset links, full biometric data, or unnecessary identifying information. Restrict event access, set reasonable retention, and minimize identifying details on dashboards. IP/device signals can help detect abuse but must be handled under appropriate data policies.

An example event sequence:

```text
10:01:00 auth_started       flow=F12 method=passkey
10:01:02 auth_verified      flow=F12 phishing_resistant=true
10:04:10 action_requested   action=A91 type=approve_refund tier=high
10:04:10 policy_decided     action=A91 policy=refund-v2 decision=allow
10:06:20 action_requested   action=A92 type=approve_refund tier=high
10:06:20 step_up_required   action=A92 reason=auth_too_old
10:06:40 auth_verified      flow=F13 method=passkey
10:06:41 policy_decided     action=A92 policy=refund-v2 decision=allow
```

Timestamps here illustrate tracing, not general TTL recommendations. For accurate measurement, each **business action** must have its own ID and final outcome. Counting two `auth_verified` events as two “secure transactions” is wrong: authentications and actions have a many-to-many relationship.

### Policy audit query (illustrative SQL)

Assume events have been aggregated into one **final record per action** on the server:

```sql
SELECT
    COUNT(*) FILTER (WHERE decision = 'allow') AS allowed_actions,
    COUNT(*) FILTER (
        WHERE decision = 'allow' AND required_evidence_present = TRUE
    ) AS compliant_allowed_actions,
    COUNT(*) FILTER (
        WHERE decision = 'allow' AND required_evidence_present IS NOT TRUE
    ) AS noncompliant_allowed_actions
FROM final_action_decisions
WHERE action_type = 'approve_refund'
  AND risk_tier = 'high'
  AND decided_at >= :window_start
  AND decided_at < :window_end
  AND policy_id = 'refund-v2';
```

This example uses `FILTER` syntax supported by some SQL engines; others can use `SUM(CASE WHEN ...)`. Before querying, ensure the table has **one final outcome per `action_id`**, without duplication from log joins. `NULL` is counted as missing evidence in non-compliant counts, preventing dropped data from inflating compliance rates. Add separate metrics for `deny`, `step_up_pending`, system errors, and unknown events.

## 7. Matching Evidence to Risk: Conditional Step-Up

The strongest mechanism is not needed on every screen. A sound policy evaluates **operation impact**, current assurance, and risk signals, then selects suitable additional evidence.

```mermaid
flowchart TD
    A["Action request"] --> B{"Valid session/token?"}
    B -- No --> X["Deny / require login"]
    B -- Yes --> C{"Authorized on resource?"}
    C -- No --> Y["Deny due to missing permission"]
    C -- Yes --> D["Determine risk and assurance policy"]
    D --> E{"Evidence strong and fresh enough?"}
    E -- Yes --> F{"Signals requiring block or review?"}
    E -- No --> G["Require appropriate step-up"]
    G --> H{"Step-up verified?"}
    H -- No --> Z["Deny / cancel operation"]
    H -- Yes --> F
    F -- Yes --> K["Block or route to additional check"]
    F -- No --> L["Allow and log policy decision"]
```

| Scenario | Assurance to consider | How to evaluate enforcement |
| --- | --- | --- |
| Reading a public article | Usually no account required | Avoid turning login into an unnecessary requirement |
| Viewing personal profile details | Valid authenticated session and right-object access permission | Rate of APIs checking session and permissions; cross-account access bugs |
| Changing authenticator or linking new IdP | Strong re-authentication, recovery controls, and notifications | Rate of changes with valid proof; support exception counts |
| Approving large refunds | Phishing-resistant method, fresh evidence, permission checks, and transaction risk | Protected sensitive-action rate and policy violation rate |
| Backend service calling sensitive API | Machine/service identity verified via key-possession proof and narrowly scoped tokens | Rate of requests checking certificate/token/audience/scope; trust-chain failures |

**Note:** A transaction flagged as high risk does not simply need “another OTP.” If an attacker is suspected of controlling the session or running an AiTM attack, the step-up method must also resist that attack class. Blocking and verifying out-of-band may be needed instead of continuing inside the suspected compromised session.

## 8. Verifying Assurance Beyond Dashboards

Numbers reflect only what was logged. To assess whether measurements are trustworthy, add periodic checks:

1. **Threat-driven adversarial testing:** Phishing, OTP relay, challenge replay, expired/wrong-audience token reuse, credential stuffing, MFA fatigue, session hijacking, and recovery bypasses. Test in authorized environments with test data.
2. **Checking actual execution paths:** Do all sensitive APIs share the same policy check, or do endpoints exist that bypass middleware? Are fallback or manual support branches granted overly broad permissions?
3. **Key and credential governance review:** Issuance, storage, rotation/revocation of signing keys, certificates, passkeys, refresh tokens, and service authentication secrets.
4. **Event reconciliation:** Compare verifier logs against business outcome logs, looking for successful actions lacking corresponding authentication evidence; investigate `unknown` values and telemetry gaps.
5. **Impact and UX review:** Confirmed account takeovers, financial losses, and response times; false lockouts, abandonment, failed recoveries, and support load per segment.

Several concepts are easily misused:

- **False acceptance:** the system accepts an invalid subject/evidence. **False rejection:** the system denies a legitimate user or valid evidence. Measuring these directly requires trusted *ground truth* labels or controlled test suites. Ordinary login failure rates **do not equal** false rejection because they include bots and genuine typos.
- **FAR/FRR** in biometric systems describe matcher performance under specific test conditions; they do not substitute for evaluating the entire WebAuthn, login, session, and recovery flow.
- **No observed account takeovers** does not prove zero account takeovers occurred; logging coverage, user reporting, and detection latency all affect outcomes.
- **Blocking more requests** does not automatically prove a stronger system: it could reflect higher attack traffic or policies wrongly blocking legitimate users.

When running A/B comparisons or before/after rollouts, keep event definitions fixed, segment by method/device/risk, account for shifts in attack traffic and policy, and monitor both security and usability. Aggregate KPIs easily mask small but severe branches—for instance, just 0.1% of transactions using weak recovery accounting for most losses.

## 9. Case Study: Company Deploying SSO and Passkeys

A company has three types of visitors to its admin portal: staff, refund managers, and an automated sync service. The company recently deployed passkeys for staff while keeping password + SMS OTP login as a fallback. The admin portal uses OIDC to receive identities from an IdP and access tokens to call internal APIs.

The product team reports: “95% of staff have enrolled passkeys; assurance has reached 95%.” Evaluate this statement.

**Analysis:**

1. **95% is enrollment coverage**; it does not show how many logins or sensitive actions **actually used passkeys**. Users might enroll yet still prefer password + SMS OTP.
2. The IdP supporting passkeys does not allow the client to arbitrarily tag “high AAL.” The app must know **what evidence and guarantees** are received from the IdP, validate tokens/assertions properly, and map them to policy.
3. A valid access token proves authorization to present the token within granted scopes, **not by itself** that the user just authenticated via passkey; trusted authentication context and appropriate freshness are needed.
4. Fallback via SMS OTP and phone-support device replacement can undermine assurance for sensitive actions, especially if attackers can hijack phone numbers or persuade support agents.
5. The automated sync service is a machine principal: measure service token/certificate/key usage with proper audience, scope, TTL, authorization, and revocation; do not apply user passkey metrics.

A strong set of questions for the implementation team to answer:

| Verification question | Required data |
| --- | --- |
| How many sessions genuinely authenticated with passkeys in 30 days? | Authenticator verification events per flow, excluding refresh tokens |
| How many refund approvals were allowed with fresh phishing-resistant proof? | Policy outcomes per `action_id`, method, and trusted `auth_time` |
| How many fallback cases went through weak paths? | Reason codes for exceptions/recovery, reconciled against final action events |
| How many legitimate users could not complete step-up? | Challenge results, durations, abandonment, post-verification support records |
| Could service tokens be wrongly accepted by other APIs? | Wrong-`aud` tests, scope policies, and verifier/API denial events |

**Illustrative technical target proposal:** For high-value refund approvals, target **100% of allowed actions having recorded fresh phishing-resistant evidence**, with every case lacking evidence stepped up or denied. This is a **design target**, not a claim that a 100% dashboard makes the system invulnerable. Alongside it, track legitimate-user completion rates and recovery flow impact to ensure operational viability.

## 10. Assurance Measurement Design Checklist

Before putting a metric on a dashboard or using it to gate transactions, verify:

- **Definition:** Does the metric measure identity, authentication, federation, session, or authorization? Is the unit users, sessions, attempts, or actions?
- **Threat model:** Are we defending against phishing, replay, stuffing, token theft, recovery bypass, or IdP confusion? Does the evidence prevent the right threat?
- **Policy:** What is required per action and what is the re-authentication mechanism? Are freshness, permissions, and session status bound?
- **Source of truth:** Do events come from trusted verifiers/IdPs/backends or from the browser? Are signatures, issuer, audience, challenges, and required attributes verified?
- **Numerator/denominator:** Are exception branches, errors/`unknown`, blocked requests, and retries counted consistently?
- **Lifecycle:** Are account creation, identity linking, adding authenticators, recovery, permission changes, and revocation covered?
- **Operations:** Are both bypasses and false rejections, user abandonment, accessibility, outages, and investigation needs tracked?
- **Measurement data security:** Are secrets, raw tokens, recovery codes, and unnecessary sensitive data kept out of logs?
- **Verification:** Are adversarial tests, action log reconciliations, and periodic policy/standard reviews performed?

### Self-Check Questions

1. Why is the percentage of accounts with MFA enrolled insufficient to infer the percentage of sensitive transactions properly protected?
2. How do IAL, AAL, and FAL answer different questions? Give an example of strong IAL paired with weak daily AuthN.
3. One user just authenticated with a password; another used a passkey 30 minutes ago. When can we conclude which evidence suffices for a transaction?
4. Why can client-sent `auth_time` and `amr` never serve as assurance evidence, even when validly formatted?
5. In a period with 100 allowed actions, 97 have full evidence and 3 used an exception. What is the compliance rate, and what needs investigation before declaring the system secure?
6. If recovery outcomes fail to log or API calls bypass the policy engine, what bias appears on the assurance dashboard?

## Conclusion

**Assurance must be expressed through verified evidence, risk-based policy, and metrics with clear denominators.** One successful login, two authentication factors, a signed token, or passkey enrollment rates are each **only part of the picture**. To measure assurance useful for decisions, a system must examine authentication method, phishing/replay resistance, session freshness, trust-boundary checks, identity linking, revocation, and recovery paths—and reconcile that against **actions actually permitted to execute**. Measurement data is trustworthy only with valid emitters, clear policies, complete exception logging, and independent testing verification.
