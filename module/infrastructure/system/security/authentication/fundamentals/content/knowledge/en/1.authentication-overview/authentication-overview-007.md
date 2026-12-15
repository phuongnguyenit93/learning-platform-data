# Limitations of Authentication

## 1. What Does Authentication Actually Prove?

**Authentication** is the process by which a system checks evidence to decide whether an interacting subject can be treated as **representing a known identity**. The subject may be a user, service, device, or application; the identity is typically an account or technical identifier within the system's scope.

For example, when a user logs in with a passkey, the server can verify a signature produced by the private key matching the public key registered for the account. The valid conclusion is: *the party logging in proved the ability to use the credential bound to that account during this authentication attempt*. That conclusion **does not automatically** prove they are a specific legal individual, have permission to read all data in the account, or are willingly performing every transaction after login.

To avoid over-inferring, distinguish four questions:

| Question | Primary Control Layer | Example |
| --- | --- | --- |
| **Which subject are you proving yourself to be?** | Authentication | Verifying password, passkey, OTP code, or proving possession of a certificate's private key. |
| **Who was that identity originally bound to?** | Identity proofing and enrollment | Checking info when opening an account, verifying organizational affiliation, issuing credentials to the right person. |
| **What is this subject allowed to do with this resource?** | Authorization | Checking whether a user can view invoice 123 or approve a payment. |
| **Is the current request safe and aligned with intent?** | Session management, risk assessment, transaction confirmation, monitoring | Detecting hijacked sessions, requiring re-authentication when changing payout accounts, confirming transaction details. |

Authentication is a crucial link in the security model, yet the strength of that link also depends on account creation, how credentials are issued and recovered, how evidence is transmitted, how sessions are maintained, and how the system decides permissions at every operation.

## 2. First Boundary: A Credential Does Not Equal Real-World Identity

Systems generally verify **control over a credential**, rather than directly observing the human behind that credential.

- **A correct password** shows the sender knows a secret. Secrets can be leaked, shared, or phished.
- **A correct OTP** shows the sender could access a code generator or delivery channel within the corresponding time window. Codes can still be stolen and relayed while still valid.
- **A valid passkey or security key** shows a valid private key participated in the protocol, usually with presence or user verification checks on the device. Using biometrics to unlock locally does not mean the server verified the user's legal name or ID card.
- **A valid digital certificate** verifies private-key usage and identity bindings attested by the certificate issuer within the applicable trust policy. A machine or mTLS certificate can authenticate a machine or service, not identify the human operating that machine.

Suppose an app lets anyone register an account with the display name "Chief Financial Officer." That person can log in securely with a passkey, yet the system still has no proof they hold that office. If a feature requires employee status, the company needs a process **binding the identity to the organization** and checking current permissions. If legal identity is required, risk-appropriate identity proofing may also be needed.

**Design implication:** explicitly record whether the authenticated entity is an `accountId`, `serviceId`, or an identifier vetted to a specific assurance level. Never use display names, self-asserted email addresses, or successful login alone as automatic proof of job title, ownership, or legal identity.

## 3. Second Boundary: Authentication Does Not Replace Authorization

An authenticated user can still request resources that do not belong to them. **Authentication identifies the subject; authorization decides whether that subject may perform a specific action on a specific resource in the current context.**

Example: Both An and Bình log in validly. An changes `/invoices/101` to `/invoices/102`, while invoice 102 belongs to Bình. If the API only checks "logged in," an access control bug occurs, commonly called *broken object-level authorization* (BOLA/IDOR). Adding MFA to login **does not fix** this bug.

Code illustrating the server-side check principle:

```ts
// TypeScript pseudocode: middleware has already verified session/token and attached accountId.
async function getInvoice(request, response) {
  const accountId = request.auth.accountId;
  const invoice = await invoiceRepository.findById(request.params.invoiceId);

  if (!invoice) return response.sendStatus(404);

  // Permissions must be computed from trusted server data, per resource.
  const allowed = await authorization.canReadInvoice(accountId, invoice);
  if (!allowed) return response.sendStatus(403);

  return response.json(invoice);
}
```

In a real system, `canReadInvoice` may depend on ownership, roles, tenant, contract state, sensitivity level, or contextual policies (RBAC/ABAC). If resource existence must be hidden, the API may consistently return `404` when unauthorized. The core rule is **enforcing permissions server-side where data or actions are accessed**, rather than relying on hiding UI buttons.

Other easily confused boundaries:

| Situation | What Did Authentication Solve? | What Is Still Needed? |
| --- | --- | --- |
| Employee logs in via SSO | Bound the request to an employee account based on identity provider info. | Checking whether they still belong to the authorized department, tenant, and role. |
| Service A calls service B via mTLS | B can verify A's key and certificate. | Checking whether A is permitted to call this operation on a specific customer's data. |
| Admin logs in with MFA | Added extra proof at login time. | Least privilege, separation of duties, approval for sensitive actions, and audit logs. |
| User authenticates successfully | Established account identity for the session. | Preventing cross-data access, per-request permission checks, and handling permission changes. |

## 4. Third Boundary: Logging In Once Does Not Prove Every Subsequent Request

After login, apps usually issue a **session** or **token** to avoid making users enter credentials on every request. At that point, the app primarily checks evidence representing the session without repeating the full initial authentication ceremony.

```mermaid
sequenceDiagram
    participant U as Browser / user
    participant I as Authentication service
    participant A as Application API
    participant P as Authorization evaluator
    U->>I: Prove credential
    I-->>U: Issue session/token per policy
    U->>A: Send request with session/token
    A->>A: Verify session/token validity and context
    A->>P: Check subject + action + resource
    P-->>A: Allow or deny
    A-->>U: Return result per authorization decision
```

The danger is that **anyone holding valid session evidence may be treated by the system as the account owner**, unless additional bindings or detection mechanisms exist. Common cases:

1. **Leaked session cookie or bearer token:** an attacker can replay the session credential while it remains valid. TLS protects data in transit but cannot stop tokens stolen from an endpoint.
2. **XSS:** malicious script running in page context can send requests on the user's behalf even when cookies have `HttpOnly`; `HttpOnly` mainly prevents JavaScript from reading cookie values. Defend against XSS and limit blast radius via application architecture.
3. **CSRF with automatically sent cookies:** browsers may attach cookies to requests triggered from another site. State-changing requests need proper CSRF defenses, such as CSRF tokens, `Origin` checks, and appropriate `SameSite` configuration.
4. **Permissions changing mid-session:** an employee whose role was revoked may still hold an old token containing role claims. The app must decide how to refresh or re-check permissions instead of treating claims at issuance time as immutable.

Token types have different limitations. **Access tokens** must have signature or validity, `issuer`, `audience`, expiration, and API-appropriate scope checked. **ID tokens in OpenID Connect** primarily convey authentication event details to the client; do not use them as access tokens to authorize API calls. **Refresh tokens** have their own lifecycle and purpose and need strict protection; refresh token rotation can help detect or curb some replay cases, yet does not automatically invalidate already-leaked access tokens.

For self-contained JWTs, a valid signature and unexpired `exp` **do not mean the token has not been revoked**. Logging out or locking an account will not immediately invalidate all JWTs if verifiers only check signatures and timestamps. Appropriate policies are needed—such as short access-token lifetimes, a session store/denylist when instant revocation is required, account status checks, and anti-replay measures per the risk model. For server-side sessions, session records can be revoked, provided checkpoints actually look up that state.

**Design implication:** a successful login is merely the start of a chain of trust decisions. Manage session lifetimes and revocation, check permissions on the current request, protect cookies (`Secure`, `HttpOnly`, `SameSite` per context), defend against XSS/CSRF, and require re-authentication for high-risk actions.

## 5. Fourth Boundary: Multiple Factors Do Not Automatically Stop Every Attack

Authentication method strength should be evaluated by **which attacks it resists**, rather than merely counting login steps.

| Method | Strengths | Key Limitations |
| --- | --- | --- |
| Password | Easy to deploy, familiar to users. | Can be guessed, reused, leaked, credential-stuffed, and phished. |
| SMS/email OTP | Adds a verification or recovery channel in some contexts. | Can be phished, forwarded, or channel-hijacked; SMS carries SIM-swap risks, email depends on mailbox security. |
| App-based TOTP | Independent of SMS; short-lived codes. | Codes can still be phished from users and used immediately within the validity window. |
| Push approval | Convenient when using an authenticator app. | Risk of *push fatigue*, accidental approval, or deception; number matching helps somewhat but does not solve all phishing. |
| Passkey/FIDO2/WebAuthn | Uses public-key cryptography bound to origin/RP ID; phishing-resistant by design when properly implemented. | Does not fix authorization bugs, hijacked sessions, device malware, or weak recovery processes. |
| Certificates, private keys, mTLS | Verifies key usage for machines, services, or certificate-holding subjects. | Security depends on issuance, key storage, lifecycle, CA trust, revocation status, and verifier configuration. |

