# Meeting Business Requirements

Identity authentication does more than answer “who is accessing the system?”. In a real product, authentication mechanisms must also help customers complete their tasks, protect company assets, reduce fraud, support operations, and fulfill partner commitments. A strict login system that frequently blocks legitimate users can hurt business; so can a convenient login flow prone to account takeover.

This lesson belongs to the **Authentication Goals** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** course. The focus is translating business needs into implementable and verifiable authentication requirements, spanning credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Decisions must consider trust boundaries and threats such as phishing, replay, or login abuse.

## 1. Learning Outcomes

After this lesson, learners can:

- Distinguish **business goals**, **authentication requirements**, and **technical controls**; avoiding jumping straight from a vague goal to a technology choice.
- Model authenticated user journeys, assets needing protection, user groups, and consequences of misidentification.
- Choose authentication assurance levels commensurate with each action's risk while weighing user experience, accessibility, and support costs.
- Write acceptance criteria, metrics, and test cases for login, step-up authentication, sessions, identity linking, and account recovery.

## 2. Why Business Requirements Drive Authentication Design

Three questions often appear together yet solve different problems:

1. **Identification:** which account or subject is the system talking about?
2. **Authentication:** is there sufficient evidence that the interacting party controls the authentication factors bound to that subject?
3. **Authorization:** is the authenticated subject allowed to perform a specific action on a specific resource?

For instance, an employee who logs in successfully with a passkey does not implicitly gain permission to view payroll. Authentication is an input to access decisions; access permissions must still be enforced by the service according to business context.

Business requirements typically emerge from balancing competing interests:

| Business goal | Questions to translate into authentication requirements | Example verification criteria |
| --- | --- | --- |
| Increase customer checkout completion | Which steps require an account? When can a valid session be kept instead of re-logging in? | Measure login completion rate and cart abandonment at authentication steps across device groups. |
| Reduce losses from account takeover | Which actions can transfer funds, change payout details, or expose sensitive data? | High-risk operations require sufficiently fresh authentication evidence; hijacked sessions cannot unilaterally alter payout accounts. |
| Serve enterprise customers | Is federated login with the customer's identity provider, staff lifecycle management, and access revocation needed? | Accounts disabled per agreed processes cannot continue accessing via valid sessions or tokens beyond allowed limits. |
| Reduce support costs | What workflow allows users who lost a device or forgot a password to recover their account? | Recovery flow completes with appropriate evidence, abuse defenses, and logging of sensitive events. |
| Maintain service reliability | What happens if an identity provider, mobile network, or user device experiences an outage? | Outage policies, monitoring, and tested operational procedures exist for each user group. |

**Core point:** “must have MFA” is a control option, not a complete business requirement statement. Good requirements specify **who**, **doing what**, **which assets are at risk**, **what triggers the control**, and **what outcome is acceptable**.

## 3. Turning Goals into Actionable Requirements

A pragmatic six-step workflow.

### Step 1 — Identify journeys and actors

List journeys such as registration, first-time login, returning login, adding devices, changing email, checkout/payment, administration, federated login, and account recovery. One product may have individual consumers, support staff, enterprise admins, integration partners, and machine-to-machine services. Do not apply an identical authentication policy to all of them.

Account for users on older devices, weak connectivity, accessibility constraints, without smartphones, or traveling frequently. If fallbacks are omitted in initial design, manual support workflows later can become security weak points.

### Step 2 — Identify assets and impact

Classify impact if authentication fails or an attacker takes over an account:

- **Financial:** unauthorized payments, changed payout accounts, fraudulent refunds.
- **Data and privacy:** leaked customer profiles, HR information, or partner data.
- **Operational:** compromised administrators, service outages, destroyed configurations.
- **Reputation and legal:** loss of trust, contractual breaches, or regulatory obligations in served markets.

Assess both likelihood and impact, factoring in existing controls. Risk does not depend only on an “admin” vs. “user” label: a regular user changing payout details may cause greater impact than an administrator viewing a public configuration page.

### Step 3 — Define trust boundaries

Specify which system issues evidence, which verifies it, and which authorizes actions. For example:

- Devices and browsers can be lost, malware-infected, or tricked into visiting fake sites; seeing a “logged in” UI state is insufficient for a service to trust.
- An authentication service or identity provider issues login results per the chosen protocol; the application must verify and bind that exact result to its own session.
- APIs verify tokens and permissions server-side; never trust identifiers, roles, or authentication states self-reported by client apps.
- Changing email, linking accounts, and account recovery are actions crossing trust boundaries, because they can alter who controls the identity.

