# MFA Fatigue: Multi-Factor Authentication Fatigue and Controls in IAM Identity Lifecycle

## 1. What is MFA fatigue?

**MFA fatigue** (fatigue from multi-factor authentication prompts), also called **push fatigue** or **MFA push bombing**, is a situation where a user repeatedly receives multi-factor authentication requests—commonly as push notifications—to the point of risking **approving a request they did not initiate**. Threat actors can exploit exhaustion, confusion, distraction, or support-desk impersonation to get the user to accept.

For example, An is working normally while their phone repeatedly displays "Approve sign-in?" notifications. An did not start any new login session. If An taps **Approve** just to stop the notifications, the actor attempting to log in can bypass the additional authentication step if the application and IdP accept that action.

This does not mean **MFA is useless**. MFA generally reduces risk when passwords are exposed, yet **not every MFA method is phishing-resistant or immune to user manipulation to approve**. A push flow asking only to tap "Yes/No" carries a different risk surface than FIDO2/WebAuthn cryptographically binding evidence to the genuine website.

In **Identity and Access Management (IAM)**, MFA fatigue falls under the responsibility of **authentication design, authenticator management, monitoring, and the Joiner–Mover–Leaver lifecycle**. It cannot be solved merely by reminding users to be careful; systems must restrict abuse and detect anomalous behavior.

### Learning objectives

After this lesson, learners should understand:

1. How MFA fatigue differs from a legitimate MFA prompt and from other forms of phishing.
2. Why push approval is not considered a phishing-resistant mechanism simply because two factors exist.
3. How to apply number matching, request rate limiting, session controls, risk evaluation, and appropriate WebAuthn/passkeys.
4. How to respond when floods of unexpected MFA prompts or a suspicious approval occur.
5. How to connect **HRIS, IdP, SSO, RBAC/ABAC, provisioning/SCIM, auditing**, and service accounts to limit residual access.

## 2. Normal push MFA flow and the exploited weakness

Normally, a user enters credentials or starts authentication at an application; the **IdP** demands an additional factor; the authenticator on the phone displays a prompt; the user reviews and approves; the IdP proceeds to create a session or complete **Single Sign-On (SSO)**.

~~~mermaid
sequenceDiagram
    participant U as User
    participant App as Application
    participant IdP as IdP / MFA verifier
    participant Phone as Phone Authenticator
    U->>App: Start login
    App->>IdP: Redirect to authentication workflow
    IdP->>IdP: Check identity, policy, and risk
    IdP->>Phone: Send prompt to verify ongoing session
    Phone-->>U: Display context and challenge
    U->>Phone: Inspect request, approve only if self-initiated
    Phone->>IdP: Valid MFA response
    IdP->>IdP: Verify session, challenge, and policy
    IdP-->>App: Authentication result / assertion
    App->>App: Check session and resource permissions
~~~

In MFA fatigue, the identity owner receives requests **they did not initiate**. This can indicate someone else already knows the password or is attempting to use an authentication path capable of triggering pushes. The attack behavior typically exploits **the human element** rather than breaking the cryptography of OTPs or private keys.

Conceptual risk chain:

~~~mermaid
flowchart TD
    A["An authentication path is abused<br/>e.g. exposed credentials"] --> B["User receives unexpected MFA pushes"]
    B --> C{"Does user recognize this is not their request?"}
    C -->|"Yes"| D["Deny, report, keep account safe"]
    C -->|"No / manipulated"| E["May approve accidentally"]
    E --> F["IdP may complete auth for the requesting session"]
    F --> G["Application creates session / token"]
    G --> H["Resources impacted per effective permissions"]
    D --> I["IAM/SOC team investigates and throttles ongoing attempts"]
~~~

**Evidence that a request was approved does not mean every session across the enterprise was compromised.** One must check which session completed, which tokens were issued, which apps were used, and whether unauthorized actions occurred. Conversely, a denied prompt does not prove the account is safe either: someone else may still hold the first factor.

## 3. How does MFA fatigue differ from other authentication risks?

