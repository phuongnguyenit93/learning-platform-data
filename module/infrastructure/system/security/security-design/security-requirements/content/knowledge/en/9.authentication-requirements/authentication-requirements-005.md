# Multi-factor authentication

## 1. From security goals to MFA requirements

Multi-factor authentication (MFA) is a mechanism requiring users to prove their identity using at least two factors from different categories. Within the **Authentication requirements** chapter, this lesson focuses on translating account-related risks into concrete, measurable, and verifiable MFA requirements.

The goal "the system supports MFA" is insufficient for design or acceptance. It does not specify who must use it, when it is required, which methods are accepted, what happens when a device is lost, and how other sign-in paths are protected.

For example, for an administrative platform capable of exporting customer data:

- **Goal:** limit account takeover leading to data exposure.
- **Threat:** an attacker obtains the password via phishing and signs in from another device.
- **Authentication requirement:** all administrative accounts must complete MFA before being issued a session with administrative privileges.
- **Step-up requirement:** exporting customer data must have a sufficiently strong, recent authentication and matching export permissions.
- **Test criteria:** password alone, a sign-in session that has not completed MFA, or a session past the step-up freshness window must all fail to invoke the data export API.

MFA reduces certain account-takeover risks; effectiveness depends on the method, implementation, and full lifecycle. MFA does not replace authorization, session protection, endpoint malware defense, or post-sign-in behavioral controls.

## 2. Identifying factors and independence accurately

### 2.1. Three factor categories

| Category | What does the user prove? | Examples | Points to verify when specifying |
|---|---|---|---|
| Something the user knows | Knowing a secret | Password, authenticator activation PIN | Where is the secret checked, and how could it be guessed or leaked? |
| Something the user has | Controlling an authentication device or secret | Security key, TOTP app, authenticator private key | Can an attacker copy, sync, or recover this factor? |
| Something the user is | Passing a personal characteristic check | Fingerprint, face in device user verification | How is the result bound to cryptographic authentication evidence? |

Two steps do not automatically make two factors. A password followed by a security question remains two pieces of evidence from "something the user knows." A password followed by a PIN also does not become MFA simply because the UI has two screens.

Biometrics are typically verified locally to unlock usage of a private key; the server receives cryptographic proof and user-verification metadata, not necessarily fingerprint or face templates. Specifications must describe the actual mechanism instead of demanding biometric templates be sent to the server.

### 2.2. One device can satisfy multiple factors

An authenticator can combine possession of a private key with a PIN or biometrics to unlock key usage. Thus, MFA does not always mandate two physical devices or two separate actions.

Conversely, two apps across two screens do not necessarily provide two independent factors. Check whether a single incident compromises both pieces of evidence:

- Password and backup codes stored in the same compromised vault.
- TOTP exposed alongside backups containing the secret key.
- An email inbox receiving verification codes while also permitting password resets and MFA removal.
- A compromised device able to approve sign-in and steal the post-authentication session.

MFA does not demand eliminating every common point of failure, but security requirements must state accepted dependencies and residual risk. IP address, location, browser fingerprint, and device compliance posture are supporting risk signals; do not count them as an independent authentication factor.

## 3. Choosing methods based on threats

| Method | Risk mitigated | Notable limitations | Specification direction |
|---|---|---|---|
| Password plus TOTP | Attacker with only the password cannot sign in | Codes can be phished and relayed while valid; TOTP secret can be copied | Specify time window, attempt limits, replay protection, and secret key protection |
| Password plus SMS OTP | Reduces risk when only password leaks | Risk of SIM swap/number hijacking, code forwarding, and phishing | Permit only for accepted account groups, actions, and risk levels |
| Password plus email code | Adds mailbox control check | Depends on email security and recovery flow; not implicitly a strong possession factor | Explicitly evaluate before recognizing as MFA in a policy |
| Password plus push | Reduces manual code entry | Vulnerable to prompt bombing and accidental approval; not inherently phishing-resistant | Display context, rate-limit prompts, use number matching where appropriate |
| WebAuthn/FIDO2 with security key or passkey | Can bind authentication to valid RP and origin, reducing relay phishing | Assurance depends on user verification, authenticator type, and backup/recovery mechanisms | Verify challenge, RP ID, origin, signature, and user verification per policy |