In federated identity systems, the application must verify **issuer**, **audience**, signature, expiration, and relevant login flow bindings; for OIDC, handle `state`, `nonce` where applicable, and PKCE properly for authorization code flows. Never use an ID token meant for another app as access proof for your API.

### Step 4 — Specify authentication levels by risk

Not every operation needs the same friction. Use the following policy matrix as a starting point, then tailor it to your real threat model:

| Scenario | Authentication direction | Rationale |
| --- | --- | --- |
| Viewing public content | Do not force login if business logic needs no identification | Reduces friction and avoids unnecessary identity collection. |
| Viewing standard private data | Valid authenticated session with time limits and proper bindings | Balances seamless use with session theft risk. |
| Logging in from risky context or adding a new device | May require extra verification, alerts, and monitoring | Reduces abuse of leaked credentials; avoid relying solely on spoofable risk signals. |
| Changing password, MFA factors, recovery email, or payout details | Re-authentication or **step-up** using a method strong and fresh relative to operation time | Old or hijacked sessions should not unilaterally alter account control mechanisms. |
| Privileged access and sensitive operations | Phishing-resistant methods, least privilege, audit logging, and revocation capability | High impact if compromised; protect both admin users and admin sessions. |
| Machine-to-machine services | Workload identities, certificates/keys or suitable mechanisms, narrowly scoped tokens | Machines cannot use interactive user flows; secret and permission lifecycles must be managed. |

MFA reduces leaked-password risk, yet **not all MFA resists phishing equally**. OTP codes can be stolen in real time by spoofed sites; SMS also depends on phone number security. FIDO/WebAuthn passkeys bind authentication to the service origin, providing better phishing resistance, though overall assurance still depends on creation, storage, syncing, user verification, and device policies. Certificates fit managed-device or machine-to-machine environments, but bring provisioning, rotation, and revocation processes.

### Step 5 — Write requirements in observable form

A testable requirement should state:

> **When** [actor] performs [action] on [asset] under [conditions], **the system must** [check/evidence/handling]; **accepted when** [outcome and verification method].

Example: “When a logged-in user wants to change a payout bank account, the system must require sufficiently recent authentication using a registered method and explicit confirmation of the details being changed; if the challenge fails or expires, payout details must not be updated.” This states a business requirement with conditions, controls, failure states, and test criteria.

### Step 6 — Define owners, fallbacks, and metrics

Assign ownership across risk policy, user experience, support, security, and operations. Define beforehand what happens when factors are unavailable, an identity provider has an outage, or an incident is detected. Exceptions need evidence, time limits, appropriate approvals, and logging; a support channel able to bypass all checks undermines the primary policy.

## 4. Login Experience Is Part of the Requirement

Business goals are not measured solely by attack rejections. Legitimate users must finish tasks within reasonable time and effort. Design must consider:

- **Completion rate:** require identification only when useful; support password managers, proper autofill, and passkeys where feasible.
- **Accessibility:** provide clear instructions, error messages that avoid account enumeration, keyboard navigation, and suitable alternatives for users unable to use a specific factor.
- **Continuity:** manage session lifetimes by sensitivity; require step-up only at critical actions or elevated risk, rather than forcing re-login on every page transition.
- **Transparency:** explain why re-authentication is requested at a helpful level, let users view and revoke logged-in devices/sessions, and notify on critical security changes.
- **Recoverability:** prepare flows for lost devices, lost keys, changed phone numbers, and forgotten passwords; do not turn recovery into an easily socially engineered bypass.

Choosing “fewer steps” can raise fraud and support costs. Conversely, adding challenges everywhere can drop conversion and drive users toward bypassing via support staff. Make decisions using per-segment data and **action impact**, not just average password entries.

## 5. Considering the Full Lifecycle of Accounts, Tokens, and Sessions

Business requirements typically extend far beyond the login screen:

| Phase | Business question | Required authentication controls |
| --- | --- | --- |
| Registration and initial setup | Who can create an account? To what level must email, phone, or organizational identity control be proved? | Input validation, anti-automation, channel ownership verification if needed; never confuse email verification with legal identity verification. |
| Attaching and changing credentials | Who can add passkeys, change passwords, or remove old methods? | Sufficiently recent authentication, change alerts, revocation workflows, and anti-hijack protections when attaching new factors. |
| Login and session creation | When is authentication sufficient to create a session? | Defend against password guessing/credential stuffing, handle callbacks safely, issue fresh sessions post-login, and enforce expiration policies. |
| Maintaining sessions and tokens | Which resources may be accessed, and for how long? | Tokens with proper audience and scope, signature and expiry checks; session cookies with appropriate `Secure`, `HttpOnly`, `SameSite`, and CSRF defenses where needed. |
| Sensitive operations | Is prior login evidence still fresh enough? | Step-up or re-authentication; server-side permission checks and binding to the protected action. |
| Identity linking/SSO | When are two accounts considered the same owner? | Intentional linking, verifying both sides or equivalent proof; never auto-merge accounts solely because email addresses match. |
| Recovery and account locking | How is access restored to the true owner? | Independent, strong evidence, anti-guessing, rate limits, and monitoring; revoke potentially compromised sessions/credentials per policy. |
| Offboarding, contract end, account deletion | When must access cease? | Disable identity, revoke sessions/tokens, or bound token lifetimes per commitments; record and verify access termination. |

Short-lived access tokens may remain valid until expiration if the system lacks immediate revocation. Thus, a requirement like “offboarded employees must lose access immediately” must translate into a feasible design—such as centralized status checks for sensitive operations, revocation mechanisms, or suitably short token lifetimes. Simply clicking “disable user in admin UI” does not guarantee every API is secure.

A simple decision flow for sensitive actions:

```mermaid
flowchart TD
    A[User requests action] --> B{Session and token valid?}
    B -- No --> C[Re-authenticate]
    B -- Yes --> D{Authorized to perform?}
    D -- No --> E[Deny and log]
    D -- Yes --> F{High risk or auth not fresh enough?}
    F -- No --> G[Execute action]
    F -- Yes --> H[Step-up and confirm context]
    H --> I{Auth and checks succeed?}
    I -- No --> E
    I -- Yes --> G
```

The diagram only describes business decisions. In implementation, each step must be verified on the server; operations must guard against data changes between confirmation and execution, and financial tasks must not repeat merely because a user resends a request.

## 6. Mapping Business Goals to Specific Threats

Every risk needs corresponding controls and effectiveness evaluation:

| Risk | Business impact | Control direction |
| --- | --- | --- |
| Credential stuffing and bulk password guessing | Compromised accounts, higher service load, higher support costs | Multi-dimensional rate limiting, anomaly detection, secure passwords, MFA or passkeys, avoiding broad lockouts causing DoS. |
| Phishing and fake login pages | Lost credentials/OTPs, account or session takeover | Prefer phishing-resistant methods, verify exact origins, educate users, protect identity-linking flows. |
| Replay of messages, codes, or tokens | Unintended repeated actions or access | Expiring tokens/codes, nonces or single-use challenges where needed, audience and context checks, preventing recovery code reuse. |
| Session hijacking | Prolonged access even without knowing the password | Secure cookies, rotate session identifiers, manage expiry and revocation, step-up checks for critical actions. |
| Account recovery and support abuse | Bypassing MFA, altering account ownership factors | Independent evidence workflows, attempt limits, support monitoring, change alerts, and risk-based delays where appropriate. |
| Improper identity linking | Cross-access of data across users/units | Verify identifiers from trusted sources, confirm links, and isolate permissions per organization. |

No single measure eliminates every risk. For instance, login attempt limits deter brute force, yet uncontrolled account lockouts let attackers deliberately lock out legitimate users. Policies must balance fraud loss against false-denial loss.

## 7. Practical Scenario: B2B Invoicing Platform

Suppose a SaaS platform serves businesses issuing invoices, approving payments, and managing payout details. Three actor groups exist: accountants, payment approvers, and company administrators. Large enterprises want single sign-on via their own identity providers; small businesses use direct platform accounts.

### 7.1. From initial needs to policy

**Need 1: Accountants log in easily every day.** The system supports passkeys and clear fallback methods; with a valid session, users can view and draft invoices without repeated prompts. Target metrics are login completion rate, time to first task, and support ticket count.

**Need 2: Changing payout bank accounts requires high trust.** Beyond business permissions, the service requires sufficiently fresh authentication evidence, displays the new bank details for confirmation, and logs an audit event. A valid access token lacking elevated evidence is insufficient by itself to alter details. If business policy requires two approvers, that is an additional **authorization/approval workflow control**, not MFA.

**Need 3: Offboarded employees must not keep accessing data.** When customers use SSO, establish technical contracts on identity sync/revocation, sessions, and token lifetime limits. For internal accounts, administrators have disable and session revocation flows backed by real API tests.

**Need 4: Users who lose a device must still recover accounts.** Recovery flows use evidence commensurate with risk and verify independently of the lost factor; sensitive credential changes trigger alerts and handle old sessions. Support staff must not arbitrarily remove MFA merely because a caller knows a name, email, or invoice number.