| Concept | Nature | Key difference |
|---|---|---|
| **MFA fatigue / push bombing** | Abusing repeated auth prompts to cause exhaustion or accidental approval | Focuses on unexpected MFA prompts and user behavior |
| **Password phishing** | Tricking users into entering passwords on fake pages | Can be the source exposing the first factor prior to MFA fatigue |
| **Adversary-in-the-middle phishing** | Intermediary relays login flow and steals sessions when possible | Can succeed even when users complete non-phishing-resistant MFA |
| **Credential stuffing** | Testing credentials leaked from other services | Can trigger push prompts, though not all stuffing causes MFA fatigue |
| **Password spraying** | Testing a few common passwords across many accounts | Does not require knowing each user's unique password upfront |
| **OTP phishing** | Tricking/relaying OTP codes | Does not necessarily rely on continuous push alerts |
| **Misconfiguration-induced push fatigue** | Legitimate apps, devices, or workflows generate excessive requests | Not automatically an attack; still requires root-cause verification |

**MFA fatigue is an investigative signal, not automatic proof of account compromise.** Monitoring systems should combine telemetry and context rather than treating every push denial as a security incident.

## 4. Why might users approve a wrong push?

MFA fatigue emerges when UI and workflows force **recipients to guess whether a prompt is legitimate**, while attackers apply pressure. Common contributing factors include:

- **Identical prompts without clear origin:** Showing only Approve/Deny buttons without describing the app and request.
- **High frequency:** Rapid consecutive alerts causing users to react reflexively to stop the annoyance.
- **Sensitive timing:** Prompts arriving at night, during meetings, or during urgent work.
- **Reflexive approval habits:** Routinely tapping Approve on pushes without matching against a user-initiated action.
- **Impersonating helpdesk or management:** Persuading users they must approve to "test the system" or "fix an error."
- **Support-process gaps:** Helpdesk can be manipulated into resetting MFA or adding authenticators for the wrong principal.
- **Lack of easy reporting mechanisms:** Users do not know how to mark "Not me" or contact security teams.

These factors belong to **product design and operational controls**, not solely individual responsibility. Reducing noise, improving context, adopting phishing-resistant mechanisms, and standardizing incident handling work better than merely telling people "don't misclick."

### Behavioral principles for users

When seeing an MFA push you did not start, **never approve just to make the notification stop**. Deny or use the report-suspicious button if present, then notify via internal security/support channels **known to be trustworthy**. Never call back phone numbers or open links supplied by strangers in unexpected messages or calls.

## 5. MFA does not equate to phishing resistance

MFA requires evidence from **multiple appropriate authentication factors**. Yet phishing resistance depends on **the method, protocol, and verifier checks**, not merely the number of screens or phone taps.

| Method | Usable as MFA? | Phishing-resistant by protocol design? | Notes |
|---|---|---|---|
| Password + Approve/Deny push | Yes, depending on config | **Not inherently** | Vulnerable to push-fatigue manipulation |
| Password + TOTP | Yes | **No** | Codes can be relayed in real time |
| Password + SMS OTP | Yes under some policies | **No** | Subject to porting, SIM swap, phishing, and network dependency |
| Push with number matching | Yes, depending on deployment | **Not inherently** | Increases session linkage, reduces reflexive confirmations |
| FIDO2/WebAuthn security key | Can be possession or multi-factor auth depending on UV | **Yes**, when RP ID/origin/challenge verified properly | Does not rely on shared codes entered by users on fake sites |
| WebAuthn passkey | Can satisfy MFA per UV attributes and policy | **Yes**, when RP verifies properly | Distinguish synced passkeys vs. device-bound keys when policy needs |

**User verification (UV)**, such as a local PIN or biometric unlocking the authenticator, must be checked via protocol signals if required by policy. **User presence (UP)** does not mean UV. A passkey must not default to being reported as "high-assurance MFA satisfied" solely because of its name.

Using phishing-resistant authentication reduces reliance on users distinguishing genuine vs. fake prompts, yet **does not replace session controls, device security, authorization, or token revocation capability**.

## 6. Number matching: benefits and limits