**MFA** combines factors from knowledge (*something you know*), possession (*something you have*), and inherence (*something you are*). Two codes from the same control source do not necessarily form two independent factors. With passkeys, biometric or PIN verification typically runs **locally on the device to unlock key usage**; the server receives cryptographic proof and does not need fingerprint or facial data.

An example of MFA limits: an attacker sets up a fake login page and relays the password and TOTP in real time to the real service to capture the session. The victim used "two factors," yet the attacker still hijacked the session. WebAuthn with proper origin verification significantly reduces this credential-relay phishing; nevertheless, backend and session protections must still be maintained.

**Design implication:** use phishing-resistant methods for high-risk accounts; monitor anomalous login attempts; rate-limit across multiple dimensions (account, source, device) and avoid lockout rules that cause denial of service for legitimate users. Never turn a "has MFA" metric into a claim that the entire system is secure.

## 6. Fifth Boundary: Authenticating an Identity Does Not Prove Transaction Intent

Even a genuine account owner can be tricked into performing a harmful action. Consider an employee who logs in validly and then receives forged instructions requesting a wire transfer to a new account. Authentication proves the employee's identity, **not the legitimacy of the instruction** or correctness of the beneficiary.

Actions like changing a recovery email, adding an authentication device, granting admin roles, withdrawing funds, or altering payout accounts typically require a separate control layer:

- **Step-up authentication:** require fresh or stronger authentication evidence close to the action time; evaluate device, session, and request risk.
- **Content-bound confirmation:** clearly display recipient, amount, new permissions, or modified data for the user to inspect; for high-risk scenarios, confirmation mechanisms should bind approval to the exact transaction content.
- **Policy-based approval:** amount limits, maker-checker separation, verifying new recipients, alerting, or delaying dangerous changes.
- **Monitoring and response:** log appropriate security events, detect anomalies, send notifications via trusted channels, and maintain revocation procedures.

Step-up also cannot guarantee users aren't deceived: if what they confirm does not reflect the exact action the server executes, or if the UI is manipulated, entering one more code may not provide the expected protection. Trust must cover **action content**, not just the identity of the person clicking confirm.

## 7. Sixth Boundary: Identity Linking and SSO Are Conditional Trust Chains

In SSO or federated login, the application typically trusts an Identity Provider (IdP). This shifts **where** authentication occurs, yet does not remove the receiving app's duty to verify evidence and permissions.

For instance, with OpenID Connect, the application must validate tokens and flows using standard libraries: signature/trusted keys, `iss` (issuer), `aud` (audience), expiration, and flow-specific bindings such as `state`, `nonce`, and PKCE where appropriate. The `sub` field is usually a stable subject identifier **within the issuer's scope**; hence a safe account mapping key typically relies on the `(iss, sub)` pair rather than solely on an email address.

In particular, **email is not inherently a stable identifier or proof of permissions**. Emails can be changed, recycled, unverified, or shared across accounts. Even when `email_verified` is true, it primarily shows the IdP checked address control under the IdP's process at some point in time; it does not prove the person is currently a valid member of an organization or holds an admin role.

When multiple organizations share one application (multi-tenant), verify permitted tenants, map identities to the right organization, and enforce HR lifecycle and internal permission policies. Mistakes like wrongly linking accounts by email or blindly trusting claims outside issuer/audience scope can lead to account takeover or cross-tenant access even when the IdP login step was valid.

**Design implication:** explicitly model the boundary between IdP and application. The application is responsible for protocol-compliant token verification, secure account linking, and authorization under its own policy; the IdP does not automatically decide every business permission.

## 8. Seventh Boundary: Account Recovery Can Weaken the Entire Login Flow

A system with phishing-resistant passkeys can still suffer account takeover if a stranger can merely call support, answer guessable security questions, or control a weak mailbox to reset every credential. **The assurance of the login flow cannot exceed the effective assurance of the path that re-grants access**, if that recovery path can be easily exploited.

The identity lifecycle has many points to protect:

```mermaid
flowchart LR
    A[Registration and identity proofing] --> B[Credential issuance and linking]
    B --> C[Authentication]
    C --> D[Issue, maintain, and revoke sessions]
    D --> E[Per-request authorization checks]
    B --> F[Credential change or loss]
    F --> G[Account recovery]
    G --> B
    E --> H[Permission change or account disabling]
    H --> D
```

