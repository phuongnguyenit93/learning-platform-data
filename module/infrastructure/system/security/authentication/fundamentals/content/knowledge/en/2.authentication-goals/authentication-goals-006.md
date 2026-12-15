# Protecting Resources

> **Chapter:** Authentication Goals  
> **Scope:** Security Authentication Fundamentals — identity authentication foundations for protecting data, functions, and services against unauthorized access.

## 1. Why Must Authentication Start from Resources?

A system does not ask users to log in merely to show a login screen. The goal is **protecting resources**: allowing only a subject identified at an appropriate trust level to perform permitted actions on the corresponding resource.

A **resource** can be data, a function, a session, or another system. For example, in an enterprise management application:

| Resource | Examples | Impact of unauthorized access |
|---|---|---|
| Personal data | Employee profiles, addresses, phone numbers | Information disclosure, impersonation |
| Sensitive data | Payroll, medical records, payment details | Privacy and financial harm |
| Privileged functions | Expense approval, permission changes, disabling accounts | Business manipulation, privilege escalation |
| Digital assets | Private files, API keys, internal reports | Leakage of assets and secrets |
| Services | Internal APIs, databases, cloud resources | Data exfiltration, compute abuse |
| Access persistence | Sessions, refresh tokens, recovery methods | Prolonged account takeover |

Three distinct questions must be answered before granting access:

1. **Who or what is making the request?** Authentication verifies evidence regarding the identity of a user, device, or service.
2. **What is that subject allowed to do on this resource?** Authorization applies policies, roles, ownership relations, and context.
3. **Is the action executed and recorded safely?** The application must perform checks on the trusted side, protect data, and retain appropriate audit trails.

Authentication is a **necessary condition** for many access decisions, yet **does not grant permissions by itself**. A validly logged-in person still cannot view another department's payroll if policy forbids it.

### Learning Outcomes

After this lesson, learners can:

- Identify resources needing protection, requesting subjects, and impacts when trust boundaries are breached.
- Distinguish identity authentication evidence from permission to act on individual resources.
- Describe the flow of checking login, session or token, and access permissions for each request.
- Select an authentication level matching operation sensitivity; recognize risks of phishing, replay, session theft, and weak recovery.
- Evaluate an access flow using concrete failure scenarios and controls.

## 2. Modeling Resources and Trust Boundaries

Before choosing passwords, MFA, or passkeys, map **subject → evidence → checkpoint → resource → action**.

| Component | Question to answer | Examples |
|---|---|---|
| Subject (principal) | Who is sending the request? | Employee A, reporting app, payment processing service |
| Authentication evidence | What basis proves the subject? | Login session, passkey, machine certificate, access token |
| Policy enforcement point | Where does the system verify? | Backend API, gateway, resource service |
| Resource | What object is being protected? | Employee record #152 |
| Action | What does the subject want to do? | View, edit, export, delete |
| Conditions | What context alters the decision? | Ownership, role, device, sensitivity, time |

### Trust boundaries

Browsers, mobile apps, URL parameters, and client-sent data sit outside the backend's control boundary. Users can edit a resource ID in a URL, replay an HTTP request, or tamper with the UI. Hence, hiding a “Delete” button is **not** a resource protection measure.

~~~mermaid
flowchart LR
    U["User / application"] -->|"Provide evidence"| ID["Authentication service"]
    ID -->|"Valid session or token"| C["Client"]
    C -->|"Resource request"| API["API / trusted checkpoint"]
    API -->|"Verify session or token"| V{"Valid identity?"}
    V -->|"No"| R1["Deny: 401"]
    V -->|"Yes"| P{"Permitted to act on resource?"}
    P -->|"No"| R2["Deny: 403 or 404 per policy"]
    P -->|"Yes"| D["Access resource"]
~~~

The diagram depicts a conceptual model: the authentication system can issue sessions or tokens; the resource service must **verify the validity** of the evidence and **check permissions** at a trusted boundary. Being “logged in on the UI” does not replace these two steps.

### Example: preventing direct access to another person's object

Employee A opens their profile page at:

~~~http
GET /api/employees/152
Authorization: Bearer <access_token>
~~~

An attacker with a valid account changes the ID to 153. If the backend only checks whether the token is unexpired without checking whether object 153 falls within A's scope, another person's data can be exposed. This is an **object-level access control** flaw; successful login does not prevent it.

Access decisions must bind to *subject + action + resource + context*, e.g.:

~~~text
allow(
  subject = "employee-A",
  action = "read",
  resource = "employee-153",
  context = { role: "staff" }
) = false
~~~