**Number matching** requires users to match or enter a code/number shown in the active login session into the MFA app, rather than just tapping Approve. The aim is to build a **clearer link between the user and the ongoing request**, reducing reflexive approvals.

Illustrative example:

1. An actively opens the corporate login page.
2. The IdP displays the number **48** in An's login context.
3. The MFA app on the device prompts An to type or pick the matching number.
4. An completes it only if genuinely signing in and recognizing the same context.

**Number 48 is strictly a hypothetical value**, not an authentication secret or mandatory configuration.

Number matching can reduce the impact of users repeatedly tapping approve, yet **does not automatically turn push MFA into phishing-resistant authentication**. If a user is lured into a fake login flow, persuaded to read or enter a number requested by a third party, or the site itself is proxied in real time, number matching can still be abused. Context checks, anti-social-engineering measures, request limits, and preferring WebAuthn where high security is required must work together.

### Displaying login context

The MFA app can show app name, browser, device type, timestamp, and approximate location. These are **supporting signals**, not independent proof of validity: location can be skewed by VPNs, cellular networks, or routing; app names must come from trusted sources and be presented without misleading users.

## 7. Controls at the IdP and MFA verifier

The goal is to prevent anyone holding preliminary login credentials from **generating unlimited push prompts** to an employee.

| Control | Purpose | Application notes |
|---|---|---|
| **Rate limiting by account, client, source, and context** | Curb excessive push repetition | Combine signals to avoid attackers accidentally locking out users |
| **Retry cap per challenge** | Prevent one session from emitting infinite prompts | Bind requests to transactions with short TTLs |
| **Policy-based cooldown/throttle** | Stop continuous push bursts | Include controlled support exceptions without arbitrary bypasses |
| **Deny overtly risky requests** | Avoid sending pushes for blatantly anomalous auth attempts | Use risk engine and signal reliability |
| **Number matching** | Reduce accidental approvals on plain Approve | Never claim absolute phishing resistance |
| **Context-rich approval** | Help users recognize self-initiated requests | Context must be accurate and free of spoofed content |
| **"Not me" / "Report suspicious" button** | Easily route incident signals to IdP/SOC | Must have monitoring and response workflows, not just UI |
| **Phishing-resistant MFA** | Reduce reliance on push approvals | Properly implemented and verified WebAuthn/passkeys |
| **Privilege-tiered policies** | Protect admin/sensitive accounts and actions | Stricter requirements for privileged roles and step-up |
| **Correlation ID monitoring** | Spot repeated anomalies tied to the same identity | Never log OTPs, tokens, seeds, or secrets |

**Preventive** controls should pair with **detection** and **response**. For instance, setting push limits while still letting the helpdesk add new authenticators without thorough verification leaves a weak bypass path.

### Caution with auto-lock

Permanently locking an account immediately after a few denied pushes can create **denial of service** risks intentionally triggered by attackers. Suitable approaches typically combine blocking/throttling suspicious requests, alerting, protecting transactions, and controlled recovery workflows. Lock and unlock policies must balance security with business continuity.

## 8. Designing authentication challenges properly

On the IdP and MFA app side, a challenge requires a governed lifecycle:

1. Bind to the **exact account, client, transaction, device, and login context**.
2. Have an **expiration time** and explicit states: pending, approved, denied, expired, or cancelled.
3. Prevent an old approval response from being reused for a new transaction (**anti-replay**).
4. Accept results only from authenticators **validly bound** to the identity.
5. Once the user taps Deny/Report, block that challenge from completing and assess restricting new requests.
6. Distinguish technical retries of the same transaction from independent login requests; avoid firing extra pushes simply due to app timeouts.
7. Keep a decision trail for incident reconciliation **without storing OTP codes or real tokens**.

Sample state model:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Pending: Controlled challenge sent
    Pending --> Approved: Valid confirmation
    Pending --> Denied: Denied or reported
    Pending --> Expired: Timed out
    Pending --> Cancelled: Session cancelled / high risk
    Approved --> Consumed: Verifier confirmed once
    Denied --> [*]
    Expired --> [*]
    Cancelled --> [*]
    Consumed --> [*]