TOTP is a one-time code generated from a shared secret key and time. WebAuthn is a public-key authentication mechanism; RP (Relying Party) is the service provider relying on the authentication result.

Do not label every MFA method "phishing-resistant." A fake site can harvest a password and TOTP and relay them to the real service. Push with number matching reduces accidental approvals but does not inherently bind to the origin like WebAuthn.

A passkey can satisfy multi-factor requirements when proof of key possession is combined with user verification per policy. The name "passkey" alone is insufficient to conclude compliance. Distinguish:

- **User presence:** the user interacted with the authenticator, such as touching a key.
- **User verification:** the authenticator verified the user via PIN, biometrics, or suitable mechanism.
- **Synced keys:** may be provisioned across devices via ecosystem sync; the risk model must account for that ecosystem's account and recovery.
- **Device-bound keys:** carry different policies regarding copying, replacement, and recovery.

If requirements demand non-exportable keys or managed devices only, specify which evidence and platform capabilities enforce that. Never infer such properties solely from the method name or a client-sent flag.

## 4. Turning risks into mandatory scope

### 4.1. Grouping users and actions

An MFA policy must define at least:

1. **Subjects:** regular users, support operations, administrators, partners.
2. **Resources and actions:** reading personal data, changing sign-in credentials, exporting data, granting permissions.
3. **Enforcement points:** web sign-in, mobile, token issuance API, admin portal, account linking, SSO.
4. **Accepted authentication level:** method, user verification requirement, authentication freshness.
5. **Rejection or step-up conditions:** missing factor, stale session, role change, risk signals.
6. **Exceptions and recovery:** accountable owner, expiration, permitted rights, and audit evidence.

Example policy for a hypothetical application:

| Group or action | Sample requirement | Sample acceptance criteria |
|---|---|---|
| Regular user viewing profile | Allow password; offer MFA enrollment | Do not falsely mark this session as having completed MFA |
| Staff viewing customer data | Mandatory MFA before granting access | Valid password without MFA cannot read data via UI or API |
| Administrator sign-in | Mandatory phishing-resistant method with user verification | TOTP or SMS does not satisfy admin policy |
| Changing authentication factors | Require recent authentication with existing factor or approved recovery flow | Stolen session without reauthentication cannot add a new factor |
| Granting admin roles, bulk data export | Check permissions and fresh step-up authentication | Step-up result cannot be used outside permitted scope |

Values and choices in this lesson are design examples for a hypothetical application, not standard baselines for every system.

Service accounts and automated tasks need suitable machine authentication mechanisms like workload identities or short-lived certificates. Do not force them through human OTP prompts only to create uncontrolled shared exceptions.

### 4.2. Formula for writing a requirement

An MFA requirement can follow this template:

> For **[subject]**, when **[condition or action]**, **[responsible component]** must verify **[specific evidence]**, apply **[thresholds or deadlines]**, and enforce **[failure outcome]**; events must have **[verifiable audit trail]**.

Example:

> For accounts holding an administrative role, the authentication service may only issue a session with administrative privileges after successfully verifying WebAuthn with mandatory user verification. Administrative APIs must reject sessions lacking policy-compliant evidence, record a rejection event, and make no data changes.

This requirement is better than "administrators should use strong MFA" because it identifies subjects, decision points, evidence, outcomes, and how to test.

## 5. Specifying the entire MFA lifecycle

### 5.1. Enrollment and activation

Factor enrollment is a sensitive action. If an attacker can add their own factor using only a stolen session, MFA will subsequently protect the attacker.

Enrollment requirements must clearly state:

- Evidence required to start and complete enrollment.
- Flows for accounts without factors yet and flows for adding a factor when MFA is already active.
- How factors bind to the exact account and enrollment transaction.
- Lifetime of temporary enrollment data and cleanup when abandoned.
- Activation condition: must prove ability to use the factor, not merely save a record.
- Notification to the account owner when adding, replacing, or removing factors.
- Policies on factor limits, backup factors, and safe display names.

For new admin accounts, an authorized provisioning transaction approved by an authority can complete role granting only after a valid factor is enrolled. Do not allow "whoever knows the initial password first claims admin privileges" when the risk model forbids it.

For TOTP, the secret key must be protected at rest and accessed only by components needing verification. You cannot simply hash the key like a password because the server typically needs the key to compute reference codes. Never log keys, QR codes, or enrollment URIs in logs, analytics, or error trackers.

For WebAuthn, the server stores the public key and necessary credential info; the private key resides in the authenticator. If using an attestation policy, define purpose, trust roots, update mechanisms, and impacts on privacy and compatibility.

### 5.2. Challenges and verification

A challenge is a transaction requesting the user to supply authentication evidence. Attributes to specify include:

| Attribute | Requirement to clarify |
|---|---|
| Identifier | Unpredictable server-generated challenge bound to one transaction |
| Binding | Bound to account, sign-in context, and permitted purpose |
| Lifetime | Server determines expiration and checks at verification time |
| Attempt limit | Limited per account, transaction, and appropriate source signals |
| Single-use | Success consumes it at most once, even under concurrent submissions |
| Outcome | Only the authoritative server elevates session authentication level |
| Client-sent data | Never trust flags like `mfaComplete=true` or self-declared method names |

For TOTP, an illustrative configuration uses a 30-second time step accepting only the current step and one adjacent step on each side. This window must reflect risk and tolerated clock skew; widening the window enlarges the set of valid codes.

Replay protection must apply to the accepted factor and time step, not merely a single challenge. If two different challenges receive a valid code for the same factor within the same time step, the server must still block reusing the already-consumed time step. Checking and marking must be atomic across serving nodes.

For WebAuthn, requirements must cover verifying challenge, allowed origin, RP ID, signature, credential-to-account linkage, and the user verification flag when required by policy. Replay state cannot rely solely on signature counters, as counter behavior varies across authenticators. Single-use challenges and transaction binding remain core conditions.

### 5.3. Issuing sessions after MFA

After a correct password, the system may create a pre-authentication transaction. That transaction must not be able to access resources requiring MFA.

A sample flow:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth Service
    participant P as Policy Engine
    participant R as Resource API
    U->>A: Initial sign-in evidence
    A->>P: Determine account policy
    P-->>A: Mandatory methods and authentication level
    A-->>U: Pending-MFA transaction, restricted privileges
    U->>A: Next factor evidence
    A->>A: Verify, consume challenge, record evidence
    A-->>U: Policy-compliant session
    U->>R: Access request
    R->>R: Verify permissions, authentication level, freshness
    R-->>U: Allowed or denied result