## 3. Which Properties Does Authentication Protect?

When attackers cannot impersonate legitimate subjects, authentication mechanisms help protect:

- **Confidentiality:** limiting unauthorized parties from retrieving data through login-protected functions.
- **Integrity:** limiting unauthorized parties from modifying data or invoking impactful commands.
- **Availability:** helping control certain forms of functional abuse or per-account resource consumption, though insufficient alone to stop denial-of-service attacks.
- **Accountability:** linking actions to an account or technical identity for investigation, provided secure logging and hijack resistance exist.

These goals require complementary layers: authorization, encryption in transit and at rest, input validation, rate limiting, secret management, and monitoring. Authentication does not make an API lacking authorization secure.

### Testable Design Principles

1. **Deny by default:** missing, expired, or unverifiable evidence grants no access.
2. **Check at point of use:** every request to a protected resource must pass server-side authentication and authorization; avoid relying solely on checks at the login page.
3. **Assurance commensurate with risk:** viewing public news and changing a payout bank account should not require the same authentication level.
4. **Least privilege:** valid evidence only represents the identity, scope, and lifetime needed; it must not implicitly grant admin rights.
5. **No silent downgrade:** never allow a weak recovery or login method to bypass strong authentication requirements on sensitive operations.
6. **Revocability:** when an account or session is compromised, the system needs locking or revocation mechanisms suited to the session and token type.

## 4. From Login to Resource Access

A resource-protection flow typically comprises these steps:

1. **Identify request:** the system determines which resource and action are requested; public resources may not require login.
2. **Collect evidence:** users supply password, passkey, or MFA; services may present certificates or machine identities.
3. **Verify evidence:** a trusted party checks the evidence, account state, and assurance requirements.
4. **Maintain authenticated state:** issue a session cookie or token constrained in scope, lifetime, and context.
5. **Evaluate each access request:** the backend validates the session/token, identifies the subject, checks permission on the specific resource, then executes or denies.
6. **Handle changing risk:** expiration, logout, password changes, lost devices, elevated risk, or sensitive operations may force re-authentication or revoke access.

A “Login successful” message only proves **one step** of the flow succeeded. If cookies can be stolen, tokens are accepted for the wrong audience, or endpoints skip permission checks, resources remain unsafe.

### Backend logic example

~~~typescript
async function viewInvoice(request, invoiceId) {
  // verifySessionOrToken must fully validate the accepted evidence type.
  const subject = await verifySessionOrToken(request);
  if (!subject) return { status: 401 };

  const invoice = await findInvoice(invoiceId);
  if (!invoice) return { status: 404 };

  const allowed = await canReadInvoice(subject, invoice);
  if (!allowed) return { status: 403 };

  return { status: 200, body: invoice };
}
~~~

This is pseudocode illustrating responsibilities, not a complete authentication library. In production, verification must use reliable standard mechanisms; policy may also return 404 instead of 403 to avoid disclosing resource existence. The core point is **never infer permission to read an invoice solely from holding a valid token**.

## 5. Choosing Authentication Evidence by Resource Value

No single authentication method is optimal for every resource. Weigh damage potential, impersonation resistance, user experience, and recoverability.

| Evidence or mechanism | Strengths | Notable limitations | Common context |
|---|---|---|---|
| Password | Ubiquitous, easy to deploy widely | Can be guessed, reused, phished, or leaked in breaches | Basic login, combined with MFA |
| MFA | Requires an additional independent factor, reducing leaked-password risk | OTPs and pushes can still be phished or socially engineered into approval | Staff accounts, sensitive data |
| Passkey / WebAuthn | Uses public-key cryptography bound to service domain; stronger phishing resistance | Requires device sync and account recovery design | User logins requiring high protection |
| Certificates and mTLS | Authenticates machine/service identity for the connection | Must manage private keys, certificate lifecycles, and issuance policies | Service-to-service traffic, managed devices |
| Session or access token | Allows multiple requests after initial authentication | Reusable if stolen; must constrain audience, scope, and lifetime | Web apps, APIs, mobile apps |

**Two important caveats:**

- MFA does not always mean phishing-resistant. An OTP code can be relayed by an attacker in real time; WebAuthn/passkeys bind to the visited domain, countering this login-page spoofing attack.
- A token is a **context-bound bearer of usage rights**, not proof in itself that the holder is the account owner. With bearer tokens, anyone holding a valid token can use it until expiration or revocation unless additional binding exists.

### Categorizing Operations by Risk