~~~

The diagram is conceptual only; exact states depend on the vendor. An **Approved** response is not final if the account was locked, the transaction expired, or new risk compels the verifier to deny.

## 9. Phishing-resistant authentication: FIDO2, WebAuthn, and passkeys

**WebAuthn** uses asymmetric cryptographic keys linked to a **relying party (RP)**. The authenticator uses a private key to sign a challenge; the RP verifies the stored public key, challenge, origin/RP ID, and other protocol conditions. A fake website at a different origin cannot generate a valid signature for the real RP when binding and verification are performed properly.

This is a major shift from push "Approve": users do not decide an ambiguous login prompt by reflex; cryptographic mechanisms **bind the authentication outcome to the legitimate RP**.

### Passkeys are not a single deployment type

- **Device-bound authenticators** keep private keys tied to a specific device/token, suiting certain strict key-control requirements.
- **Synced passkeys** can sync across a vendor's ecosystem for availability and convenience.
- Policies must assess **key protection, syncing, user verification, device management, recovery, and attestation if genuinely required**.

When migrating from push MFA to passkeys/WebAuthn, inspect **fallback flows**. If users can still click "Use another method" to log into admin consoles with weaker methods uncontrolled, phishing-resistant policy can be undermined in practice.

## 10. Often-missed bypass paths

Deploying push protection at the IdP is insufficient if other authentication paths remain:

| Entry path | Risk | Controls to consider |
|---|---|---|
| **Local app logins** | Bypasses central IdP/MFA | Disable unnecessary fallbacks or enforce equivalent protection |
| **MFA recovery and resets** | Adding a new authenticator via weak verification | Identity proofing, step-up, approvals, and auditing |
| **Existing SSO sessions** | After blocking pushes, old sessions may remain usable | Session management, logout, and token revocation as supported |
| **Trusted devices/apps** | May skip MFA under stale policies | Review device conditions and trust lifetimes |
| **Separate privileged accounts** | MFA weaker than regular accounts | Dedicated protection, phishing-resistant methods, logging |
| **API keys / PATs / CLI tokens** | Bypass push MFA screens | Inventory, scope limits, revocation, and reconciliation |
| **Break-glass accounts** | Emergency paths can be abused | Privileges, usage conditions, monitoring, separate audits |

**MFA is an authentication control, not a substitute for authorization.** Even when a session authenticates successfully, apps must enforce **RBAC/ABAC** by role, attributes, resource, action, and tenant boundaries.

## 11. MFA fatigue in the Joiner lifecycle

**Joiner** is the stage of verifying the principal, creating accounts, and **enrolling/binding authenticators**. Many MFA fatigue incidents can be reduced via upfront design.

Reference workflow:

1. **HRIS or sponsor source** confirms employee/contractor, status, and start date; IAM reliably links person–employment–identity.
2. Create account on IdP without early activation before policy permits.
3. Pick authenticators matching job risk: prioritize phishing-resistant MFA where needed; if using push, enforce number matching and rate limiting.
4. **Binding** the authenticator must require proving the right principal and completing a challenge; never merely log "invite sent" and mark done.
5. Train users to distinguish self-initiated pushes from unexpected requests; provide report buttons/channels.
6. Set up secure **recovery options** so losing a device does not create pressure to use weak paths, while avoiding policy bypasses.
7. Verify IdP, SSO, and mandatory apps enforce MFA properly; reconcile accounts and initial grants via SCIM/APIs.
8. Save completion evidence per gate: account ready, authenticator bound, policy applied, and first use/activation if required by process.

For example, a new hire who has not activated an MFA device may sit in **technical account ready, pending enrollment**; never grant sensitive data access before mandatory security conditions are met merely to mark Joiner completed.

## 12. MFA fatigue in the Mover lifecycle

**Mover** changes department, position, organization, project, or privilege tier. This can alter the required **authentication assurance level**:

| Mover event | Control question | Action |
|---|---|---|
| Regular employee to cloud admin | Does the current authenticator meet privileged policy? | Enroll WebAuthn/security key or approved method before granting roles |
| Moving to handle sensitive data | Is step-up required for high-risk actions? | Verify session freshness and authentication method |
| Transferring to another org/tenant | Do MFA and device policies change? | Recalculate policy from authoritative source |
| Leaving a privileged position | Do stale sessions/tokens still carry admin roles? | Revoke permissions and verify effective access at targets |
| Changing phone or authenticator | Could the device-addition path be abused? | Verify binding and revoke old device appropriately |

Never merely add admin groups while relying on standard push MFA if policy demands phishing resistance. Concurrently **revoke old roles** and check tokens/sessions carrying old permissions; a token issued pre-Mover may hold stale claims.

## 13. MFA fatigue in the Leaver lifecycle

When someone leaves the organization, the **Leaver** process must ensure they cannot perform new authentications with enrolled authenticators, while addressing still-active permissions.

Essential checks:

- Termination event comes from an **authoritative source**, matched to the right identity and effective timestamp.
- Account/IdP is disabled per policy; **authenticator bindings** are revoked/adjusted appropriately.
- **SSO sessions, refresh tokens, access tokens, and application sessions** are handled via mechanisms supported by each system.
- **Local accounts** bypassing the IdP, recovery methods, and direct permissions must be reconciled.
- **SCIM deactivation** is part of deprovisioning and does not automatically prove all tokens or sessions have expired.
- People holding other valid employment engagements are not mistakenly stripped of all access; compute per employment/tenant.
- **Workload identities** managed by the departed person need ownership transfer, secret review, and cleanup of related personal rights.

Unexpected MFA prompts **after the Leaver mark** are signals to investigate: there may be unlocked accounts, unmanaged local logins, stale events, or automated auth attempts. Never assume unauthorized access succeeded without session and actual access logs.

## 14. Helpdesk, recovery, and manipulation risks

One reason strong authentication still gets bypassed is **weak recovery processes**. When a user faces continuous pushes or loses a device, impersonators may try persuading the helpdesk to alter MFA.

Support workflows must:

1. **Verify identity commensurate with risk**, not relying solely on full name, email, phone number, or potentially exposed HR details.
2. Require **appropriate authorization** for privileged accounts or sensitive authenticator changes.
3. Never instruct users to approve a push they **did not initiate** for "employee verification."
4. Restrict support staff permissions, separating approval and execution roles when needed.
5. Send independent notifications to the account owner upon new authenticators, resets, or recovery changes.
6. Save audits of actor, reason, policy, proofing method, and outcome; **never save OTPs, recovery codes, or private keys**.
7. Re-check sessions/tokens and bindings after recovery; never treat an MFA reset as concluding an account-compromise incident.

Phishing-resistant MFA can be undermined if recovery allows adding a new authenticator via **an uncontrolled weaker channel**. Protecting recovery is part of protecting MFA, not secondary support work.

## 15. Playbook when unexpected MFA pushes occur

**Scenario:** A user reports repeatedly receiving MFA pushes without logging in, and may just have received a call from "support staff" asking them to approve.

| Stage | Owner/team | Goal |
|---|---|---|
| **Intake and verification** | Helpdesk/SOC | Confirm account, timing, and whether user tapped Approve |
| **Stop continuation** | IAM/IdP operations | Block or throttle anomalous prompts; restrict risky logins |
| **Protect first factor** | IAM and user | Handle suspected exposed passwords/credentials without creating weak reset paths |
| **Inspect sessions/tokens** | IdP/applications | Revoke risky sessions and credentials when policy requires |
| **Investigate access** | SOC/app owners | Find completed sessions, clients, resources, anomalous actions, and blast radius |
| **Safe recovery** | IAM/helpdesk | Re-verify authenticators; migrate to stronger methods if appropriate |
| **Reconcile and close** | IAM/SOC | Prove access paths are controlled; save evidence and exceptions |

### Actions for users

If receiving unexpected pushes:

1. **Do not approve**; select Deny or Report suspicious if supported by the app.
2. Never give OTP or number-matching codes to callers or unfamiliar links.
3. Report immediately via confirmed internal security/support channels; state timing and prompt type.
4. Follow instructions to rotate credentials, check devices, and re-enroll authenticators **through legitimate workflows**.
5. If approved by mistake, state so clearly so responders inspect and revoke risky sessions/tokens; never assume changing the password alone suffices.

### Actions for IAM/SOC

Correlate **MFA requests, first-factor authentications, push responses, SSO sessions, issued tokens, and app accesses**. If an anomalous success occurred, evaluate entitlements and resource data under **RBAC/ABAC** to assess impact. Avoid blocking all other users sharing a network/IP without impact assessment.

## 16. Collecting telemetry and audit evidence

To investigate MFA fatigue, isolated logs usually fall short. **Correlation IDs** for sessions and challenges, plus comparable timestamps across IdP, MFA app, and target apps, are needed.

| Signal | Analytical value | Caution needed |
|---|---|---|
| **Identity/account reference** | Links events to the right human or workload | Never infer identity solely from reusable emails/usernames |
| **MFA challenge ID / transaction ID** | Shows whether pushes belong to the same or different sessions | Never store response secrets |
| **Sent, received, approve/deny/expire timestamps** | Spots anomalous loops and latency | Clock and timezone synchronization |
| **Request count and inter-request interval** | Suggests push bombing or retry loops | Repeated patterns can stem from technical glitches |
| **App/client, method, status** | Scopes login path | Client names can be mis-mapped |
| **Device/authenticator reference** | Identifies receiving/responding device | Avoid collecting fingerprints beyond necessity |
| **Network/risk info** | Aids investigating unusual logins | IP/geolocation can be inaccurate; VPNs skew signals |
| **Session/token issuance** | Determines whether a session was issued | Never log bearer tokens, refresh tokens, or cookies |
| **Authorization/effective access** | Sees which resources were accessed | Protect logs holding sensitive info and user behavior |
| **Helpdesk/recovery actions** | Spots out-of-process MFA changes | Restrict log read rights and approval trails |

### Illustrative monitoring event sample

~~~json
{
  "eventId": "mfa-event-2026-1042",
  "identityRef": "iam-id-482",
  "idpAccountRef": "idp-user-482",
  "challengeId": "challenge-991",
  "authenticationTransactionId": "auth-txn-744",
  "clientRef": "company-portal",
  "authenticatorType": "push-number-matching",
  "eventType": "mfa_challenge_denied",
  "initiatedByUser": false,
  "reportedSuspicious": true,
  "occurredAt": "2026-11-23T09:34:12+07:00",
  "result": "DENIED",
  "sessionIssued": false,
  "triageStatus": "OPEN"
}
~~~

This is illustrative JSON, not a specific IdP's schema. The **initiatedByUser** field is reliable only when backed by workflow or user evidence; systems must not assert certainty solely because an unfamiliar browser wasn't seen. A Denied outcome proves one challenge was denied, **not that other attempts all failed**.

## 17. Pseudocode for detecting and handling anomalous push prompts

The pseudocode below is for educational purposes, not a real vendor configuration:

~~~text
evaluateMfaChallenge(identity, transaction, context):
    requireValidIdentityAndBoundAuthenticator(identity)
    requireTrustedAuthenticationTransaction(transaction)

    if identity.isDisabled or transaction.isExpired:
        return DENY

    signals = collectRecentChallengeSignals(
        identityId = identity.id,
        client = transaction.client,
        device = context.authenticatorRef
    )

    risk = riskPolicy.evaluate(
        failedFirstFactorAttempts = signals.firstFactorFailures,
        deniedChallenges = signals.deniedCount,
        recentChallengeBurst = signals.unusualRequestRate,
        transactionContext = context
    )

    if risk.isHigh:
        throttleNewChallenges(identity, transaction.client)
        notifySecurityTeamWithCorrelationId(transaction.id)
        return BLOCK_AND_REVIEW

    challenge = createShortLivedBoundChallenge(transaction)
    sendContextRichChallengeWithNumberMatching(challenge)

    response = awaitAuthenticatorResponse(challenge)
    if response.isReportSuspicious:
        cancelTransactionAndOpenIncident(transaction)
        return DENY

    if not response.matchesTransaction or not response.isWithinValidity:
        return DENY

    if identity.isDisabled or riskPolicy.nowRequiresReevaluation(identity):
        return DENY

    return AUTHENTICATION_FACTOR_VERIFIED