```

Specify clearly how pre-authentication session IDs are rotated or invalidated upon success, how session fixation is prevented, and how temporary tokens are scoped. Do not issue a full-privilege access token and merely hide functions behind an OTP modal.

Evidence within a session or token should reflect policy-meaningful attributes, such as verified method, authentication timestamp, and server-evaluated assurance level. An account's list of enrolled methods does not prove the current session used them.

### 5.4. Step-up authentication and freshness

Step-up authentication requires elevating authentication level or reauthenticating when the current session is insufficient for an action.

Policy example: adding an administrator requires a phishing-resistant method with user verification, authenticated no more than 5 minutes prior. Distinguish the qualifying authentication timestamp from:

- When a refresh token was exchanged.
- When the user opened the page.
- When the user clicked the button.
- When a password was checked if the operation requires stronger evidence.

Refreshing a token must not update the MFA completion timestamp. "Remember this device" must also not bypass recent-authentication requirements for sensitive actions.

If step-up results confirm a specific transaction, bind them to user, session, action type, and relevant transaction data; re-check permissions at execution time. Authenticating a user does not prove they consented to every transaction. Obtaining specific transaction confirmation also requires accurately displaying details and preventing tampering between confirmation and execution.

### 5.5. Lost factors, recovery, and replacement

Recovery is an authentication path with impact equal to or greater than sign-in. Strong primary policies lose effectiveness if support can disable MFA using only public information.

Specify:

1. Which evidence suffices to initiate and complete recovery.
2. What privilege level is granted while awaiting recovery.
3. Roles of support staff and when additional approval is required.
4. Waiting periods for high-risk changes and conditions for emergency handling.
5. How lost factors, sessions, refresh tokens, and device trust states are revoked.
6. Independent notification channels where appropriate, plus actions if the user did not initiate the request.
7. Decision audit logs and evidence retention periods per data policy.

Recovery codes need strong randomness, display only under permitted conditions, appropriate verifier storage such as hashing, and single-use consumption. Checking and consumption must be atomic. Issuing a new batch must invalidate the old batch per policy.

A recovery code does not automatically become MFA. If accepted to bypass standard factor requirements, it represents a recovery flow with distinct assurance and privileges that must be evaluated.

Never use security questions based on easily discoverable facts as the sole means to disable MFA. Never allow support exceptions to last indefinitely or exist only in external notes.

## 6. Sample acceptance-ready requirement set

The set below applies to a hypothetical application with internal users and administrators. Illustrative thresholds must be agreed upon by product, security, and operations before becoming actual commitments.

| ID | Requirement | Verification criteria |
|---|---|---|
| MFA-01 | Admin accounts must use a phishing-resistant method with user verification before receiving an admin session | Correct password plus TOTP or WebAuthn lacking user verification fails to create an admin session |
| MFA-02 | All protected APIs must enforce authentication level server-side | Direct API calls using pre-auth tokens are rejected and alter no data |
| MFA-03 | Adding or removing factors requires authentication via an existing policy-compliant factor within 5 minutes, excluding dedicated recovery flows | A 6-minute-old session or password-only session cannot alter factors |
| MFA-04 | Sign-in challenges expire after 120 seconds, are single-use, and bind to account and transaction | Submissions at or past expiration are rejected; account A's challenge fails for B |
| MFA-05 | OTP transactions allow at most 5 failures before closing; total OTP failures per account do not exceed 10 in a 15-minute sliding window | Creating new transactions or switching IPs does not reset the account counter; valid codes fail on closed transactions |
| MFA-06 | For TOTP, an accepted time step for a factor cannot be reused; verification and consumption must be atomic | Two concurrent requests submitting the same code/step succeed at most once, even across different nodes |
| MFA-07 | Adding admins and bulk data exports require strong authentication no older than 5 minutes and valid operation permissions | Refresh tokens do not extend freshness; exceeding the threshold requires step-up before execution |
| MFA-08 | Recovery does not directly create an admin session; approval workflow and factor re-enrollment must complete before regaining rights | A standalone password reset email cannot restore admin privileges |
| MFA-09 | Factor add, remove, replace, and recovery events must be logged and trigger notifications within 60 seconds under normal operations | Compare transaction timestamp to notification-service receipt; monitor queues and alert on delay |
| MFA-10 | If the verification service is unavailable, MFA-required actions must be denied with no bypass fallback | Simulating timeout or challenge store loss creates no compliant session |
| MFA-11 | Revoking a factor due to suspected compromise must invalidate sessions, tokens, and trust states within scope in 60 seconds | Tokens created before revocation fail to call protected APIs after the propagation deadline |
| MFA-12 | Logs and telemetry must not contain OTPs, TOTP keys, recovery codes, private keys, or access tokens | Inspect success, failure, and exception branches for absence of test secret values |

MFA-04 defines transaction lifetime, while TOTP codes follow their own time step. Both conditions must hold; an unexpired challenge does not make an expired TOTP code valid again.

MFA-05 is an illustrative threshold for OTPs, not a universal retry policy for every authenticator type. Upon reaching the limit, clearly specify state, response, and how retry rights are restored. Prevent attackers knowing only a username from permanently locking users out; combine backoff timers, alerts, and controlled recovery paths.

MFA-11 demands an appropriate enforcement mechanism. Long-lived self-contained tokens without revocation checks will not meet this deadline. Architecture must support session checks, security versions, revocation lists, or sufficiently short lifetimes with related controls.

## 7. Linking requirements to risks, architecture, and testing

### 7.1. Traceability matrix

| Risk | Related requirements | Enforcement components | Representative tests |
|---|---|---|---|
| R-01: Attacker holds admin password | MFA-01, MFA-02 | Auth service, admin API | Do not grant admin rights with password alone or weaker methods |
| R-02: Code reused or submitted concurrently | MFA-04, MFA-06 | Challenge store, verifier | Replay after success; concurrent submission across multiple nodes |
| R-03: Hijacked session adds new factor | MFA-03, MFA-07 | Factor management, policy engine | Stale sessions cannot alter factors or elevate privileges |
| R-04: Support tricked into disabling MFA | MFA-08, MFA-09 | Recovery, approval system | Missing evidence or missing approval fails to restore privileges |
| R-05: Service failure causes MFA bypass | MFA-10 | Auth service, resource API | Timeouts, lost challenge state, dependency failures |
| R-06: Compromised factor leaves old sessions alive | MFA-11 | Session store, token issuer and verifier | Verify revocation enforcement across all serving nodes |
| R-07: Secrets leak into observability systems | MFA-12 | Logging, tracing, error handling | Inspect payloads, exceptions, and telemetry using test secrets |

The matrix highlights which requirement addresses which threat and what evidence confirms acceptance. If a risk lacks controls or a requirement lacks an enforcement point, clarify before implementation.

### 7.2. SSO and distributed systems

When using an Identity Provider (IdP), the application can rely on authentication evidence from the IdP, yet remains responsible for its own access decisions.

Integration specifications must answer:

- What information does the IdP emit regarding method, authentication level, and authentication time?
- Which issuers, audiences, signatures, and mapping rules does the application trust?
- Which values actually prove phishing resistance and user verification per integration contract?
- How does the application request reauthentication or step-up at the IdP?
- If the IdP omits required evidence, does the application deny or enter which fallback flow?
- How are role changes, session revocations, and factor changes propagated?

In OIDC, claims like `amr`, `acr`, and `auth_time` can inform decisions, but concrete values must be interpreted per contract with the IdP. Do not assume all IdPs use them identically. One successful SSO sign-in also does not automatically prove MFA was just performed.

Local sign-in paths, emergency accounts, and legacy token APIs must appear in requirement scope. Enforcing MFA only on SSO while leaving a direct password flow granting the same permissions allows policy bypass.

Emergency accounts need dedicated controls: least privilege needed, credential custody, monitoring, time-limited usage, and post-incident review. Never make them a permanent bypass.

## 8. Illustrating server-side decision logic

The pseudocode below illustrates check ordering for an action needing step-up. It does not represent a complete authentication protocol.

```text
function executeSensitiveAction(request):
    session = validateSession(request.sessionToken)
    if session is absent or session.isRevoked:
        return authenticationRequired()

    action = resolveActionFromServerRoute(request.route)
    resource = loadTargetResource(request)

    if not authorization.allows(session.subject, action, resource):
        return accessDenied()

    policy = policies.forAction(session.subject, action, resource)
    evidence = trustedEvidenceFor(session)

    if not evidence.satisfies(policy.requiredProperties):
        return stepUpRequired(policy.allowedMethods)

    if serverNow() >= evidence.verifiedAt + policy.maxAge:
        return stepUpRequired(policy.allowedMethods)

    if policy.requiresTransactionConfirmation:
        confirmation = loadServerSideConfirmation(request.confirmationId)
        if not confirmation.matches(
            session.subject,
            session.id,
            action,
            canonicalTransactionData(request)
        ):
            return transactionConfirmationRequired()

        # Expiry checks, single-use consumption, and action recording
        # must use appropriate transaction/idempotency mechanisms.
        return executeWithAtomicConfirmationConsumption(
            confirmation, action, resource, request
        )

    return executeWithCurrentAuthorization(action, resource, request)