| Operation | Typical risk | Design decision |
|---|---|---|
| Reading public content | Low | Can allow anonymous access; rate-limit when needed |
| Viewing personal profile | Medium | Valid session, ownership-based authorization |
| Exporting entire customer dataset | High | Strong authentication, dedicated export permission, monitoring, and volume limits |
| Changing recovery email or adding authentication device | High | Re-verify identity near operation time and notify on changes |
| Transferring funds or granting admin privileges | Very high | Step-up authentication, transaction permission checks, and abuse defenses |

**Step-up authentication** requires extra verification right before a high-risk operation, even with an active valid session. However, step-up must bind to the exact action and context; asking for a one-time OTP while allowing transaction details to be altered after verification leaves a protection gap.

## 6. Protecting Sessions and Tokens After Login

Most actions occur **after** initial login. Session controls are therefore essential to protecting resources.

### Web sessions

For session cookies, the server must set appropriate attributes like **Secure**, **HttpOnly**, and **SameSite**; use HTTPS; prevent session fixation by rotating the session identifier on login state transitions; enforce lifetimes and session invalidation. Automatically sent browser cookies introduce **CSRF** risk; `SameSite` helps reduce risk, but sensitive apps still require dedicated CSRF defenses.

Session identifiers must be sufficiently random, contain no guessable secrets, and never be logged. Logout must invalidate server state when using server-side sessions. Upon authentication factor changes or detected compromise, consider revoking other sessions.

### Tokens for APIs

An access token should be accepted only if it meets **all** applicable conditions:

- Signature or token status verified with trusted configuration; never let untrusted inputs choose the algorithm or key.
- Matches the service's **issuer** and **audience**; unexpired according to relevant timestamps.
- Carries appropriate scopes, permissions, and identity; server still checks policy on the specific resource.
- Transmitted and stored to minimize leakage; never placed in URLs, logs, or error messages.
- Has a reasonable lifetime and revocation/renewal strategy matching the risk level.

Never use an OpenID Connect **ID token** as if it were an access token to call APIs. ID tokens serve the client application in confirming the login result; access tokens are issued for resources or APIs per corresponding audience and permissions.

Whether a JWT is structurally valid or decodable **does not mean** it is verified or authorized to access a resource.

## 7. How Attackers Bypass Protections

Examine attacks **at authentication**, **after authentication**, and **during account recovery**:

| Scenario | Boundary bypassed | Risk mitigation |
|---|---|---|
| Credential stuffing: trying passwords leaked elsewhere | Attacker impersonates account | Passkeys/MFA, anomalous login detection, thoughtful rate limiting, preventing account enumeration |
| Phishing: fake login page or tricking OTP entry | User hands evidence to attacker | WebAuthn/passkeys, domain controls, phishing awareness guidance, anomaly detection |
| Replay: resending captured evidence, tokens, or requests | Evidence accepted outside intended context | TLS, nonces/challenges and time limits where protocol supports, anti-replay on transactions, token protection |
| Stealing cookies or access tokens | Post-login session hijack | Prevent XSS, protect storage, secure cookies, short-lived tokens, detection and revocation |
| Accessing another user's URL/resource | API assumes “logged in” means “authorized” | Object- and action-level permission checks on every endpoint |
| Account recovery abuse | Recovery flow weaker than login flow | Single-use, short-lived tokens, risk-based request verification, notifications and session revocation where appropriate |
| Account enumeration or bulk login attempts | Identity disclosure or auth resource exhaustion | Non-disclosing responses, rate limiting, monitoring, multi-layer abuse controls |

**Replay** must be understood in context: stolen passwords or bearer tokens can be reused; challenge/nonce-based protocols, user binding, or transaction binding reduce evidence replay. HTTPS alone is necessary to stop wiretapping in transit, but cannot resolve every case where evidence leaks at the endpoint.

For passwords, systems must store **salted hashes using a dedicated password-hashing algorithm** (such as Argon2id with appropriate configuration), never plaintext or plain fast hashes. With MFA, recovery and factor-change policies must be protected commensurately with risk; otherwise attackers target the weakest bypass.

## 8. Designing Stateful Resource-Protection Flows

View a session as a state machine rather than an immutable “logged in” flag:

~~~mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> Authenticated: Verification succeeded
    Unauthenticated --> Unauthenticated: Invalid/missing evidence
    Authenticated --> NeedsStepUp: High-risk operation
    NeedsStepUp --> Authenticated: Step-up succeeded
    NeedsStepUp --> Denied: Conditions unmet
    Authenticated --> Expired: Expired / revoked / logged out
    Expired --> Unauthenticated: Re-login required
    Denied --> Authenticated: Retain session if policy permits