~~~

**Design notes:**

- There is no single **pushes-per-minute** threshold right for every organization; tune by app type, risk, and operational experience.
- Throttling should bind to **transaction, identity, and source**, avoiding turning into an unbounded lockout tool against legitimate accounts.
- Never rely on a single location or IP signal to allow or deny across all cases.
- After an MFA factor is verified, still check **overall session policy, account state, token issuance, and authorization**.
- This mechanism does not replace **WebAuthn/phishing-resistant authentication** when required by a role or resource.

## 18. MFA fatigue, sessions, and residual access

When a push prompt is approved without authorization, the authenticating actor may receive an **SSO session**, **OIDC/SAML assertion**, or subsequent tokens depending on the flow. Even if the user changes their password, previously issued sessions and tokens may remain valid.

Hence, incident remediation does not stop at **resetting the first factor**:

1. Identify **which authentication sessions** completed during the anomalous window.
2. Revoke sessions, refresh tokens/grants, and application tokens or credentials within platform capabilities.
3. For **offline-verified JWT access tokens**, resource servers may keep accepting them until expiration without denylists, security epochs, introspection, or appropriate policy rechecks.
4. Read back **account state, groups, roles, ACLs**, and changes at target applications.
5. Monitor repeated attempts post-remediation; if continuing, expand investigation into login sources and fallback paths.

**SSO** reduces repeated logins, yet a hijacked SSO session can impact multiple apps. **SCIM** assists user/group provisioning/deprovisioning rather than guaranteeing revocation of all sessions and tokens. **RBAC/ABAC** restricts resource actions, yet cannot prevent all damage if the account holds overbroad privileges.

## 19. Privileged accounts and workload identities

### Human privileges

Accounts holding cloud admin, financial, IAM, or sensitive data privileges typically need **phishing-resistant methods** and stronger step-up policies. A push method acceptable for low-risk apps does not necessarily meet requirements for privileged accounts.

Organizations should separate **routine logins** from **privileged operations**; require verifying sufficient session freshness and used methods while controlling fallbacks. For OIDC, fields like **amr, acr, auth_time** can help if the IdP and app define/verify corresponding semantics. Never infer assurance from an ill-configured claim string.

### Workloads / service accounts

**Push MFA is a human-interactive mechanism**, never meant to make an automated bot or job wait for an engineer to tap Approve on a phone. Workloads should use appropriate machine credentials such as **workload identity federation**, certificates, managed keys, or short-lived tokens with minimal audience and permissions.

When a service account owner transfers or departs, **transfer ownership**, review credentials/roles, and revoke **personal PATs or secrets** they previously used for the workload. Never automatically delete production bots with valid duties; yet never keep ownerless tokens forever.

## 20. Practical scenario: continuous pushes arriving during work hours

**Context:** Minh is an Engineering employee logging into the corporate IdP with password and push MFA. In the morning, Minh receives numerous MFA prompts while writing documentation and not logging in anywhere. A stranger calls, claiming to be helpdesk, telling Minh to "approve so the system stops throwing errors."

### Analyzing the problem

- Unexpected pushes are a signal to **deny and report**.
- The support-impersonation call may be part of **social engineering**.
- If Minh's password was exposed, someone else may be trying to clear the MFA step; investigate rather than merely silencing notifications.
- If Minh already approved accidentally, identify **issued sessions and accessed resources**, rather than assuming password rotation solves everything.

### Proper handling workflow