```

Key takeaways:

- Decisions rely on server-verified evidence; clients never self-declare authentication level.
- Authorization and MFA are two conditions that must both be satisfied.
- Expiration boundaries must have clear comparison rules; this example treats exact expiration time as invalid.
- Sensitive operations require checking current state at execution time, avoiding decoupling confirmation from business effect.
- Confirmation consumption must coordinate with execution to prevent reuse; when calling external systems, design idempotency and error handling accordingly.

For multi-API systems, policies should be managed consistently and tested at enforcement points. Checking only in the UI or only at one gateway while resources remain reachable via another path is insufficient.

## 9. Designing tests along attack paths

### 9.1. Functional and abuse test cases

| Scenario | Test action | Expected result |
|---|---|---|
| Valid flow | Authorized account uses valid method and challenge | Issues right auth level, records accurate timestamp, permits matching resource |
| Incomplete MFA | Call sensitive API with pre-auth token | Denied with zero business side effects |
| Insufficient method | Use TOTP for account accepting only phishing-resistant methods | Session not elevated to required level |
| Wrong challenge context | Submit evidence from another account or transaction | Denied even if code/signature was valid in original context |
| Expiration | Submit right before, exactly at, and right after expiration | Matches specified boundary rules |
| Replay | Resubmit previously succeeded evidence | Does not create a second successful authentication or transaction |
| Concurrency | Send multiple requests with the same code across nodes | Only one valid consumption occurs |
| Exceeding attempt limits | Create new challenges, switch IPs, submit wrong codes | Does not bypass per-account and per-transaction limits |
| Spoofed attributes | Tamper with MFA flags, method, or timestamp in client data | Server rejects self-declared attributes |
| Token refresh | Exchange token after MFA freshness expired | Still requires step-up for actions needing recent auth |
| Factor change | Use stale session or password-only session | Cannot add/remove factors without required evidence |
| Recovery | Reset password then immediately seek admin privileges | Follows recovery policy; does not automatically waive MFA |
| Dependency failure | Time out verification service or state store | Controlled denial; never bypasses authentication |
| Alternate sign-in paths | Test mobile, legacy endpoints, SSO, and direct sign-in | Equivalent requirements enforced for equivalent privileges |

For WebAuthn, add cases for unlisted origins, wrong RP IDs, mismatched challenges, bad signatures, credentials not owned by the account, and missing user verification. For push, test prompt bombing, expired prompts, wrong number matching, and user-initiated denial.

### 9.2. Acceptance evidence

A single HTTP response is insufficient to conclude policy enforcement. For example, an API might return an error after already committing a change. Evidence should include:

- Protocol responses and pre/post session state.
- Business data proving denied actions produced no side effects.
- Challenge or transaction-confirmation consumption records.
- Audit events with matching correlation IDs.
- Results across distinct nodes when requirements involve atomicity or revocation.
- Server timestamps used for expiration and attempt-window checks.

Use test accounts and synthetic secrets for verification; never include production OTPs or keys in test reports.

## 10. Logging, operations, and usability

### 10.1. Logging sufficient for investigation

MFA events should include event type, server timestamp, internal user ID, factor type, outcome, internal reason code, correlation ID, and device/network source context consistent with data policy.

Example events:

```text
mfa.challenge.created
mfa.verification.succeeded
mfa.verification.failed
mfa.rate_limit.applied
mfa.factor.enrolled
mfa.factor.revoked
mfa.recovery.requested
mfa.recovery.approved
mfa.step_up.denied
```

Never log OTP contents, TOTP keys, recovery codes, private keys, or bearer tokens. Correlation IDs should not be secret values usable to resume sign-in. Logs also need access control, integrity protection, and retention limits.

User-facing error messages must be clear enough for remediation without unnecessarily disclosing account existence, factor configurations, or internal state. Detailed reason codes can reside in controlled audit channels.

### 10.2. Well-defined metrics

A metric is only useful with explicit numerator, denominator, and measurement window.

| Metric | Sample definition | Meaning |
|---|---|---|
| Mandatory MFA coverage | Active required-group accounts with valid factor / total active required-group accounts | Detects missing enrollment; does not itself prove runtime enforcement |
| Compliant session rate | Scoped privileged sessions with policy-compliant evidence / total scoped privileged sessions | Tracks control effectiveness; illustrative target 100% |
| Completion rate | Valid completed MFA transactions / valid initiated MFA transactions in period | Evaluates user friction; must separate attack traffic |
| Verification latency | p95 from server receiving verification request to returning result | Evaluates performance; excludes user interaction time |
| Valid exception rate | Exceptions with owner and unexpired / total active exceptions | Controls exceptions and operational debt |
| Revocation propagation time | From accepting revocation command to relevant checkpoints rejecting old evidence | Confirms real-world revocation targets |

An example performance goal is server-side verification p95 under 500 ms at 100 requests/second on pre-defined infrastructure and dependencies. Without stating load, environment, and measurement scope, "MFA must be fast" is difficult to verify.

### 10.3. Availability and accessibility

Operational requirements must address OTP/push provider outages, TOTP clock drift, broken devices, users without phones, and users needing assistive technology.

Systems may support multiple policy-compliant authenticators, backup factor enrollment, and keyboard-accessible UIs. When infrastructure fails, provide clear status and support paths. Never silently downgrade authentication levels just to hit sign-in success metrics.

If offering "remember this device," define duration, protection of the remembered secret, scope of waived challenges, revocation triggers, and actions that still mandate step-up. A stolen remember-device cookie is a risk to model, not absolute proof the right device is in use.

## 11. Specifications prone to misinterpretation

| Insufficient phrasing | Why hard to implement or accept | More concrete phrasing |
|---|---|---|
| "System must have MFA" | Unclear who, when, where | State account groups, actions, methods, and enforcement points |
| "All sign-ins are secure" | Lacks properties or measurable thresholds | Specify auth levels, session protection, and rejection criteria |
| "OTPs expire fast" | Lacks time bounds and boundary rules | Specify challenge lifetime, code window, and comparison points |
| "MFA enabled means account safe" | Ignores actual per-session method and recovery paths | Verify session evidence, factor change flows, and recovery |
| "MFA checked on frontend" | APIs can be called directly | Server validates before granting rights and executing actions |
| "Support can disable MFA as needed" | Lacks conditions, duration, or audit trail | Specify evidence, approval, permission limits, revocation, and audit |
| "Two devices equal two factors" | Fails to prove two factor categories or independence | Describe evidence types, checks, and common failure points |
| "Skip during service outage" | Failures become policy-bypass paths | Controlled denial and managed emergency procedures |

## 12. Applied exercise

An admin portal currently uses passwords and TOTP. It allows 30-day device remembering, email password resets, and support-assisted TOTP removal. The data export endpoint checks the admin role without inspecting session authentication evidence.

Create an improved specification with these deliverables:

1. Identify at least four attack paths, including password compromise, session theft, recovery abuse, and code replay.
2. Write uniquely identified requirements for admin sign-in, data export, factor replacement, session revocation, and recovery support.
3. State where each requirement is enforced in the architecture.
4. Select measurable thresholds for freshness, attempt limits, and revocation time; explain their relation to risk.
5. Write at least one valid case, one direct-API bypass case, and one concurrency case.
6. Link each requirement to risks and acceptance evidence.

One analysis direction is considering phishing-resistant methods for administrative rights, enforcing step-up for data export, limiting device-remembering effects, and bringing recovery under the same assurance model. However, do not merely swap TOTP for another technology: if the export endpoint still trusts under-authenticated tokens or support can still bypass all controls, security requirements remain unfulfilled.