~~~

Even in the **Authenticated** state, the system must evaluate permissions for every resource. If a session is revoked, services must stop accepting invalidated credentials; with self-contained JWTs, weigh the trade-off between short lifetimes and immediate revocation.

### Three Decisions to Keep Separate

| Question | Evidence/check | Outcome |
|---|---|---|
| Who does this session represent? | Verify session/token, account status | An authenticated identity or denial |
| May that identity read this invoice? | Roles, ownership, resource state, policy | Allow or deny |
| Is stronger authentication needed before changing payout account? | Operation risk level, latest authentication timestamp | Require step-up or deny |

An “admin” flag in client data cannot replace server-side policy. Likewise, a token with role claims is a trusted input only after the token is verified and claims remain consistent with current policy/permissions.

## 9. Practical Scenario: HR Portal

**Context:** A company has three groups: employees, managers, and HR. The system stores personal profiles, leave requests, and payroll. Employees use accounts to view their own info; managers approve team leave requests; HR processes payroll.

**Problem:** Design controls preventing legitimate users from accessing data outside their authority.

| Request | Required authentication | Mandatory permission check | Additional protection |
|---|---|---|---|
| Employee views own profile | Valid session | Subject matches profile owner or has proper permission | TLS, session controls |
| Employee alters profile ID in URL to view another profile | Session still valid | Deny because object is not owned | Log access denial event |
| Manager approves leave request | Valid session | Approver manages the specific employee/team and request is in approvable state | Prevent duplicate transaction execution |
| HR bulk-downloads payroll | Sufficiently strong auth; step-up when policy requires | Specific export permission, department scope | Volume limits, auditing, anomaly alerts |
| Stranger uses expired password reset link | Insufficient evidence | Deny access/password change | Single-use, short-lived recovery tokens |

**Failure scenario analysis:**

1. Employee A logs in with the right password and gets a valid session.
2. A uses an HTTP tool to request Employee B's payroll.
3. Middleware confirms A's session is valid and forwards the request to the data handler.
4. If the handler only checks “logged in,” B's data leaks even though authentication worked properly.
5. Fix at the data/API access layer: identify subject A, read action, and B's payroll; enforce rule allowing only authorized viewers; log the denied access.

**Lesson:** Broken authorization can defeat the resource-protection goal even when authentication is bug-free.

## 10. Checklist When Designing or Reviewing

Use these questions when inspecting a resource-handling feature:

- [ ] Does the resource have clear ownership, sensitivity, and allowed action lists?
- [ ] Which entry points are public; which require authentication?
- [ ] Does the API verify evidence on the trusted side, even when endpoints are called directly?
- [ ] Does the server check permissions **on the specific resource**, not just general roles or login state?
- [ ] Does the evidence have appropriate lifetime, audience, scope, and revocation mechanisms?
- [ ] Are cookies/tokens protected in transit, storage, and usage; never exposed in URLs or logs?
- [ ] Do sensitive actions have step-up authentication and transaction-intent checks when needed?
- [ ] Are phishing, replay, brute force, credential stuffing, and session hijacking addressed?
- [ ] Do lost-device, password-reset, MFA-change, and passkey-enrollment workflows resist account takeover?
- [ ] Does the system log authentication events, access denials, and critical changes without logging secrets?
- [ ] Are there tests for unauthenticated requests, expired/wrong-audience tokens, cross-account access, and freshly revoked permissions?

### Self-Check

**Question 1.** An API accepts a valid JWT yet allows user A to download user B's profile. Which layer is missing?  
**Hint:** Object-level access control; JWT validation only establishes the token's identity/context.

**Question 2.** An application uses strong MFA but allows changing the recovery phone number using only an easily compromised email. Are resources still well protected?  
**Hint:** Insufficient; weak recovery paths can downgrade authentication assurance and enable account takeover.

**Question 3.** Why must an unexpired access token still be checked at every API?  
**Hint:** APIs must validate issuer/audience/expiration/validity and check the identity's permissions for the specific action and resource.

## Key Takeaways

**Protecting resources** is the overarching goal of authentication: keeping subjects who cannot prove appropriate identity from crossing trust boundaries, then having the system enforce proper access policies. Secure design considers login time, session/token lifecycle, every API call, high-risk operations, and account recovery paths.

The most important review question is not “is the user logged in?”, but rather: **“At what verified assurance level for this identity is this subject allowed to perform this exact action on this exact resource at this exact moment?”**