**Need 5: Never mix data between two companies.** Even if the same person holds accounts across multiple organizations, the app must preserve tenant context, authenticate linked identities intentionally, and check per-resource permissions. Matching emails across identity providers do not prove two identities are the same.

### 7.2. Writing acceptance criteria

The following examples describe observable outcomes; engineering teams will supply specific thresholds, durations, and methods per product decisions.

1. **Valid login:** For an active account, when a user completes a supported method correctly, the app creates a session bound to the exact identity and organization; attempts to access another organization's data still undergo separate permission checks.
2. **Protecting sensitive actions:** For a logged-in user lacking sufficiently fresh authentication, when requesting a payout change, the API does not save the change and returns a step-up requirement; it saves only after authentication, content confirmation, and permission checks succeed.
3. **Rejecting replay:** When an already-used challenge or recovery code is resubmitted, the system rejects it and neither creates an extra session nor alters credentials.
4. **Access revocation:** For a disabled account, new requests cannot create sessions; existing sessions/tokens are blocked or expire within the timeframe committed by the business and verified by testing.
5. **Secure recovery:** For a user who lost a device, the recovery flow lets the rightful owner regain access with appropriate evidence; requests lacking sufficient evidence cannot add new credentials even via support contact.
6. **Preventing mislinking:** For two federated identities sharing an email without confirmed linking, the system does not auto-merge accounts or grant access to each other's data.

### 7.3. Measuring whether policy serves the business

A scorecard must include both experience metrics and risk metrics:

| Group | Suggested metrics | Measurement notes |
| --- | --- | --- |
| Experience | Login completion rate; p50/p95 completion time; step-up abandonment rate | Segment by device, method, customer tier, and network status; avoid counting bots as real users. |
| Security | Confirmed account takeovers; high-risk challenge rejection rate; failed token/code replay attempts | Distinguish blocked attacks from wrongly rejected legitimate users; rising alert counts alone do not prove worsening posture. |
| Support | Recovery tickets per 1,000 active accounts; recovery duration; manual intervention count | Track edge cases and support channel abuse, not just closed ticket counts. |
| Operations | Auth service availability and latency; SSO integration errors; access revocation time | Define measurement methods, intervals, and fallback handling when external providers experience outages. |
| Business | Completion rate of main post-login journeys; fraud losses; support cost | Analyze together to see side effects when increasing or reducing friction. |

For example, the product team might **propose** “95% of legitimate users complete login within 45 seconds” and validate against real data before finalizing targets. This is purely illustrative, not a universal standard. Likewise, availability, revocation times, or authentication methods must be agreed upon with business owners, security, and relevant customers.

## 8. Common Mistakes When Translating Requirements

- **“Having MFA means we're safe.”** MFA varies in phishing resistance; recovery factors, sessions, and support workflows can weaken the entire system.
- **“Logged in means allowed to act.”** Login does not replace permission checks, tenant context, or confirmation on sensitive actions.
- **“Using SSO finishes our authentication responsibility.”** The app must still verify assertions/tokens, protect sessions, handle identity linking, and manage revocation.
- **“Verified email proves who the person is.”** Email verification primarily proves control of a mailbox at a point in time, not legal identity or corporate authority.
- **“If a user loses a factor, support turns off MFA.”** Without equivalent evidence and controls, this is the easiest attack path.
- **“Increase security by prompting for passwords on every screen.”** This causes fatigue, increases phishing exposure, and hurts conversion; tie enhanced checks to risk and authentication freshness.
- **“Only track successful logins.”** That metric hides how many real users were wrongly blocked, how many sessions were hijacked, or how many transactions were abused.

## 9. Self-Check Exercise

A medical appointment booking app allows users to view appointments, download personal documents, and change the phone number used for account recovery. The business wants to cut login drop-off without letting an attacker abuse a stolen session to change recovery methods.

Answer for yourself:

1. Which actions can rely on the current session, and which require sufficiently fresh authentication? Why?
2. Where is the trust boundary when a device requests changing the phone number, and what must the server check?
3. If a user loses both device and phone number, what safeguards does the support workflow need to both recover the account and prevent impersonation?
4. Choose at least two experience metrics and two security metrics to verify whether the new policy achieves business goals.

**Evaluation hint:** a good solution clearly states actors, assets, risks, authentication methods, failure states, test criteria, and impact on user experience. No single technology fits every product; the right policy is one suited to the protected action and measurable in real-world effectiveness.