1. Minh picks Deny/Report suspicious, refuses to give OTPs or number-matching codes over the phone, and contacts helpdesk via a known channel.
2. SOC/IAM queries logs by identity ID, challenge ID, app, and time window, distinguishing sent, denied, and approved requests and issued sessions.
3. IAM blocks/throttles suspicious challenges per policy, evaluates rotating passwords, and invalidates risky sessions/grants.
4. App owners reconcile **effective permissions** and suspicious activity under RBAC/ABAC, without assuming the account accessed all data.
5. Helpdesk checks for MFA reset requests or new authenticator additions, ensuring no unauthorized bindings exist.
6. If policy requires, transition Minh to an appropriate **WebAuthn/passkey** authenticator, protecting recovery and fallback flows too.
7. Document evidence, per-system remediation results, owners, and unverified items.

### Self-check questions

**Question 1:** Does number matching guarantee phishing resistance?

**Answer:** No. It ties the request more visibly to the login session and reduces reflexive Approve taps, yet users can still be manipulated or abused in other phishing flows.

**Question 2:** If a user taps Deny on all pushes, can the incident be closed immediately?

**Answer:** Not yet. Check whether the first factor was exposed, whether any prior prompt succeeded, and whether any sessions/tokens exist.

**Question 3:** Should the user be forced to change their password while keeping all old sessions intact?

**Answer:** That should not be the default when account compromise is suspected; sessions/tokens must be evaluated and revoked per capability and risk scope.

**Question 4:** Does enabling passkeys for a new account eliminate all risk?

**Answer:** No. Recovery, binding, devices, sessions/tokens, and app permissions still need protection; however, properly configured WebAuthn provides phishing resistance that standard push approvals lack.

**Question 5:** Should a bot account require an operator to tap push every time it calls an API?

**Answer:** No, it should not be designed that way. Use bounded workload identities and machine credentials with separate owner and lifecycle management.

## 21. Checklist for reducing MFA fatigue in IAM

| Item | What must be confirmed |
|---|---|
| HR/partner source and identity correlation | Right person, working relationship, organization, and status |
| Role-based authenticator policy | Appropriate MFA, phishing resistance for privileged resources when required |
| Binding/enrollment | Authenticators enrolled to the right principal with evidence |
| Number matching | Enabled and checked interactively if push remains in use; never labeled absolute phishing resistance |
| Request throttling | Limit/block bursts, prevent retry abuse and denial of service |
| Challenge lifecycle | Transaction-bound, TTL, anti-replay, Deny/Report has real effect |
| User experience | Clear context, easy-to-find report button, guidance on unexpected prompts |
| Helpdesk and recovery | Appropriate identity proofing/step-up, audited reset permissions |
| IdP, SSO, and local apps | No weak login paths left outside policy |
| Joiner | MFA enrolled/checked for the right person, on time, with safe recovery |
| Mover | Re-evaluate methods upon privilege elevation; revoke old roles/tokens |
| Leaver | Disable accounts, bindings, sessions/tokens, and effective access per active relationships |
| SCIM/deprovisioning | Read back user/group state; check standalone sessions/credentials |
| RBAC/ABAC | Successful authN does not open access beyond approved resources |
| Workload/service identity | Separate machine credentials, owners, scopes, and revocation independent of human pushes |
| Monitoring/audit | Correlation IDs, burst/deny/approve, token issuance, effective access, and exceptions |

## 22. Summary

**MFA fatigue** is the risk of users being bombarded with authentication prompts and **accidentally approving a session they did not initiate**. It is a combined problem of **technology, user experience, social engineering, and identity governance**. Number matching, context display, rate limiting, and alerting reduce push MFA risk, yet must not be equated with **phishing-resistant authentication** such as properly implemented WebAuthn.

Across the **Joiner–Mover–Leaver** lifecycle, IAM must enroll authenticators to the right principal during Joiner, raise auth requirements and revoke stale permissions during Mover, and cut off accounts/sessions/tokens and residual login paths during Leaver. **HRIS/sponsoring sources** supply authority; **IdP and SSO** manage authentication; **SCIM** supports user/group provisioning; **RBAC/ABAC** restricts resource permissions; and **service accounts / workload identities** use separately governed machine credentials. Only by reconciling real state at target systems, addressing exceptions, and preserving audit evidence can an organization reliably reduce **residual access** stemming from MFA fatigue incidents.