Recovery flows should be designed by risk level: verify via sufficiently trusted channels, use short-lived single-use reset codes or links, rate-limit abuse, send security change notifications, log events, and consider revoking old sessions/credentials after recovery. Changing email, adding a passkey, disabling MFA, or transferring account ownership also need dedicated checks; do not treat them as routine profile edits.

For privileged accounts, recovery plans must account for lost devices, admin turnover, and social engineering attacks on support staff. Recovery must remain usable for legitimate users without becoming an easier bypass than the primary login step.

## 9. Modeling Boundaries in a Real Request

Consider a financial system's `POST /payments` API. The client sends a request with a session cookie or access token. A secure design must distinguish these decisions:

| Step | Question the System Must Answer | When Wrong or Missing |
| --- | --- | --- |
| Verify session/token | Does the evidence have the right issuer, right audience, valid lifetime, and not been invalidated by policy? | Forged, mis-scoped, expired, or replayed tokens could be accepted. |
| Map identity | Who are the current subject and tenant? Is the account locked? | Users mapped to the wrong organization or still operating after being disabled. |
| Check permissions | Is the subject allowed to create a payment from this funding source for this amount? | Valid users access or spend assets not belonging to them. |
| Assess risk | Are there signals of an unfamiliar device, unusual session, new recipient, or risky behavior? | Compromised accounts or anomalous transactions pass through like normal requests. |
| Confirm action | Is step-up, secondary approval, or recipient verification needed? | Dangerous actions execute even when the user was tricked or permissions are overly broad. |
| Log and respond | Do events contain enough info to detect, investigate, revoke, or remediate? | Hard to trace root causes and respond during an incident. |

A conceptual processing flow pattern:

```text
request + session/token
    -> validateAuthenticationEvidence()
    -> resolveCurrentSubjectAndTenant()
    -> authorize(subject, resource, action, context)
    -> assessRiskAndRequireStepUpIfNeeded()
    -> validateBusinessRulesAndTransactionDetails()
    -> commitActionAndRecordSecurityEvent()
```

Exact ordering and implementation depend on the application; for instance, preventing duplicate transactions and data changes between check time and execution time (race conditions). The goal of this model is putting authentication in its proper place: **it provides a trusted input for downstream decisions, rather than replacing those decisions**.

## 10. Misconceptions to Eliminate During Design

| Misconception | Accurate Understanding |
| --- | --- |
| "Successful login means the real person matching the profile name." | Success only proves authentication evidence met configured policy; identity proofing is separate. |
| "Every API behind login middleware is safe." | Every action and resource still requires appropriate permission checks. |
| "MFA stops phishing." | Phishing resistance depends on the method; OTPs can be relayed, whereas WebAuthn is designed to bind to origin. |
| "A JWT with a valid signature is definitely still trusted." | Must check issuer, audience, expiration, revocation policies, and current status/permissions where applicable. |
| "With `HttpOnly`, XSS is no longer dangerous." | `HttpOnly` restricts reading cookies; XSS can still perform actions within the user's session. |
| "Once authenticated via SSO, the app doesn't need permission management." | The app must still resolve tenants, map accounts, and enforce business permissions. |
| "Passkeys are strong, so account recovery can work any way we like." | Weak recovery can become an alternative attack path. |
| "Re-authentication alone proves the account owner agrees to the transaction." | Transaction content, intent, and business controls must also be protected. |

## 11. Principles to Apply When Designing Systems

When analyzing an authentication flow, explicitly define the **subject**, **credential**, **verification point**, **trust level of the result**, and **time/scope limits of the result**. Then trace how the authentication result flows into sessions, tokens, downstream services, authorization mechanisms, and sensitive actions.

A design can be self-reviewed with these questions:

1. Does the authentication result represent an account, device, service, or verified identity? Who is responsible for binding credentials to that subject?
2. Do credentials and recovery processes resist attacks matching the risk level—especially phishing, replay, and login abuse?
3. Does every API properly validate tokens/sessions and **authorize on specific objects**, even when permissions or tenants change?
4. Do sessions have clear lifetimes, revocation capabilities, XSS/CSRF defenses, and token-leak handling?
5. For high-risk operations, does the system re-verify close to execution, display exact approval details, and detect anomalous behavior?
6. When IdP, email, device, or credentials change, does the system map identities accurately, prevent account takeover, and control recovery paths?

**Conclusion:** Authentication answers a bounded question: *is the current evidence sufficient for the system to accept this subject as the claimed identity within a specific scope and time?* A secure system treats that conclusion as an **input** for session management, authorization, risk assessment, action confirmation, and account lifecycle governance. Recognizing these boundaries prevents mistaking a strong login step for security across the entire application.
