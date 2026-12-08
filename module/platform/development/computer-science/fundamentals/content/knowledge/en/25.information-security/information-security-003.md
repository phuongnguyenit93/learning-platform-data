# Authentication, Authorization, and Access Auditing

A user opens an application and clicks **"View Order."** The system must resolve at least three separate questions:

1. **Who is making this request?** Is there trustworthy evidence identifying the current principal or session?
2. **Is that principal allowed to view this specific order?** Having permission to read that resource type is not enough; the order must belong to the right person, organization, or authorized scope.
3. **Can we later explain and investigate what happened?** Are access decisions, privilege changes, and sensitive actions logged properly, protected, and traceable?

These three questions correspond to **authentication**, **authorization**, and **accounting/auditing**. They are closely connected yet **do not replace one another**. A validly logged-in account can still attempt to view someone else's data. A correct denial decision might still be missing from the audit log. And a complete audit log cannot prevent data exposure if permission checks failed.

Within the **Information Security** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, this lesson links logical thinking, sets and relations, network protocols, operating systems, databases, algorithms, and program design to build an explainable and testable access-control model.

After this lesson, you can:

- Distinguish **identification, authentication, authorization, and audit**, alongside **principal, credential, session, role, and permission**.
- Accurately describe the limits of passwords, MFA, passkeys, session cookies, access tokens, and federated identity protocols.
- Formulate access rules using **RBAC, ABAC, and user-to-object relationships**.
- Spot **IDOR/BOLA**, cross-tenant leaks, UI-only permission checks, overly broad privileges, and **TOCTOU** flaws.
- Design audit events capturing actor, action, object, timestamp, outcome, and correlation IDs without leaking secrets.
- Write tests for both **allowed and denied** cases alongside monitoring and privilege-revocation plans.

The Python, HTTP, and SQL snippets in this lesson are primarily **mental models and illustrative examples**; production systems also require maintained frameworks/libraries, key operations, deployment hardening, monitoring, fault resilience, and evaluation against a concrete threat model. Do not treat short illustrative snippets here as complete security implementations.

## 1. Why Is Access Security More Than a Login Screen?

Suppose a health-records app has two accounts, Lan and Minh. Lan signs in with a valid password, then alters the URL:

```text
GET /api/records/152
GET /api/records/153
```

If record `152` belongs to Lan while `153` belongs to Minh, the central question is not **"Has Lan logged in?"** The question is **"Is Lan authorized to read record 153 at the time of this request?"**

A system can authenticate correctly yet authorize wrongly:

```mermaid
flowchart LR
    U["User"] --> A["Authenticate identity"]
    A --> B{"Authorized for specific object?"}
    B -- "Yes" --> C["Perform operation"]
    B -- "No" --> D["Deny"]
    C --> E["Record audit per policy"]
    D --> E
```

### Three Boundaries to Separate

| Boundary | Must Answer | Failure Example When Ignored |
| --- | --- | --- |
| **Identity** | Which principal are we interacting with? | Mistaking an expired token for a valid login |
| **Privilege** | What may that principal do to which object? | User A reads User B's invoice |
| **Evidence/Monitoring** | How are actions and access decisions recorded and reconciled? | Cannot determine who granted admin rights |

Recording only "user logged in" is insufficient to permit reading every resource. Logging only `Access denied` without actor or request ID makes incident investigation very difficult.

### An Access Contract Is a Testable Proposition

For example:

> "A user may view an order when authenticated and either the order owner or holding delegated support permission within the same tenant, subject to applicable conditions."

This proposition translates directly into decision functions, test cases, and audit events. By contrast, "everyone in the system is secure" is too vague to implement or verify.

## 2. AAA: Authentication, Authorization, Accounting

In security and networking literature, **AAA** denotes three functional pillars:

- **Authentication:** verifying evidence presented by the requester to bind the request to a principal.
- **Authorization:** deciding which actions a principal may perform on which resources in which context.
- **Accounting/auditing:** recording usage or decisions to support reconciliation, investigation, monitoring, and accountability.

A familiar analogy is an office building:

1. **Authentication:** an employee presents a badge and the reader verifies it is valid.
2. **Authorization:** policy dictates which zone doors that badge can open and during which hours.
3. **Accounting:** the turnstile logs badge swipes per policy.

A valid badge **does not open every door**. A logged door swipe **does not prove what the employee did inside the room**. The exact same boundaries apply in software.

### Identification Differs from Authentication

**Identification** claims a requested identity—for example typing username `lan`. **Authentication** verifies evidence tied to that identity—such as a protected login verification step.

If an API receives:

```http
GET /profile?user_id=lan
```

the query parameter `user_id=lan` is **not proof** that the caller is Lan. Never build trusted request identity from a caller-supplied field.

### Authentication Differs from Authorization

A valid auth token states that the server has grounds to associate the request with a principal per contract. It grants no automatic permissions:

```text
authenticated = true
is_admin = false
owner_of_record_153 = false

=> must not read record_153 if policy allows only owner/admin.
```

### Accounting Differs from Auditing

In some systems, **accounting** emphasizes metering who consumed how many resources or connection minutes; **auditing** emphasizes verifiable records of controls, changes, and access behavior. The terms overlap, yet never equate **bytes-transferred counters** with **privilege-change audit logs**.

## 3. Principal, Subject, Identity, and Credential

A **principal** is an entity recognized by the system as carrying identity/privileges, such as:

- End user `user:42`.
- Service account `service:invoice-worker`.
- OS process running under a UID/GID.
- Registered OAuth client application identity.
- Device provisioned with a certificate or key.

**Subject** typically refers to the acting entity within an access decision; **resource/object** is the target operated upon. Depending on the model, a subject may be a session, process, or resolved principal.

### Identity Is Not Credential

One identity can be verified via different credentials:

| Concept | Role |
| --- | --- |
| User ID | Account identifier in the system |
| Password / passkey | Proof/method participating in authentication |
| Session ID | Reference to an established authenticated session |
| Access token | Bearer/bound carrier of identity and scoped rights per contract |
| Client certificate | Credential authenticating endpoint/client in suitable protocols |
| Role | Named group of permissions, not itself a credential |
| Permission | Rule allowing an action, not an identity |

Changing a password **does not necessarily change a user ID**. Revoking an access token **does not delete an account**. Assigning role `support-agent` **does not prove** someone possesses a support account's credential.

### Multiple Identities in a Single Request

One HTTP request can traverse:

```text
User Lan
   -> Browser session
   -> Reverse proxy / API gateway
   -> Order service running under a service account
   -> Database connection with its own DB principal
```

Know **which principal** operates at each tier. The database may see `db_user=app_rw` without knowing end user Lan, unless the app propagates trusted context through an explicitly designed mechanism.

### OS Identity and Permissions Do Not Replace Business Authorization

A process holding OS permission to read disk files **does not automatically have authorization to return those file contents to every API user**. OS, DB, and application permissions guard distinct boundaries; sound design coordinates all three.

## 4. Login Flows: Who Asserts What, Who Verifies What?

In a username/password web application, the conceptual sequence is:

```mermaid
sequenceDiagram
    participant U as User/Browser
    participant S as Auth server
    participant D as Credential store
    U->>S: Username + password over protected channel
    S->>D: Look up account and password verifier
    D-->>S: Hash + policy metadata
    S->>S: Verify password and login conditions
    alt Success
        S-->>U: Establish session/credential
    else Failure
        S-->>U: Reject without leaking sensitive details
    end
```

In systems using MFA, passkeys, or an Identity Provider (IdP), steps and participants expand. Crucially, "SSO authentication" does not mean backends can blindly trust any request carrying a user header.

### Trust Only After Verification

A request like:

```http
GET /api/me
X-User-Id: 42
```

does not prove the caller is `user:42`. If clients can forward that header straight to the backend and the backend trusts it, callers can spoof any identity.

Behind authenticating proxies, identity headers may only be trusted **when network boundaries, proxy-to-backend authentication, stripping of untrusted client headers, and explicit trust policies are properly enforced**.

### Disabled Accounts, Locks, and Session Revocation

A credential valid at login time may belong to an **account later disabled**. Applications must define when account disablement takes effect across existing sessions and tokens. Checking status only once at login leaves stale access open longer than intended.

## 5. Authentication Factors and Their Limits

Authentication factors typically fall into three groups:

1. **Something you know:** passwords, PINs.
2. **Something you have:** hardware keys, devices, authenticator apps.
3. **Something you are:** biometrics applied through proper mechanisms.

**MFA (Multi-Factor Authentication)** requires genuinely **independent factor classes**; entering two passwords does not make MFA. Risk signals such as device fingerprint, location, and behavior history help, yet **do not by themselves constitute strong authentication factors**.

### Conceptual Comparison Table

| Method | Primary Strengths | Limitations to Watch |
| --- | --- | --- |
| Password | Ubiquitous, simple UI | Phishing, reuse, credential stuffing |
| Authenticator TOTP | Adds a second factor without SMS | Codes can be phished in real time |
| SMS OTP | Accessible in many contexts | SIM swap, number hijacking, carrier reliability, phishing |
| Push approval | Convenient UX | Push fatigue / accidental approval; needs context binding |
| FIDO security key / passkey | Phishing-resistant via origin/RP binding | Enrollment, recovery, and device management design |
| Client certificate / mTLS | Well suited to service-to-service auth | PKI ops, rotation/revocation, private key protection |

### Do Not Treat an OTP as Complete Authorization

OTPs typically serve one **time-bound or challenge-response authentication step**. Once verified, the system must still create a secure session, enforce request authorization, and log appropriately.

### Account Recovery Is Part of Security

If "forgot password" only asks for a visible email or easily guessed helpdesk questions, attackers can bypass strong MFA. Account recovery, device replacement, email changes, MFA resets, and alerts demand verification proportional to account sensitivity.

## 6. Passwords: Store Password Verifiers, Not Plaintext Passwords

In password-based authentication, servers must **verify** user-submitted secrets without storing raw plaintext passwords. Use a **dedicated password hashing/KDF algorithm designed for passwords**—such as Argon2id with appropriate parameters, or another current platform-recommended standard.

### Why Standard Hashes Are Not Enough

Fast hashes like SHA-256 are built for high throughput in integrity checks. User-chosen passwords usually have far lower entropy than random cryptographic keys, letting attackers test huge volumes of guesses quickly against a leaked verifier dump.

Purpose-built password KDFs enforce a **work factor** and often **significant memory cost**, raising per-guess cost for attackers. Tune cost carefully against hardware capacity, latency targets, and DoS risk.

### Salt and Pepper

- **Salt:** a unique random value per password, normally **non-secret**, stored alongside the verifier. Salts prevent identical passwords from yielding identical verifiers and thwart precomputed lookup tables.
- **Pepper:** an optional system-managed secret stored separately from the verifier database. Peppers require key management, rotation, and compromise plans.

Never use one global static "secret salt" in place of per-record random salts. And never treat pepper as an excuse to use a weak hash algorithm.

### Verification Pseudocode

```text
On registration / password change:
    salt <- cryptographically random bytes from safe API
    verifier <- password_KDF(password, salt, parameters)
    store(account_id, verifier, parameters)

On login:
    verifier, parameters <- lookup(account_id)
    result <- password_KDF_verify(candidate, verifier, parameters)
    if valid and policy allows -> continue to session/MFA
    else -> deny, rate limit attempts, log security event
```

Use **well-maintained password hashing libraries**—never invent custom obfuscation using string concatenation or arithmetic.

### Hashing Is Not Encryption

Password hashing is not meant for reversal back to plaintext. Reversible encryption serves other needs, and **passwords should never be stored in a way routine code can decrypt and display**.

### Comparing Verifiers and Upgrading Algorithms

Most sound password-hashing libraries expose a **verify** API plus embedded algorithm/parameter metadata so verifiers can transparently upgrade upon valid logins. Never write custom raw-hash comparisons prone to timing or encoding bugs; rely on library verification APIs.

### Passwords Can Leak Outside the Database

Even with proper DB verifiers, plaintext passwords still leak if:

- Full request bodies are logged.
- Passwords travel in URLs/query strings.
- Passwords are emailed in plaintext.
- Users face phishing or client malware.
- Traffic crosses unencrypted links.

**Proper verifier storage is essential, yet never proves the entire auth flow is safe.**

## 7. Defending Against Password Guessing, Credential Stuffing, and Enumeration

An unconstrained login endpoint invites automated guessing. Two distinct patterns:

- **Brute force / password guessing:** trying candidate passwords against one or more accounts.
- **Credential stuffing:** automating login attempts with username/password pairs leaked elsewhere.

### Coordinated Defenses

1. Rate limit attempts across **account, IP, device, and risk signals** rather than one easily evaded counter.
2. Clear throttling/backoff policies mindful of intentional account-lockout DoS against legitimate users.
3. MFA and phishing-resistant auth for sensitive access.
4. Screening weak or breached passwords per policy/service.
5. Monitoring failure rates, anomalous sources, and request spikes.
6. Protecting **password resets, OTP checks, recovery, and token issuance**, not just `/login`.

### Enumeration

If an endpoint returns:

```text
"Username does not exist"
```

for unknown accounts and:

```text
"Wrong password"
```

for existing accounts, attackers can enumerate valid accounts. Public messages should generally avoid leaking unnecessary details while operational logs retain protected internal reason codes.

However, a generic message alone **does not guarantee anti-enumeration**; response timings, password-reset email paths, and behavioral differences also leak signals. Measure and test under your threat model.

### Keep Credentials Out of Logs

Log only needed metadata:

```json
{
  "event": "auth.login_failed",
  "principal_hint": "account:42",
  "reason_code": "INVALID_CREDENTIAL",
  "source_context": "redacted",
  "outcome": "deny"
}
```

Never log passwords, OTPs, session cookies, access tokens, or recovery codes. Even `principal_hint` warrants access limits and retention control as potentially personal data.

## 8. MFA, Passkeys, and Binding Authentication to the Website

**MFA** raises takeover difficulty when one factor leaks. Yet MFA methods vary sharply in phishing resistance.

### TOTP

Authenticator apps generate one-time codes from a shared secret and time step. Servers validate codes within a **bounded time window**, paired with replay protection and rate limiting.

TOTP codes can still be captured by a real-time phishing proxy and replayed immediately at the genuine site—so **MFA does not automatically mean phishing-resistant**.

### WebAuthn / FIDO2 / Passkeys

In WebAuthn, the client and authenticator use an **asymmetric key pair**. The private key stays protected by the authenticator; the server stores the public key to verify signed challenges. Binding assertions to the **relying party ID / origin** mitigates many credential-forwarding phishing attacks.

```mermaid
sequenceDiagram
    participant U as Browser + Authenticator
    participant S as Relying Party Server
    U->>S: Start authentication
    S-->>U: Challenge + RP context
    U->>U: Verify origin/RP, user verification per policy
    U-->>S: Signed assertion and metadata
    S->>S: Verify challenge, RP, origin, signature, and policy
    S-->>U: Establish appropriate session
```

This is a conceptual sketch, not the entire WebAuthn protocol. Servers must use **standards-compliant implementations**, validate fields per spec, and manage credential lifecycles properly.

### Passkeys Do Not Eliminate Authorization

Passkeys strengthen who authenticated. Post-login, the server still must check:

```text
May User 42 read Document 101?
May User 42 delete Document 101?
May User 42 grant admin role to User 99?
```

All three questions can yield **three different answers** for the exact same passkey-authenticated user.

### Recovery and Step-Up Authentication

Sensitive operations—changing auth factors, bulk exports, or granting admin roles—may require **step-up authentication** per policy. Account recovery must match that assurance level; trivial reset paths undermine strong passkeys.

## 9. Sessions: Authenticate Once, Validate Subsequent Requests

Web apps use **sessions** to tie subsequent HTTP requests to an authenticated state. Under server-side sessions:

1. Client authenticates.
2. Server creates an **unguessable session identifier**, mapping it to principal and session metadata in a session store.
3. Client presents the identifier on subsequent requests, usually via cookie.
4. Server looks up the session, checks validity, and enforces resource authorization.

```mermaid
flowchart LR
    B["Browser"] -- "Cookie holding opaque session ID" --> S["API"]
    S --> T[("Session store")]
    T --> S
    S --> P{"Resource policy?"}
    P -- Allow --> R["Response"]
    P -- Deny --> D["403 / denial handling"]
```

### Session IDs Are Not Usernames

A session ID must be unpredictable; never use `session_id = user_id` or sequential counters as bearer credentials. Generate IDs via cryptographically secure randomness or trusted framework session managers.

### Session Fixation

If a pre-login session ID stays unchanged after authentication elevates privileges, an attacker may force a victim onto a known ID. Always **rotate/regenerate session identifiers** upon privilege transitions via framework support.

### Session Lifetimes

Apply layered bounds:

- **Idle timeout:** expires after inactivity.
- **Absolute lifetime:** hard ceiling regardless of activity.
- **Reauthentication / step-up:** prompt again before sensitive changes.
- **Revocation:** logout, account locks, or security events invalidate sessions immediately.

Revocation must happen where sessions are **validated**. Clearing a browser cookie locally does not revoke a copy stolen on another machine.

### Session Stores in Distributed Systems

Multi-replica APIs typically share a central session store or equivalent. Upon revocation, local caches across replicas may incur **cache lag**; define maximum acceptable revocation delay and behavior if the session store is unreachable.

## 10. Session Cookies: Secure, HttpOnly, SameSite, and Scope

HTTP cookies obey browser origin/domain/path rules and cookie flags. Protect bearer session cookies properly.

Example header:

```http
Set-Cookie: __Host-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

In modern browsers supporting the `__Host-` prefix, the cookie must come from a secure connection, set `Secure` and `Path=/`, and **omit `Domain`**, tightly scoping it to the host. `<opaque-id>` must be a genuinely unpredictable token.

### What Does Each Attribute Help With?

| Attribute | Primary Purpose | What It Does Not Guarantee Alone |
| --- | --- | --- |
| `Secure` | Sends cookie only over secure channels per browser rules | Server authorization correctness |
| `HttpOnly` | Blocks routine client JS APIs from reading the cookie | Protection against all XSS impacts |
| `SameSite` | Restricts cross-site cookie attachment in some contexts | Complete CSRF elimination |
| `Path` | Scopes cookie delivery by URL path | Strong isolation between apps on the same host |
| `Domain` | Sets allowed domain/subdomain scope if specified | Application identity verification |
| `Max-Age` / `Expires` | Browser-side expiration | Server-side session revocation |

### Browser-Managed Cookies Get Sent Automatically

Because browsers attach session cookies automatically, apps face **CSRF**: malicious sites tricking browsers into issuing unintended requests to authenticated sites.

Pair secure cookies with **CSRF protections**, strict HTTP method semantics, and origin/request validation.

### Never Put Secrets in URLs

Session IDs and tokens in query strings leak into browser histories, reverse proxy logs, referrers, and analytics. Avoid bearer credentials in URLs; use protocol-appropriate headers or cookies.

## 11. CSRF and XSS: Two Distinct Risks Around Logged-In Sessions

Both **Cross-Site Request Forgery (CSRF)** and **Cross-Site Scripting (XSS)** affect authenticated web apps, through completely different mechanisms.

### CSRF

Browsers attach cookies automatically to requests targeting a logged-in site, even when initiated from another page under certain conditions. If state-changing endpoints rely solely on cookies without verifying intent/origin, attackers can induce forged requests.

Example email-change endpoint:

```http
POST /account/change-email
Content-Type: application/x-www-form-urlencoded

new_email=example@invalid.test
```

If sent with the victim's automatic session cookie, the server must verify request legitimacy—never assuming **a valid cookie implies intentional user action**.

Common defenses:

- Framework-managed **CSRF tokens** bound to session/context.
- Validating **`Origin`** or Fetch Metadata headers per policy, handling missing headers cleanly.
- Setting `SameSite` appropriately for UX and login redirects.
- Avoiding accidental state changes over HTTP `GET`.
- For APIs reading tokens manually from custom headers, assess browser/cross-origin exposure explicitly rather than copying cookie rules mechanically.

### XSS

**XSS** occurs when untrusted data executes as active web content without proper encoding/control. Malicious scripts can manipulate the UI or trigger authenticated requests with the user's session—even when cookies carry `HttpOnly`.

Defenses include:

- **Context-aware output encoding** for HTML text, HTML attributes, URLs, JavaScript, and CSS.
- Auto-escaping template engines, avoiding unsafe dynamic HTML string building.
- Avoiding risky DOM sinks like `innerHTML` with untrusted inputs.
- Content Security Policy (CSP) as defense in depth.
- Input validation and dependency hygiene—never relying on one regex alone.

### Brief Comparison

| Attack | Core Mechanism | Example Controls |
| --- | --- | --- |
| CSRF | Browser sends unintended request carrying valid cookies | CSRF tokens, Origin checks, SameSite, method discipline |
| XSS | Untrusted content executes inside the web origin | Contextual output encoding, safe DOM APIs, CSP |

**Fixing CSRF does not fix XSS, and vice versa.** Server-side authorization remains mandatory regardless of request origin.

## 12. Access Tokens, Refresh Tokens, and Bearer Credentials

An **access token** lets callers request API access within defined **scope and conditions**. Tokens may be opaque lookup strings or signed structures like JWTs; **token format and verification strategy are architectural choices**.

### Bearer Tokens

With bearer tokens, anyone holding a valid token can generally use it within its granted scope unless extra protocol bindings apply. Therefore:

- Never write raw tokens into logs or URLs.
- Use protected transport such as TLS.
- Constrain **lifetime, audience, scope, and privileges**.
- Plan revocation, rotation, and leak response.

Example request:

```http
GET /api/orders/OD-17
Authorization: Bearer <access-token>
```

This shows **illustrative syntax**; never commit real tokens to docs, repositories, or debug dumps.

### Refresh Tokens

Refresh tokens obtain new access tokens without forcing full re-login per policy. They typically carry **longer lifetimes** and high sensitivity.

Design considerations:

- Secure storage tailored to client type.
- Token rotation and **reuse detection** where supported.
- Revocation per device, session, or account.
- Tight scope binding and lost-device handling.
- Never distribute refresh tokens broadly across downstream backends.

### Opaque vs. Self-Contained Tokens

| Type | Potential Advantages | Costs / Limits |
| --- | --- | --- |
| Opaque token | Central state control and faster immediate revocation | Requires lookup/introspection and cache design |
| Signed self-contained token | Local signature and claim verification at resource servers | Immediate early revocation is harder if long-lived |

Self-contained tokens are **not inherently safer** than opaque tokens. Both require strict issuer, audience, lifetime, and policy enforcement.

### Scopes Do Not Replace Object Authorization

A scope `orders:read` may permit calling order-reading endpoints within policy, yet **never proves** the caller may read **order OD-17**. Servers still check order ownership, tenant, and status.

## 13. JWT: Signatures Verify Origin, Not Authorization Policy

**JSON Web Token (JWT)** encodes claims under JWT/JWS/JWE specs. Commonly seen as a signed three-part dot-separated **JWS**, not all JWTs in all setups share that exact structure.

### Example Payload

```json
{
  "iss": "https://identity.example.invalid",
  "sub": "user:42",
  "aud": "orders-api",
  "exp": 1796000000,
  "iat": 1795996400,
  "scope": "orders:read"
}
```

These are **illustrative claims**, not a usable token. Timestamps and issuer serve purely as examples.

### What Must a Resource Server Verify?

For signed JWT access tokens, depending on protocol:

1. Expected format and token type.
2. Valid signature under an **explicitly allowlisted algorithm**, trusted key, and proper key-ID/rotation logic.
3. `iss` matches an **issuer** trusted for this token type.
4. `aud` includes this API's **audience**, rejecting tokens minted for other services.
5. `exp`, `nbf`, and `iat` satisfy time and bounded clock-skew rules.
6. Mandatory claims, scopes, client/subject bindings, and status per policy.
7. **Resource-level authorization** after token verification.

Never let untrusted token headers pick verification algorithms or arbitrary external keys outside server policy. Reject unsigned tokens or arbitrary ID tokens merely because a JSON parser decoded them.

### Base64url Is Not Encryption

JWS payloads are normally **readable** by anyone holding the token because Base64url is encoding, not secrecy. Never place passwords, secrets, or sensitive personal data in claims merely because a token is signed.

Signatures prevent undetected modification under key/algorithm assumptions—they **do not hide contents**. If confidentiality of claims is needed, choose an encrypted format/protocol and guard transit/storage.

### The Revocation Challenge

An unexpired JWT whose user was suspended can still pass local signature checks unless systems implement **revocation, permission versioning, introspection, or short lifetimes**. Short TTLs, denylists, key rotation, and version stamps each involve trade-offs; choose based on tolerable revocation lag.

### Never Use `decode()` as `verify()`

Decoding payload JSON **does not verify the signature**. Always call library **verify/validate** functions with server-enforced expected parameters, never trusting claims self-asserted inside the token.

## 14. OAuth 2.0 and OpenID Connect: Delegation and Federated Login

**OAuth 2.0** is an authorization framework issuing scoped tokens for clients accessing protected resources. **OpenID Connect (OIDC)** builds an **identity and authentication** layer atop OAuth 2.0.

### Conceptual OAuth Roles

- **Resource owner:** entity controlling access permissions to the resource.
- **Client:** application requesting access.
- **Authorization server:** issues tokens after authorized flows.
- **Resource server:** protected API verifying tokens and permissions.

### An OAuth Access Token Is Not Automatically Login Proof

An app receiving an access token meant for `photos-api` must not treat it as an "ID token proving user login to my app." OIDC defines **ID tokens** with specific relying-party validation checks.

### Authorization Code + PKCE

A standard interactive flow is **Authorization Code Flow with PKCE**:

```mermaid
sequenceDiagram
    participant U as Browser/User
    participant C as Client App
    participant I as Authorization Server/IdP
    participant R as Resource API
    U->>C: Start login/authorization
    C->>I: Authorization request + code challenge + state/nonce per protocol
    I->>U: Authenticate and collect consent if needed
    I-->>C: Authorization code via redirect
    C->>I: Exchange code + code verifier per protocol
    I-->>C: Appropriate tokens
    C->>R: Access token for matching audience
    R-->>C: Resource after authorization
```

**PKCE** binds code exchange to the original client challenge, mitigating code interception under applicable threat models. `state`, `nonce`, redirect URI matching, and issuer validation serve distinct roles—follow your protocol's exact rules.

### Consent Does Not Imply Unlimited Authority

User consent to read one scope never grants system-wide admin authority. Access tokens remain constrained by scope, audience, and object rules; APIs must never skip permission checks because consent occurred.

### SSO and Logout

Single Sign-On (SSO) lets one IdP session sign users into multiple apps, yet **app logout, IdP logout, and downstream token revocation can be separate actions**. Define session lifecycles and front-channel/back-channel logout flows explicitly when used.

## 15. Machine-to-Machine Authentication and Service Identity

Not every caller is human. A scheduled worker calls an invoicing API hourly, or a consumer reads queue events and writes to a DB.

### Service Identity Differs from User Identity

`service:inventory-worker` may authenticate reliably via mTLS, workload identity, or scoped tokens. That **does not mean** the worker may read every tenant's data.

Requests executed on a user's behalf may need:

- **Actor:** the service making the call.
- **Subject / on-behalf-of:** the user or tenant being served.
- **Delegation:** concrete delegated scope.
- **Resource tenant/context:** which organization owns the target data.

Represent these cleanly in trusted protocols—never trust an arbitrary caller-provided `X-User-Id`.

### mTLS

**Mutual TLS** lets both sides authenticate via certificates/keys under trusted CAs and policies. It establishes channel-level service identity, yet **resource servers still must map certificates/identities to permissions and verify specific operations**.

### API Keys

API keys act as bearer secrets or credentialed client IDs in select architectures. Sound design requires:

- Unique keys per client/app and minimal scope.
- Secure storage and transport outside URLs/logs.
- Rotation and revocation support.
- Per-key rate limiting and monitoring.
- Never sharing one key across many services if individual accountability is needed.

### Workload Identity and Secret Rotation

Modern platforms issue short-lived tokens tied to verified workload identities, cutting static secrets in source code. Still guard bootstrap steps, token minting rights, and rotation transitions so expired credentials never trigger retry loops dumping tokens into error logs.

## 16. Authorization as a Decision Function

Authentication answers **who is asking**. Authorization answers **whether the request is permitted** under policy.

Formal representation:

\[
\operatorname{Allow}(s,a,r,c)\in\{\mathrm{true},\mathrm{false}\},
\]

where:

- `s` (*subject/principal*): the acting entity.
- `a` (*action*): e.g., read, update, delete, approve.
- `r` (*resource*): specific object, e.g., order OD-17.
- `c` (*context*): tenant, time, environment, object state, and related attributes.

Example:

```text
Allow(user=42, action="orders.read", resource=OD-17, context=tenant-A)
=> true if policy and trusted data confirm.

Allow(user=42, action="orders.delete", resource=OD-17, context=tenant-A)
=> may be false even when read=true.
```

### Permissions Pair Actions with Objects or Scopes

A `report-viewer` role might grant:

```text
reports.list  within tenant A
reports.read  on reports in tenant A
```

while denying:

```text
reports.delete
users.grant_admin
secrets.read
```

**Scope** bounds capabilities inside a token or policy, yet still must resolve against **specific target resources and context**.

### Default Deny

Sound policy defaults to:

\[
\text{If Allow cannot be proven, decide Deny.}
\]

This matters especially when fields are missing, tenant is unknown, tokens fail validation, or policy engines error out. Still design controlled **recovery/operational paths** to avoid availability collapse if policy stores go down.

### Enforce Policies at a Trusted Boundary

UIs can hide "Delete" buttons, yet users can still fire direct HTTP requests. Enforce authorization at the **server / resource boundary**, never relying solely on UI state or browser JS.

## 17. Access-Control Matrices, ACLs, and Capabilities

In computer science terms, access rules can be modeled as an **access control matrix**:

| Subject \ Resource | Order OD-1 | Order OD-2 | Product Catalog | Employee Table |
| --- | --- | --- | --- | --- |
| Customer Lan | read | deny | read | deny |
| Customer Minh | deny | read | read | deny |
| Support Staff | read per tenant/policy | read per tenant/policy | read | deny |
| HR Admin | deny | deny | read | read/update |

Cells list **allowed action sets**, not just yes/no when resources support multiple operations.

### Access Control List (ACL)

Attached per **resource**, an ACL lists authorized principals/roles and actions:

```text
Document DOC-7:
    owner: user:42       -> read, update, delete
    editor: group:team5  -> read, update
    viewer: user:81      -> read
```

ACLs suit document/file sharing, though they require clear handling of inheritance, groups, revocation, and defaults.

### Capabilities

A **capability** is an unforgeable reference/credential encapsulating authority over a resource. Possessing a valid capability grants permitted access without inspecting a central ACL in the same way, depending on implementation.

Delegation, transfer, revocation, and expiration of capabilities require explicit design. Never treat a "secret share link with embedded token" as harmless: anyone holding the link/token wields its granted power, and links leak easily.

### ACL/Capabilities Combine Well with RBAC/ABAC

One app might:

- Use role `editor` for general functional rights.
- Use ACLs for sharing specific documents.
- Use attributes like tenant, lock state, classification, and time for finer constraints.

Models are not mutually exclusive. What matters is a clear **policy combination rule** when multiple sources apply.

## 18. RBAC: Role-Based Access Control

**Role-Based Access Control (RBAC)** assigns permissions to roles and roles to users/principals. Instead of managing thousands of raw per-user permission entries, admins manage meaningful named roles.

```mermaid
flowchart LR
    U1["User Lan"] --> R1["Role: viewer"]
    U2["User Minh"] --> R2["Role: editor"]
    R1 --> P1["reports.read"]
    R2 --> P1
    R2 --> P2["reports.update"]
    R2 --> P3["reports.create"]
```

### Relational Model

Let:

- `U` be the set of users.
- `R` be the set of roles.
- `P` be the set of permissions.
- `UA\subseteq U\times R` be the user–role assignment relation.
- `PA\subseteq R\times P` be the role–permission assignment relation.

Effective permissions for user `u` can be expressed as:

\[
\operatorname{Perm}(u)
=\{p\in P:\exists r\in R,\ (u,r)\in UA\land(r,p)\in PA\}.
\]

This is basic flat RBAC, omitting session activation, role hierarchies, and separation-of-duties constraints.

### Why Is RBAC Easy to Administer?

When a user moves from viewer to editor, admins update **role membership** rather than hunting down individual permissions across every API.

### Role Explosion

Encoding every group, tenant, project, state, and region into separate roles causes explosive growth:

```text
editor-tenant-A-project-1
editor-tenant-A-project-2
editor-tenant-B-project-1
...
```

Prefer **roles for functional capabilities** paired with **attributes/relationships for scope**, rather than minting a role per combination.

### Role Hierarchies and Separation of Duties

Systems may let manager roles inherit staff permissions, provided inheritance obeys policy and avoids unintended privilege creep.

**Separation of Duties (SoD)** splits sensitive workflows—for instance, the person requesting a payment cannot approve it. Checking only that two staff members hold role `finance` is insufficient unless the transaction itself verifies **requester differs from approver**.

## 19. ABAC: Subject, Resource, and Context Attributes

**Attribute-Based Access Control (ABAC)** evaluates policies against trusted attributes of subjects, resources, actions, and environment.

Example policy:

> "Allow document reads when the user belongs to the same tenant, holds read capability, has clearance at or above the document classification, and the document is not under legal hold."

Conceptual expression:

\[
\operatorname{Allow}(u,\mathrm{read},d,c)=
\mathrm{Authenticated}(u)
\land\mathrm{SameTenant}(u,d)
\land\mathrm{HasReadPermission}(u,d)
\land\mathrm{ClearanceOK}(u,d)
\land\mathrm{ContextOK}(c).
\]

### Policy Example

```python
def may_view_document(principal, document, context) -> bool:
    if not principal["authenticated"]:
        return False
    if principal["tenant_id"] != document["tenant_id"]:
        return False
    if "documents.read" not in principal["permissions"]:
        return False
    if document["classification"] > principal["clearance"]:
        return False
    if document["locked"] and not context["legal_exception_approved"]:
        return False
    return True
```

**Important:** this is illustrative pseudocode. `principal` and `document` attributes must come from **trusted stores**, never caller-supplied `tenant_id` or `permissions` in request payloads. Production code also needs type/value validation, missing-field handling, precedence rules, and auditing.

### Benefits and Costs

ABAC captures rich contextual policies beyond simple RBAC, yet:

- Policies can grow harder to read and test.
- Attributes can go stale or mutate mid-flight.
- Attribute sources might lack trust.
- Decision caching introduces stale-grant windows.

Always check **where policy inputs originate and how fresh they are**, not just policy syntax.

## 20. ReBAC: Relationship-Based Access Control

**Relationship-Based Access Control (ReBAC)** derives permissions from **relationships among subjects and resources**, fitting multi-org, group, project, and document hierarchies well.

Example graph:

```mermaid
flowchart LR
    U["User Lan"] -- "member" --> T["Accounting Team"]
    T -- "editor" --> P["Reports Project"]
    P -- "contains" --> D["Document DOC-12"]
```

A policy can permit Lan to edit DOC-12 because Lan is a member of Accounting Team, which holds editor relationship on the project containing DOC-12.

### Not Every Graph Path Grants Permission

Even when `Lan→Team→Project→Document` connects, policy must define **which edge types** propagate rights and how composition works. `follows` or `viewed` edges must never silently confer `editor` rights.

### Handling Relationship Updates

When Lan leaves Accounting Team, effective permissions must update. If services cache team memberships for 10 minutes, Lan retains cached access for that window by design—acceptable lag depends on data sensitivity.

### Combining RBAC, ABAC, and ReBAC

Example:

```text
Allow document.update if:
    user holds general editor capability (RBAC)
    AND user holds editor relationship to parent project (ReBAC)
    AND document.tenant_id == user.active_tenant_id (ABAC)
    AND document.status != "archived" (ABAC)
```

Composed rules must be specified and tested carefully—accidentally flipping `AND` to `OR` can open unintended access.

## 21. PEP, PDP, and Where Policy Is Enforced

Access-control architectures separate two conceptual roles:

- **Policy Enforcement Point (PEP):** intercepts requests and **enforces** allow/deny decisions.
- **Policy Decision Point (PDP):** evaluates policies to produce decisions.

Architectures may also include **Policy Information Points (PIPs)** supplying attributes and **Policy Administration Points (PAPs)** managing policies.

```mermaid
flowchart LR
    C["Caller"] --> PEP["PEP: API/DB boundary"]
    PEP --> PDP["PDP: evaluate policy"]
    PDP --> PIP["Trusted attribute source"]
    PIP --> PDP
    PDP -- "Allow / Deny + obligations" --> PEP
    PEP --> DB[("Data if Allow")]
    PEP --> AUD["Audit event"]
```

### PDPs May Run In-Process or as Separate Services

Not every app needs an external authorization server. Smaller systems benefit from a shared, consistently invoked in-process policy module. As services proliferate, centralized PDPs unify logic while adding **network latency, availability dependencies, and caching concerns**.

### Never Execute Side Effects Before Checking Policy

Broken order:

```text
UPDATE balance
IF authorized(user):
    return success
ELSE:
    return 403
```

Checking permissions after mutation cannot undo committed effects. The PEP must block unauthorized operations **before or atomically with the authoritative write** inside proper transactions.

### Avoid Accidental Fail-Open

If the PDP times out, writing:

```python
try:
    allowed = policy_check()
except Exception:
    allowed = True  # Wrong for protected resources.
```

turns an authorization outage into **complete permission bypass**. Default deny suits sensitive operations; high-availability systems needing fallback must specify **explicitly designed policy caches and outage constraints**.

### Never Confuse Policy Decision with Enforcement

A PDP returning `allow` guarantees nothing if one endpoint forgets to invoke or obey it. Verify enforcement across **every entry point**: HTTP handlers, background jobs, GraphQL resolvers, batch exports, WebSockets, internal CLIs, and DB operations.

## 22. IDOR/BOLA: Accessing Wrong Objects When Only Login Is Checked

**Insecure Direct Object Reference (IDOR)** and **Broken Object Level Authorization (BOLA)** describe flaws where users supply an object identifier to access resources **they are not authorized to touch**. These are among the severest API flaws because requests look completely normal.

### Example

API call:

```http
GET /api/invoices/INV-0027
Authorization: Bearer <token-user-A>
```

The server validates the token and runs:

```sql
SELECT *
FROM invoices
WHERE invoice_id = :invoice_id;
```

Without checking tenant/owner/policy, User A reads User B's invoice merely by supplying a different `invoice_id`. The flaw is **not** guessable IDs; even random UUIDs never substitute for access control.

### Scoping Queries

A tighter query:

```sql
SELECT invoice_id, amount_minor, status
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :authenticated_tenant_id;
```

Here `:authenticated_tenant_id` must originate from server-verified auth/authz context—**never trust a client-supplied `tenant_id`**. Where owner, sharing, or legal-hold rules apply, enforce those too; **same tenant** does not imply blanket visibility.

### Check Read, Update, and Delete Equally

Never guard only `GET`. A user denied reads might still send:

```http
PATCH /api/invoices/INV-0027
DELETE /api/invoices/INV-0027
```

Each action demands its own permission check. Hiding UI buttons never substitutes for server-side enforcement.

### Choosing Between 403 and 404

When a record exists outside the user's rights, some APIs return **403 Forbidden** while others return **404 Not Found** to avoid confirming existence. Stay consistent with your threat model and API contract, avoiding existence leaks via differing error strings, timings, or sibling endpoints.

### Never Mistake Pagination for Authorization

A listing endpoint returning 20 invoices per page **without tenant/owner filtering** leaks data even if the detail endpoint is hardened. Authorization must constrain **every result path**, including search, exports, aggregations, and counts.

## 23. Multi-Tenancy: Shared Infrastructure, Separate Data Boundaries

A SaaS application serves multiple organizations in shared databases or infrastructure. Each organization is a **tenant**. Users may belong to **one or multiple tenants** with different roles in each.

### Three Layers That Must Agree

1. **Subject membership:** in which tenants is the user authorized?
2. **Resource ownership:** which tenant owns the target record?
3. **Action policy:** inside that tenant, does the user hold the required role, relationship, and permission?

Example:

```text
user:42
  tenant:A -> role:admin
  tenant:B -> role:viewer

document:777
  tenant:B
  classification:internal
```

Admin rights in Tenant A **do not grant** admin rights over Document 777 in Tenant B.

### Selecting Active Tenant

UIs may let users switch active workspaces. Validate `active_tenant_id` against **verified memberships and target resources**. Never trust a raw client header `X-Tenant-Id` as proof of admin authority there.

### Database Scoping

Useful pattern:

```sql
UPDATE documents
SET title = :new_title
WHERE id = :document_id
  AND tenant_id = :trusted_tenant_id
  AND owner_user_id = :authenticated_user_id;
```

This illustrates an **owner-only policy**, omitting sharing/RBAC/ABAC. Servers must check affected row counts, run inside transactions, and guard return paths. Large systems can add **Row-Level Security (RLS)** for defense in depth, configuring DB roles, session variables, and connection pools carefully.

### Keep Tenant Context Through the Entire Pipeline

Leaks happen whenever tenant drops out of:

- Cache keys keyed only by `document_id`.
- Search indices lacking tenant filters.
- Overly broad object storage paths or pre-signed URLs.
- Background exports running under service accounts without tenant scoping.
- Queue events missing tenant IDs where consumers apply default context.
- Aggregate metrics or summary reports omitting row filters.

**Tenant boundaries must travel everywhere data goes**, not only primary UI routes.

## 24. Least Privilege, Deny-by-Default, and Separation of Duties

The **principle of least privilege** limits every principal to **only the rights required** to finish its task within defined **scope, duration, and conditions**.

### Service Account Example

Instead of:

```text
service:reporting
role:database-superuser
```

grant:

```text
service:reporting
permission:SELECT on reporting_view scoped to defined tenant/boundary
permission:write strictly to dedicated output prefix
no permission:DELETE transaction tables, ALTER schemas, read secrets
```

If compromised, blast radius shrinks to the granted permissions. Least privilege does not prevent bugs, yet **bounds impact**.

### Time-Bounded Privilege

Engineers resolving an incident may receive **temporary elevated access** through approval workflows with automatic expiry. Audit requester, approver, activation window, and revocation.

### Separation of Duties

In payments:

- Whoever initiates a transfer cannot approve that same transfer.
- Whoever updates payee bank accounts cannot unilaterally approve payouts.
- Infrastructure administrators need not read raw customer business payloads.

Enforce SoD on **live transactions**, not solely in role catalogs. Holding two roles via separate groups must never silently violate SoD.

### Break-Glass Access

Emergencies may warrant monitored emergency access. Protect break-glass paths with **explicit activation criteria, approvals or compensating controls, short expiration, full auditing, and post-event review**—never one permanent shared admin password lacking individual accountability.

## 25. Authorization from OS and Database Up to Business Logic

Controls reinforce one another across layers:

| Layer | Typical Principal | Example Control |
| --- | --- | --- |
| OS / filesystem | UID/GID, process token, ACL | May the process open this file or socket? |
| Network | Connection IP/port/identity per policy | Are connections to the DB port allowed? |
| Transport / TLS | Protocol endpoint/certificate | Is the channel authenticated and confidential? |
| Database | DB user/role, RLS/session context | May this query read specific tables or rows? |
| Application | End user / tenant / role / relationship | May this user view this invoice? |
| Domain transaction | Creator / approver / business state | May this payment be approved now? |

### Lower Layers Do Not Replace Upper Layers

DB user `app_rw` needs `SELECT` on invoices to serve the app. If the API forgets caller checks, **valid DB privileges let the app serve another user's invoice**. Conversely, strict API checks cannot stop an overly privileged leaked DB credential from causing wide damage.

### Defense in Depth

Layering network ACLs, DB roles, views, RLS, and app policies builds depth. Just never make two layers rely on **the same unverified client-supplied claim**—if that claim is forged, both layers fail together.

### Object Storage Permissions

APIs minting pre-signed URLs must authorize access **before generating the URL** and restrict HTTP method, key, and short expiry. Issued URLs act as bearer capabilities; revoking app roles **does not automatically cancel already-issued URLs** unless storage mechanisms support it.

### Background Job Access

Workers lacking live user logins still require service authentication and explicit **work scope**: tenant, object ID, action, and delegated authority. Never treat `"queue message from internal network"` as unconditionally trusted if producers or brokers can be misused.

## 26. TOCTOU, Changing Permissions, and Stale Decisions

**Time Of Check To Time Of Use (TOCTOU)** happens when conditions checked upfront change before effects commit.

Suppose a service:

1. Sees User 42 holds `orders.refund`.
2. Performs 3 seconds of calculation.
3. Meanwhile, an admin revokes User 42's permission.
4. The service commits the refund using the **stale check result**.

Whether this violates policy depends on contract: some systems allow an initially authorized workflow to finish, while others require authority **at commit time**. Specify explicitly.

### Checking Near Commit or Inside Transactions

For actions requiring permission and state consistency at commit time, combine:

- Database transactions and isolation levels.
- Conditional predicates/updates.
- Locking or optimistic version checks.
- DB policies or authorization executed close to authoritative writes.

Example: blocking deletion of documents under legal hold:

```sql
DELETE FROM documents
WHERE id = :document_id
  AND tenant_id = :trusted_tenant_id
  AND legal_hold = FALSE;
```

This guards **object state** atomically at execution; still enforce principal/permission checks at proper boundaries rather than assuming one SQL predicate handles all authz.

### Policy Caches and Stale Permissions

Caching `allow` decisions for 5 minutes:

- Cuts latency and policy-store traffic.
- Yet revoked users remain accepted until cache expiry.

Mitigations include short TTLs, policy-version keys, invalidation events, synchronous re-checks for high-risk actions, or direct PDP calls with clear latency/availability budgets. **No single cache TTL fits everywhere**; trade off latency against revocation lag.

### Auditing Revocation Events

When roles change, log **who changed**, **target account**, **old/new roles** per policy, **reason/ticket**, and effective timestamp—plus define how active tokens and sessions respond.

## 27. Authorization in Code: Avoid Scattered Ad-Hoc Checks

A common anti-pattern scatters differing inline checks across endpoints:

```python
# Endpoint A:
if current_user.is_admin or order.owner_id == current_user.id:
    ...

# Endpoint B:
if current_user.is_admin:
    ...

# Endpoint C:
if current_user:
    ...  # Bug: checks login only.
```

As rules evolve, engineers update Endpoint A while forgetting B and C. Centralize **named, testable policy functions** enforced uniformly across all entry points.

### Conceptual Policy Interface

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    permissions: frozenset[str]
    active: bool


@dataclass(frozen=True)
class Order:
    id: str
    tenant_id: str
    owner_id: str
    status: str


def can_read_order(principal: Principal, order: Order) -> bool:
    if not principal.active:
        return False
    if principal.tenant_id != order.tenant_id:
        return False
    if order.owner_id == principal.user_id:
        return "orders.read_own" in principal.permissions
    return "orders.read_any_in_tenant" in principal.permissions


def can_cancel_order(principal: Principal, order: Order) -> bool:
    return (
        principal.active
        and principal.tenant_id == order.tenant_id
        and order.owner_id == principal.user_id
        and "orders.cancel_own" in principal.permissions
        and order.status == "PENDING"
    )
```

### Limits of Pure Functions

Dataclasses must be populated from **verified trusted data stores**, never raw caller JSON. Pure policy functions evaluate an input snapshot; if state mutates before commit, pair with transactions/synchronization at commit time.

### Test Both Allow and Deny

```python
lan = Principal("u42", "tenant-A",
                frozenset({"orders.read_own", "orders.cancel_own"}), True)
own = Order("OD-1", "tenant-A", "u42", "PENDING")
other = Order("OD-2", "tenant-A", "u99", "PENDING")
foreign = Order("OD-3", "tenant-B", "u42", "PENDING")

assert can_read_order(lan, own)
assert not can_read_order(lan, other)
assert not can_read_order(lan, foreign)
assert can_cancel_order(lan, own)
assert not can_cancel_order(lan, other)
```

Unit tests **never replace integration tests** verifying HTTP handlers, middleware, DB queries, jobs, and caches actually invoke and respect policy.

### From Unit Tests to Property-Based Thinking

High-value invariants:

- If a principal is inactive, **all sensitive permissions fail**.
- No access path lets Tenant A read Tenant B data outside explicit policy grants.
- Holding `read` never implies `delete`.
- Undefined permissions default to deny.
- Legal-hold resources block deletion outside approved exception flows.

Property-based tests generate wide user/role/tenant/state combinations to uncover edge bugs missed by handpicked cases.

## 28. Audit Logs: Why "Logging Every Request" Still Falls Short

**Audit logs** record structured evidence of **security-relevant access and state changes**, answering:

- Who signed in or got rejected?
- Who exported a sensitive dataset?
- Who granted admin privileges to whom, and when?
- Was an action allowed or blocked by which policy?
- During an incident, can we trace a request step by step across services?

A plain web access log like:

```text
2026-11-29T10:00:01Z GET /api/orders/OD-17 200
```

typically **omits** user ID, tenant, policy decision, reason/role, trace ID, and internal state mutations. Useful for ops traffic, insufficient for auditability.

### Audit Events Need a Clear Contract

Depending on use case, fields include:

| Field Group | Example | Notes |
| --- | --- | --- |
| Event ID | Unique UUID/ID | Supports deduplication/reconciliation |
| Event type | `auth.login_success`, `access.denied` | Follow a consistent taxonomy |
| Actor / principal | `user:42`, `service:reporting` | Proven identity source |
| Action | `orders.export` | Business-level verb, not just HTTP method |
| Resource | `order:OD-17` | Avoid logging sensitive payloads |
| Tenant / scope | `tenant-A` | Enforce tenant isolation on logs too |
| Outcome | `allow`, `deny`, `success`, `failure` | Separate decision from execution result |
| Reason / policy version | `POLICY_NO_ACCESS` | Never expose internal policy details publicly |
| Timestamp | UTC + clock source | Not sole proof of distributed causality |
| Correlation | trace/request/message ID | Links steps across distributed services |
| Actor context | app, device class, network zone | Minimize personal data |

### Allow Decision Differs from Operation Success

If policy permits file deletion yet disk I/O fails:

```text
authorization_decision = ALLOW
operation_outcome = FAILED
```

These are distinct facts. Recording only `allowed=true` never proves the change occurred; recording only `success=true` never proves permissions were properly evaluated.

### Avoid Over-Collecting Sensitive Payloads

Logging raw HTTP bodies, queries, cookies, tokens, health records, or card numbers turns audit storage into **a new breach target**. Apply **data minimization** and masking/pseudonymization matched to investigative and legal needs.

## 29. Designing Event Schemas: Who, What, On Which Resource, With What Outcome?

Structured audit events beat free-form text logs for querying, testing, and reconciliation.

Illustrative example (hypothetical data):

```json
{
  "event_id": "evt-10023",
  "event_type": "authorization.decision",
  "occurred_at": "2026-11-29T10:00:01.120Z",
  "recorded_at": "2026-11-29T10:00:01.128Z",
  "service": "orders-api",
  "actor_type": "user",
  "actor_id": "user:42",
  "tenant_id": "tenant-A",
  "action": "orders.read",
  "resource_type": "order",
  "resource_id": "OD-17",
  "decision": "deny",
  "reason_code": "RESOURCE_NOT_IN_SCOPE",
  "policy_version": "2026-11-22.3",
  "trace_id": "trace-example-77",
  "request_id": "req-example-17"
}
```

### Distinguish Two Timestamps

- `occurred_at`: timestamp when the source emitted the event.
- `recorded_at`: timestamp when the collector/store ingested it, possibly on another node.

Across distributed hosts, network lag, queues, and clock skew shift these values. Never infer strict causality merely from a smaller `occurred_at`.

### Stable IDs and Privacy

`actor_id` should remain stable across audit trails, while log viewers need not automatically read full personal profiles. Where strict privacy applies, use pseudonymous references resolvable only under elevated investigative permissions.

### Designing Outcomes Accurately

Example role-grant audit:

```text
event_type = "iam.role_grant"
actor_id = "admin:7"
target_principal_id = "user:42"
role = "reports-editor"
tenant_id = "tenant-A"
operation_outcome = "success"
authorization_decision = "allow"
approval_reference = "ticket-281"
```

This captures a **privilege mutation**, not merely `HTTP POST 200`. Multi-stage approvals should emit distinct states—**requested, approved, applied, revoked**—never logging granted before propagation completes.

### Audit Records Require Provenance and Integrity

Valid JSON events can still be forged if producers go unauthenticated, clocks are altered, or log collectors trust open endpoints. Protect **source identity, integrity, write ACLs, and ingestion paths**.

## 30. Audit Pipelines: From Application to Durable Storage

A typical audit ingestion pipeline:

```mermaid
flowchart LR
    A["API / Auth service / Database"] --> E["Structured audit events"]
    E --> Q["Collector / Message pipeline"]
    Q --> S[("Audit storage")]
    S --> D["Search / Detection"]
    S --> R["Review / Investigation"]
```

Questions to resolve:

1. Are events emitted **before or after** commit?
2. If collectors are down, does the app **block, durably buffer, or drop events**?
3. Can events be **lost, delayed, or duplicated**?
4. Who may **write, read, delete, or alter retention**?
5. Do audit failures halt business actions, under which policy?

### Emitting Events Before Commit Causes Phantom Audits

Logging `payment.completed` before a DB rollback leaves audit records claiming a non-existent payment succeeded. Distinguish `payment.attempted`, `payment.authorized`, and `payment.committed`, aligning completion events with **true commit points**.

### Transactional Outbox

A common pattern writes **business state** and an **outbox event** in one DB transaction, after which a relay publishes events downstream. This closes the gap between DB commits and missing audit emission. Publishers/consumers can still retry and produce **duplicates**, requiring deduplication and explicit delivery semantics.

### Mandatory Audit Guarantees

For critical operations, policy may require **blocking execution if durable audit persistence fails**. Other paths allow continuing via local durable buffers plus urgent alerts. No universal fail-open/fail-closed rule suits all events—classify by impact and audit requirements.

### Separate Audit Store Privileges from Application Writers

If an app process can **freely edit or delete** its own audit entries, post-compromise forensics fail. Isolate writer vs. reader/admin roles using **append-only / deletion-restricted** stores with explicit retention and backup workflows.

## 31. Protecting Privacy in Logs and Designing Retention

Audit logs link people to actions, objects, and timestamps. Despite serving security, audit archives themselves constitute **sensitive datasets**.

### Data Minimization

Ask **which fields are genuinely needed**:

- Need order ID to trace the event, or full street address too?
- Need stable principal ID, or full name and email on every line?
- Need authorization decision, or the entire bearer token?
- Need exact GPS coordinates, or coarse network zone / region?

Generally, **omit credentials, tokens, cookies, passwords, OTPs, recovery secrets, full payment details, and raw personal contents** unless strictly justified under tight access controls.

### Redaction at the Source

Logging middleware must never dump full login headers or bodies by default:

```text
BAD:
POST /login body={"email":"...","password":"my-secret"}
Authorization: Bearer abc...

BETTER:
event=auth.login_failed
principal_ref=account:42
request_id=req-17
reason_code=INVALID_CREDENTIAL
credential_fields=OMITTED
```

Never rely solely on masking in a log-viewer UI when raw secret bytes **already hit aggregators and backups**.

### Retention and Access Policy

Policies should define:

- Allowed **purposes** for writing and reading.
- **Retention durations** matching business and legal duties.
- Authorized **roles** to search, view, or export logs.
- Encryption, key handling, and retrieval procedures.
- How user deletion requests align with legal and technical constraints.
- **Legal hold** rules and exceptional access gates.

Never declare one fixed day count valid everywhere; align retention with **applicable laws and organizational requirements**.

### Restricting Search and Export

Permission to inspect Tenant A's audit logs must never grant exports of Tenant B's logs. **Queries and exports against audit logs** themselves warrant auditing: who inspected security telemetry, when, and why.

## 32. Integrity and Tamper-Evident Logging

During investigations, a critical question is: **were logs altered or deleted?**

### Log Integrity Measures

Key practices:

- Restrict write access strictly to authorized emitters.
- Remove delete and retention-edit privileges from app writers.
- Ship logs promptly to segregated centralized storage and backups.
- Monitor for unexpected sequence gaps in event streams.
- Leverage **append-only / WORM** storage where supported and warranted.
- Verify integrity, authenticate emitters, and reconcile across independent checkpoints.

### Conceptual Hash Chains

A hash-linked chain computes:

\[
h_i = H(h_{i-1}\Vert \mathrm{canonical}(event_i)).
\]

where `H` is a suitable hash function, `canonical(event_i)` is a deterministic byte serialization, and `\Vert` is byte concatenation. Altering an earlier record while preserving chain verification against an **independent trust anchor** exposes tampering.

### Limits of Hash Chains

If an attacker can edit **all events, all hashes, and the final checkpoint** stored together, they can recompute a valid chain from scratch. Thus, standalone hash chains **do not guarantee immutability**.

Stronger tamper evidence requires:

- Anchoring checkpoints in an external/independent trust domain.
- Signatures/MACs using separately managed keys.
- Monotonic sequence numbers detecting truncation or gaps.
- Periodic verification and source/time integrity controls.

### Signatures Differ from Secrecy

Signatures authenticate origin and integrity under key/algorithm assumptions without hiding plaintext. Signed logs still leak sensitive info if over-shared.

### Audits Do Not Replace Backups

Logs record who deleted a document, whereas **restoring content** requires backups, version history, or authoritative archives. Conversely, backups alone don't tell who triggered an incident.

## 33. Distributed Clocks, Trace IDs, and Limits of Log Ordering

Across multiple servers, nodes stamp local clocks. If Clock A runs ahead of Clock B, sorting by `occurred_at` shows:

```text
10:00:00.015Z  B receives request
10:00:00.025Z  A sends request
```

This does not prove B received before A sent. Distinguish **physical timestamps** from **happens-before (send-before-receive)** causal order, accounting for clock drift, queues, and logging latency.

### Linking Events with Correlation IDs

```text
trace_id: tr-202
request_id: req-88

A: authn.verified (principal=user:42)
A: authz.allow (orders.read, OD-17)
A: downstream.request (to invoice service)
B: downstream.received (request=req-88)
B: invoice.read.succeeded
A: http.response.sent
```

Causal sequence follows **RPC linkage, request/message IDs, and local execution order** even across skewed clocks. Traces stitch spans together, yet **trace IDs do not verify DB commits** or deliver exactly-once semantics.

### Distinguishing Event Timestamps

Audit records may include service `occurred_at` and collector `ingested_at`. Know which to rely on for:

- Investigating when a user triggered an action.
- Measuring ingestion pipeline delay.
- Spotting late-arriving logs.
- Ordering state transitions via business version numbers or commit logs.

Never assume `ingested_at` reflects exact origin time under queue lag, nor use wall-clock `occurred_at` as a strict global commit order without synchronized guarantees.

### Corroboration Rules

When auditing sensitive mutations, correlate:

1. Application policy-point events.
2. Transaction/DB audit trails or commit/version metadata.
3. Idempotency and correlation IDs.
4. Token and role change logs.
5. Clock sync telemetry, ingestion lag, and drop metrics.

**A single log line rarely settles** a complex distributed incident.

## 34. Anomaly Detection and Audit-Driven Response

Audits deliver operational value only when signals are **analyzed** and backed by clear response workflows.

### Signals Worth Monitoring

| Signal | Potential Reason to Investigate | Do Not Jump to Conclusion |
| --- | --- | --- |
| Login failure spike | Credential stuffing, broken client config | Every failure is malicious |
| Mass MFA resets | Compromise, broken process, support wave | Every reset is unauthorized |
| After-hours admin role grant | Privilege escalation or emergency patch | Timestamp alone proves malice |
| Abnormal data exports | Exfiltration or new batch job | Every export is a breach |
| Burst of API policy denies | Client bug, scanning, bad deploy | Definitely a hacker |
| Sudden log silence | Broken collector, outage, bypass | Nothing happened |
| Token used from odd context | Token theft, mobile roaming, NAT/VPN | Different IP proves theft |

### Alerts Need Context

A naive rule like "5 failed logins in 10 minutes" triggers false alarms on typos and lets attackers trigger account-lockout DoS. Combine **rates, blast radius, surrounding behavior, account tier, and risk impact**.

### Which Events Warrant Priority?

- Role/permission changes on privileged accounts.
- Edits to IdP, MFA, SSO, or signing key configs.
- Disabling auditing or changing retention/collectors.
- Sensitive data access outside baseline scope.
- High-volume authz denials or enumeration across resource IDs.
- Authentications from anomalous devices/contexts per policy.

### Incident Response

Investigations typically follow **detect → verify → contain → eradicate → recover → postmortem**. Audit logs supply evidence rather than automatic prevention. Weigh collateral impact before auto-revoking tokens, locking accounts, or blocking IPs so automated responses do not trigger larger outages.

## 35. Case Study 1: Invoice API and Cross-Tenant IDOR

Suppose a SaaS app serves Tenants A and B. User `u42` belongs to Tenant A and may view A's invoices.

### Vulnerable API Version

```python
# Pseudocode: DO NOT deploy in production.
def get_invoice_bad(request, invoice_id):
    if not request.user.is_authenticated:
        return {"error": "login required"}, 401
    invoice = db.get_invoice(invoice_id)
    return invoice.to_dict(), 200
```

The bug: the server verifies authentication only, omitting **which tenant owns the invoice** and whether the user holds access to that invoice.

### Better-Controlled Design

```python
def get_invoice_conceptual(principal, invoice_id):
    if principal is None or not principal.active:
        raise AuthenticationRequired()

    # Repository accepts only trusted tenant from verified auth context.
    invoice = repo.find_invoice(
        invoice_id=invoice_id,
        tenant_id=principal.active_tenant_id,
    )
    if invoice is None:
        raise NotFoundOrNotVisible()

    if not policy.can_read_invoice(principal, invoice):
        audit.record("invoices.read", invoice.id, "deny")
        raise Forbidden()

    audit.record("invoices.read", invoice.id, "allow")
    return invoice.to_public_dto()
```

This **conceptual** snippet highlights boundaries rather than standalone runnable Python (helper classes aren't defined here). Production systems add transactions, audit-failure handling, input validation, concurrency controls, and matching authorization across **all alternate read paths**.

### Why Scope the Query Upfront?

If a repository fetches any tenant's invoice globally and logs its details on denial, the app has already **loaded and exposed cross-tenant fields** in logs or metrics. Early query scoping minimizes unnecessary data handling while still pairing with domain authorization.

### Minimum Test Suite

| Test | Expected Outcome |
| --- | --- |
| u42 reads permitted invoice in A | 200 with minimal allowed DTO fields |
| u42 reads invoice in B | Denied without disclosing content |
| u42 deletes invoice A holding only read | Denied |
| Disabled user reuses old session | Denied per policy |
| Cross-tenant search/export | Zero cross-tenant records returned |
| Auditing verified | Captures actor/action/outcome without secrets |

### Audit Policy Changes Too

Support staff might receive temporary permission to view Tenant A invoices during a ticket. Audit **grant reason, approver, validity window, individual accesses, and revocation**. A bare `GET 200` line cannot prove access matched a valid support justification.

## 36. Case Study 2: Two-Person Approval for Admin Privilege Grants

An organization mandates that granting `billing-admin` requires **requester ≠ approver** and a finite expiration window.

### Workflow State Machine

```mermaid
flowchart LR
    A["REQUESTED"] --> B{"Valid approver != requester?"}
    B -- "No" --> R["REJECTED"]
    B -- "Yes" --> C["APPROVED"]
    C --> D["APPLIED"]
    D --> E["EXPIRED / REVOKED"]
```

### Enforcing Separation of Duties

Example policy:

```text
approval.allowed if:
    actor authenticated at required assurance level
    AND actor holds permission "roles.approve"
    AND actor.id != request.requester_id
    AND request.status == "REQUESTED"
    AND request.target_role sits within actor's approval scope
    AND all approval/policy constraints hold
```

Even broad admins must not silently bypass `actor.id != requester_id` when SoD is an invariant.

### Transactions and Races

Two approvers acting concurrently on one request can race. Enforce **conditional state transitions / version checks inside transactions**, never reading status separately before updating.

### Workflow Auditing

Record distinct events per transition:

- `role_grant.requested` with requester, target, role, justification/ticket.
- `role_grant.approved` with approver and policy outcome.
- `role_grant.applied` once access actually takes effect downstream.
- `role_grant.revoked` or `expired` upon removal.

When downstream propagation is asynchronous, `APPROVED` **does not equal** `APPLIED`. Track request IDs, controlled retries, and reconciliation across states.

## 37. Case Study 3: Suspected Session/Token Compromise

A user reports suspicious account activity. Telemetry shows concurrent sessions from differing contexts alongside data export requests.

### Never Conclude from IP Alone

IPs shift across cellular roaming, NAT, VPNs, and proxies. Two distinct IPs never definitively prove takeover—rather treat IP changes as **one risk signal** combined with timing, device metadata, action sensitivity, and session history.

### Investigation Flow

```mermaid
flowchart TD
    S["Detect suspicious activity"] --> V["Verify events and actor"]
    V --> C["Assess affected token/session scope"]
    C --> R["Revoke, lock, or step-up per risk policy"]
    R --> K["Rotate credentials/keys as needed"]
    K --> A["Reconcile accesses, audit, and investigate"]
    A --> F["Restore account and prevent recurrence"]
```

### Key Decision Questions

1. Which credential leaked: password, session ID, access token, refresh token, or API key?
2. What audience, scope, and lifetime does the token hold?
3. How do resource servers enforce revocation?
4. Should other benign sessions stay active or terminate too?
5. Could the attacker have **exfiltrated data** prior to revocation?
6. Who may inspect investigative audit logs, and how are sensitive log fields shielded?

### Password Changes Do Not Automatically Revoke All Tokens

Depending on architecture, active sessions and refresh tokens can outlive password updates. Incident runbooks must specify exactly which sessions, refresh tokens, and device grants reset upon password change, plus maximum revocation lag.

### Illustrative Audit Entry

```json
{
  "event_type": "session.revoked",
  "actor_id": "security-operator:9",
  "target_principal_id": "user:42",
  "session_ref": "session-ref-7",
  "reason_code": "SUSPECTED_COMPROMISE",
  "ticket_ref": "INC-204",
  "outcome": "success",
  "trace_id": "trace-incident-7"
}
```

Never log raw secret session IDs; emit a safe **correlatable reference**. Protect revocation and audit APIs under dedicated privileges.

### Key Lesson

Alerts are starting signals, not verdicts—yet **responses must stay disciplined and bounded**. Ensure you can trace issued credentials, revoke them everywhere needed, and reconstruct sensitive actions taken during exposure.

## 38. Case Study 4: Bulk Data Export and End-to-End Auditing

A support specialist holds permission to view select customer profiles. They now request exporting a 100,000-row CSV for operational work.

### Why Read Permission Is Insufficient

**Reading single records** vs. **bulk exporting** carry vastly different risks:

- Mass data exfiltration scale.
- Uncontrolled local files landing on laptops.
- Export files outliving the original session.
- Risk of mixing multiple tenants or excessive sensitive columns.

Require a dedicated **`customers.export` permission**, checking purpose/ticket justification, quotas, step-up MFA, and strict field allowlists.

### Illustrative Pipeline

```mermaid
flowchart TD
    U["User requests export"] --> A["Authenticate + authorize export"]
    A --> B["Persist export job with scope and ticket"]
    B --> Q["Queue job with trusted principal/tenant context"]
    Q --> W["Worker verifies service identity and job scope"]
    W --> D[("Tenant/field-scoped DB query")]
    D --> F["Write protected, expiring artifact"]
    F --> E["Mark job READY and audit"]
    E --> L["Re-verify permission before issuing download link"]
    L --> C["Client downloads over protected channel"]
```

### Two Authorization Checkpoints

1. **At request time:** may the caller initiate an export with this scope?
2. **At download time:** is the caller still authorized to fetch the artifact, and is the job valid?

If permissions are revoked after job completion but before download, policy must dictate disabling access rather than assuming "anyone holding an earlier URL keeps permanent access."

### Milestone Auditing

| Event | Timing | Key Metadata |
| --- | --- | --- |
| `export.requested` | Request accepted | actor, tenant, filter scope, ticket |
| `export.authorized` | Policy evaluated | action, policy version, outcome |
| `export.started` | Worker begins | job ID, worker identity |
| `export.completed` | Artifact ready | row count, artifact reference, integrity metadata |
| `export.downloaded` | Download observed | user/session, artifact, timestamp |
| `export.expired` | Artifact purged/disabled | lifecycle and retention |

Never dump all 100,000 exported rows into the audit log—turning the audit store into an **uncontrolled sensitive data replica**.

### CSV Formula Injection and Output Formatting

When exported CSV fields contain user-editable text, guard against spreadsheet clients interpreting cells as formulas. This is a **data-serialization issue**, independent of download authorization.

### Define What "Downloaded" Means

Logging "download completed" immediately after writing bytes to a socket does not prove the client saved or opened the file if connections drop mid-transfer. Name events truthfully for what the server observed—such as `download_response_started`, `bytes_sent`, or explicit client confirmation where grounded.

### Key Lesson

Safe bulk exports combine **risk-differentiated permissions, preserved job identity, scoped queries, expiring artifacts, safe file encoding, and honest milestone auditing**.

## 39. Common Misconceptions

### "Valid login means access to every resource"

No. Authentication provides identity/session context per contract. Authorization governs **specific actions on specific resources in specific contexts**.

### "A username in the request proves identity"

No. Callers can supply any username, `user_id`, or email. Trust principals strictly from **verified authentication mechanisms**.

### "Admin in Tenant A equals admin in Tenant B"

No. Roles require **tenant scoping** and validation against target resources.

### "Hiding the Delete button in the UI suffices"

No. APIs remain directly callable; enforce policy at trusted server boundaries.

### "Hard-to-guess IDs replace object authorization"

No. Random UUIDs reduce enumeration while leaving resources exposed to anyone learning the ID.

### "Holding scope `orders:read` grants access to every order"

No. Token scopes do not replace owner, tenant, and object-level checks.

### "TLS server authentication handles user authorization"

No. TLS secures transport and endpoints; application rules remain a separate layer.

### "Fast salted SHA-256 is optimal for passwords"

Not by default. Passwords demand slow memory-hard **password KDFs** like Argon2id or approved equivalents.

### "Salts must be kept secret"

Salts are normally **public per-record random values**. Peppers add optional external secrecy.

### "All MFA methods resist phishing equally"

No. TOTP/SMS codes can be phished/replayed in real time; FIDO/WebAuthn cryptographically bind assertions to origin/RP ID.

### "Passkeys eliminate authorization"

No. Passkeys verify identity strongly; servers still verify roles, resources, tenants, and actions.

### "`HttpOnly` makes XSS harmless"

No. XSS still acts on the DOM and triggers authenticated requests inside the user's session even without reading cookies.

### "`SameSite` replaces all CSRF defenses"

No. Evaluate browser/flow subtleties and pair with CSRF tokens, `Origin` checks, and safe HTTP methods.

### "Base64-encoded JWT payloads are unreadable"

No. Base64url is public encoding; signatures protect integrity without hiding claims.

### "Decoding JWT JSON verifies the token"

No. Explicitly verify signature, allowlisted algorithms, issuer, audience, timestamps, and policy.

### "JWTs revoke instantly upon logout"

No. Self-contained tokens remain valid until expiry unless backed by revocation lists, short lifetimes, key rotation, or permission versions.

### "OAuth access tokens prove user login like ID tokens"

No. OAuth delegates resource access; OIDC ID tokens provide relying-party authentication proofs with dedicated rules.

### "API keys identify individual human actors"

Not necessarily. Keys identify client apps/services; shared keys collapse individual accountability.

### "mTLS grants a service access to every tenant"

No. Service authentication never replaces operation, tenant, and delegation authorization.

### "Plain RBAC captures every owner, tenant, and time constraint"

Flat RBAC maps roles to permissions. Dynamic resource/context constraints often need ABAC, ReBAC, or supplemental policy logic.

### "More granular roles always ease administration"

No. **Role explosion** creates brittle, unmaintainable policy sprawl prone to over-privileging.

### "ACLs and capabilities are identical"

No. ACLs attach permissions to objects by subject; capabilities grant unforgeable authority tokens/references with distinct revocation and delegation traits.

### "PDP returning `allow` guarantees execution succeeds"

No. PEPs must enforce decisions, and downstream DB/OS writes can still fail. **Decision** differs from **outcome**.

### "Fail open during policy outages to cut downtime"

Dangerous vulnerability. Default deny or explicitly risk-reviewed fallback/caching must follow policy—never blindly grant access on errors.

### "Tenant filtering covers all permissions"

No. Inside one tenant, ownership, roles, classification, state, and specific actions still govern access.

### "DB Row-Level Security replaces application authorization"

No. RLS hardens DB row access while workflows, non-DB assets, delegation, and connection-pooling bugs still require app-layer checks.

### "Check permissions once upfront and proceed forever"

Unsafe when policies demand commit-time validity or quick revocation. Handle stale caches and TOCTOU explicitly.

### "Access logs of every HTTP request suffice as audits"

No. Raw HTTP logs miss principals, target context, policy versions, outcomes, and privilege mutations.

### "Audit event `allow` proves the action committed"

No. `allow` tracks authorization decisions; operations can still roll back or fail.

### "UTC timestamps prove exact cross-server causality"

No. Clocks drift; rely on correlation IDs plus RPC/transaction/message ordering.

### "Hash chains prevent attackers from deleting logs"

No. Attackers controlling both logs and final hashes can recompute chains; pair with independent trust anchors and restricted deletion.

### "Logging maximum sensitive payload details helps forensics"

No. Over-logging turns audit stores into token and PII leak risks; enforce minimization and access restrictions.

### "An alert means an active breach is confirmed"

No. Alerts signal conditions needing triage alongside false positives and broader evidence.

### "Password resets automatically revoke every session"

Not unless explicitly engineered across session stores and refresh tokens.

### "`export.completed` means the user read the file"

No. Record what the server actually observed rather than assuming client-side file handling.

### "Audit stores sharing admin rights with apps remain immutable"

No. Shared privileges let compromised apps tamper with logs; isolate audit storage rights and retention.

## 40. Practice Exercises

Work through every problem before reading solutions. Specify **subject, action, resource, context, trust source, and observed state** in your answers, distinguishing protocol properties from specific implementations.

**Exercise 1 — AAA.** An employee signs in, opens a report without deleting it, and every export gets logged. Map each piece to authentication, authorization, and auditing.

**Exercise 2 — Identity.** An API receives `GET /me?user_id=99` from a browser with no valid session or token. Should it treat the caller as User 99? Why?

**Exercise 3 — Principals.** A user clicks an action routed through a web app to a reporting worker running under a service account. The database sees `db_user=reporter`. Did the DB authenticate the end user? What context is needed?

**Exercise 4 — Passwords.** Why avoid storing plaintext passwords or plain fast SHA-256 hashes? What roles do salts and password KDFs play?

**Exercise 5 — Salts.** Two users share the exact same password. With unique random salts per record, will their password verifiers match? Must salts stay secret?

**Exercise 6 — Login attacks.** A login endpoint permits 100,000 attempts/minute and reveals whether a username exists. Name at least three risks and three defensive control groups.

**Exercise 7 — MFA.** Why do real-time phished TOTP codes remain risky? How do WebAuthn/passkeys resist phishing?

**Exercise 8 — Account recovery.** An account uses passkeys, yet MFA resets require only easily guessed security questions. Where is the weak link?

**Exercise 9 — Session fixation.** Why rotate session IDs right after login or privilege elevation?

**Exercise 10 — Logout.** The client deletes its local session cookie, yet the server keeps honoring a stolen copy of the session ID. Did logout revoke credentials server-side?

**Exercise 11 — Cookies.** Explain `Secure`, `HttpOnly`, and `SameSite`. Can any single flag replace server authorization?

**Exercise 12 — CSRF/XSS.** Another site triggers an email-change POST while the victim's browser attaches session cookies; what risk is shown? What if untrusted input executes script inside the genuine page?

**Exercise 13 — Bearer tokens.** Why keep access tokens out of URLs and logs? Does scope `orders:read` permit reading everyone's orders?

**Exercise 14 — JWT.** Code Base64url-decodes a payload and sees `sub=user:42`. Is that enough to trust identity and grant access? What checks are required?

**Exercise 15 — Audience.** A token issued for `aud=photos-api` is presented to `payments-api`. How must the resource server respond under an audience-enforcing contract?

**Exercise 16 — Revocation.** A user is suspended while holding a self-contained JWT valid for 20 more minutes. If APIs validate only signatures and `exp`, what risk remains?

**Exercise 17 — OAuth/OIDC.** Contrast the purpose of an OAuth access token vs. an OIDC ID token, and state what threat PKCE addresses.

**Exercise 18 — Service auth.** A worker proves identity via mTLS. Does that entitle it to read every tenant? Name two extra checks needed.

**Exercise 19 — Access matrix.** A user holds `reports.read` without `reports.delete`. Can delete be inferred from read? Why track actions explicitly?

**Exercise 20 — RBAC.** A user receives role `viewer` carrying `documents.read`. Trace user–role–permission mapping and state one limit of pure RBAC.

**Exercise 21 — ABAC.** User and document share the same tenant and user has read capability, yet document classification exceeds user clearance. Under an `AND` policy, what is the decision?

**Exercise 22 — ReBAC.** Lan belongs to Team K, Team K is editor on Project P, and Document D sits in P. Which edge semantics must policy define before granting Lan update rights on D?

**Exercise 23 — PDP/PEP.** The PDP returns `DENY`, yet the controller ignores it and writes the DB. Where is the failure? Should PDP timeouts default to `ALLOW`?

**Exercise 24 — IDOR.** Logged-in Lan swaps `invoice_id` to inspect Minh's invoice. Where should fixes and tests target? Do unguessable UUIDs suffice instead of authz?

**Exercise 25 — Multi-tenant.** User holds admin in Tenant A and viewer in Tenant B. May they delete Tenant B documents using A's admin role?

**Exercise 26 — List/export.** Detail routes filter by tenant properly, whereas `/export` omits the tenant check. Is IDOR/BOLA resolved?

**Exercise 27 — RLS.** The DB enforces Row-Level Security. Does the API still need business authorization? Give two reasons.

**Exercise 28 — Least privilege.** A reporting worker only reads one view and writes to one output bucket prefix. Are DB superuser and global bucket delete rights appropriate?

**Exercise 29 — SoD.** The requester of a fund transfer also holds `finance`. Should they approve their own transfer if policy enforces two-person SoD?

**Exercise 30 — TOCTOU.** Cancellation checks passed, then the order transitioned to `SHIPPED` before commit. Is the initial check enough? Suggest a DB guard.

**Exercise 31 — Policy caches.** A revoked role keeps passing due to a 10-minute `ALLOW` cache. Identify the problem and key design trade-offs.

**Exercise 32 — Audit events.** Policy returned `ALLOW`, yet the DB transaction rolled back. How should `decision` and `operation_outcome` be logged truthfully?

**Exercise 33 — Audit schema.** List at least eight metadata fields helpful for auditing a sensitive document read without recording document contents.

**Exercise 34 — Clocks.** Service B's log timestamp precedes Service A's despite B handling an RPC from A. Can we conclude B acted first? What fields establish sequence reliably?

**Exercise 35 — Privacy.** Should systems log full request bodies for login, MFA resets, and exports? Why or why not?

**Exercise 36 — Tamper evidence.** Logs maintain `h_i = H(h_{i-1} || event_i)`, yet one admin can edit all stored logs and the final hash. Is this chain self-protecting?

**Exercise 37 — Alerts.** 500 failed logins hit one account across many IPs within 5 minutes. Beyond an attack, name benign causes and measured triage steps.

**Exercise 38 — Role-grant case study.** A role request reaches `APPROVED`, yet the sync worker has not provisioned downstream access yet. Should audits emit `APPLIED`? What controls ensure consistency?

**Exercise 39 — Export case study.** An export job finishes, then the requester's permissions are revoked prior to download. Should old download URLs still succeed? List required checkpoints.

**Exercise 40 — Integrated design.** Design protections for `GET /orders/{id}` and `POST /orders/{id}/refund` in a multi-tenant SaaS: authn, authz, state checks, idempotency, auditing, and revocation rules.

## 41. Solutions and Explanations

### Exercise 1 — AAA

**Authentication:** validating login credentials to establish staff identity. **Authorization:** allowing report reads while denying deletion. **Auditing:** recording export events with reconciliation metadata. Remember an allow decision does not guarantee operation completion.

### Exercise 2 — Identity

**No.** `user_id=99` is caller-supplied and provides zero proof of identity. Derive principals solely from verified sessions, tokens, or certificates before evaluating access.

### Exercise 3 — Multiple Principals

**Cannot conclude** the DB authenticated the end user. The DB sees the worker's service credential; propagate trusted user/tenant/delegation context across verified boundaries and enforce permissions before querying. OS/DB principals differ from end-user identity.

### Exercise 4 — Password Storage

Plaintext passwords expose secrets directly upon DB leaks. Plain SHA-256 computes too quickly for low-entropy user passwords, permitting cheap offline brute forcing. Use **purpose-built password KDFs** like Argon2id with suitable salts and cost factors—never custom hash schemes.

### Exercise 5 — Salts

Unique random per-record salts yield **distinct verifiers** even for identical passwords, hiding password reuse and defeating simple precomputed lookup tables. Salts **need not stay secret**; uniqueness, sufficient length/randomness, and per-record separation matter. Peppers add optional external secrecy.

### Exercise 6 — Login Attacks and Enumeration

Risks: automated password guessing, credential stuffing, account enumeration, and lockout DoS. Defenses: multi-signal rate limiting/throttling, phishing-resistant MFA, hardened recovery/OTP flows, non-enumerating public responses, and anomaly monitoring. Hard lockouts after few failures invite denial-of-service abuse.

### Exercise 7 — MFA and Passkeys

TOTP codes can be harvested by phishing proxies and replayed within their validity window. WebAuthn/FIDO pairs asymmetric challenge signatures with **relying-party ID and origin binding**, blocking relayed credential phishing. Device lifecycle, recovery, and post-login authz remain vital.

### Exercise 8 — Recovery

**Account recovery becomes the weakest link.** Resetting MFA via guessable security questions bypasses passkeys completely. Match recovery assurance to account sensitivity using stronger verification, notifications, cooling-off delays, or extra checks.

### Exercise 9 — Session Fixation

If a pre-login ID persists post-authentication, an attacker who planted/knew that ID inherits an authenticated session. **Rotate/regenerate session identifiers** upon authentication and privilege changes.

### Exercise 10 — Logout

**No**, if the server still accepts stolen IDs. Deleting client cookies only stops that browser sending them; invalidate sessions/tokens server-side so copied credentials fail immediately.

### Exercise 11 — Cookie Attributes

`Secure` limits delivery to secure connections; `HttpOnly` blocks routine JS reads; `SameSite` curtails select cross-site attachments. None **replaces resource authorization**, stops all XSS harm, or eliminates all CSRF variants alone.

### Exercise 12 — CSRF vs. XSS

Cross-site email-change requests piggybacking automatic browser cookies point to **CSRF**. Untrusted data executing scripts inside the genuine origin points to **XSS**. Mitigate respectively with CSRF tokens / Origin checks / SameSite and context-aware output encoding / safe DOM APIs / CSP, plus server-side authz.

### Exercise 13 — Bearer Tokens and Scopes

Bearer credentials grant authority to whoever holds them; URLs and logs persist, replicate, and expose secrets. `orders:read` covers only API capability scope—servers must still enforce **ownership, tenant, and record context**, never exposing everyone's orders.

### Exercise 14 — JWT Validation

**Insufficient.** Decoding is not verifying. Check **signature, allowlisted algorithm, trusted key**, issuer, audience, token type, `exp`/`nbf`/`iat`, revocation state, scope, and resource authorization. `sub=user:42` is untrusted until verified.

### Exercise 15 — Audience Mismatch

`payments-api` must **reject** tokens issued for `aud=photos-api`. Validly signed tokens must never cross unintended service audiences, preventing token substitution / confused-deputy abuse.

### Exercise 16 — JWT Revocation

Checking only signatures and `exp` leaves a revoked user active for up to ~20 minutes here. Decide revocation architecture—**revocation lists, permission version stamps, introspection, or shorter TTLs**—balancing latency, availability, and revocation lag.

### Exercise 17 — OAuth, OIDC, PKCE

OAuth access tokens authorize calling **resource servers within scope/audience**. OIDC ID tokens authenticate users to **relying parties** with dedicated claim checks. PKCE cryptographically ties code exchange to the originating client's verifier, blocking intercepted authorization code theft under applicable threat models.

### Exercise 18 — mTLS Does Not Grant Universal Access

**No.** mTLS authenticates transport identities per trust policy without granting cross-tenant business rights. Enforce **service-level permissions**, **tenant/resource scoping**, and **delegated user authorization** when acting on a user's behalf.

### Exercise 19 — Access Matrices

No. `read` and `delete` are **distinct actions** carrying different risk. Granular actions express least privilege cleanly and enable crisp allow/deny tests.

### Exercise 20 — RBAC

User maps to `viewer`, and `viewer` holds `documents.read`, granting read rights within policy scope. Pure flat RBAC **lacks resource ownership, tenancy, classification, time, or state context**—pair with ABAC, ReBAC, or policy rules.

### Exercise 21 — ABAC

**Deny.** Under an `AND` policy, failing `classification <= clearance` makes the entire expression false regardless of tenant or functional permission. Exceptions require explicit design, approval, and separate tests.

### Exercise 22 — ReBAC

Policy must explicitly specify that **membership in Team K** plus `Team K editor Project P` **propagates editor rights** to Document D inside P, alongside inheritance, tenant boundaries, and document-state constraints. Arbitrary graph paths do not imply access; only explicitly allowed edge compositions do.

### Exercise 23 — PDP/PEP

Failure sits in **enforcement**: the PEP/controller ignored `DENY`. Defaulting to `ALLOW` on PDP timeout creates severe bypasses on protected data; define **fail-closed defaults or explicit bounded policy caches**, never opening gates blindly during policy outages.

### Exercise 24 — IDOR/BOLA

Enforce ownership/tenant/policy checks at **API resource boundaries and data queries**, not merely login status. Unguessable UUIDs never replace authz. Test swapped IDs across detail, list, search, export, write endpoints, and alternate stores.

### Exercise 25 — Tenant Scoping

**No.** Tenant A admin rights carry no weight inside Tenant B, where the user is only a viewer lacking `delete` permission on that document. Enforce tenant-scoped role resolution per request.

### Exercise 26 — Unscoped Exports

**Still vulnerable.** `/export` exposes bulk records cross-tenant despite hardened detail routes. Enforce identical authorization scoping across search, list, count, export, batch jobs, and caches.

### Exercise 27 — RLS Plus Application Authorization

**Yes.** RLS enforces row policies at the DB connection level, yet APIs must govern workflows (approvals/refunds), off-DB stores (object storage), service delegation, and domain state transitions—plus connection-pooling or session-variable bugs can weaken RLS. Maintain defense in depth.

### Exercise 28 — Least Privilege

**No.** Superuser DB access and global bucket deletion far exceed reporting needs and magnify blast radius. Grant read access solely to approved views/tables, write access strictly to the dedicated output prefix, short-lived credentials, and restricted secret access.

### Exercise 29 — Separation of Duties

**No** if policy requires requester ≠ approver. Check that invariant directly on the live transaction/workflow rather than merely verifying `finance` role membership.

### Exercise 30 — TOCTOU and Order State

**Insufficient.** Since state changed to `SHIPPED`, enforce `status = 'PENDING'` atomically at **commit time**, e.g.:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE id = :id
  AND tenant_id = :trusted_tenant
  AND status = 'PENDING';
```

Then inspect affected row counts while still pairing with proper principal authorization at boundaries.

### Exercise 31 — Policy Caches

This is a **stale authorization decision**. Set maximum tolerable revocation lag and weigh performance/availability against stale exposure using short TTLs, invalidation hooks, version stamps, or uncached checks for high-risk actions.

### Exercise 32 — Decision vs. Outcome

Log `authorization_decision=allow` paired with `operation_outcome=failed` / `rolled_back`. Never emit `payment.completed` or `document.deleted` when transactions roll back; log `operation.attempted` and `operation.failed` accurately.

### Exercise 33 — Audit Schema

At least eight groups:

1. Unique Event ID.
2. Event type.
3. Actor / principal ID.
4. Action.
5. Resource type and reference ID.
6. Tenant / scope.
7. Authorization decision.
8. Operation outcome.
9. Reason code / policy version.
10. UTC timestamp with source metadata.
11. Trace / request ID.
12. Service / endpoint identity.

Retain only needed fields, guard log readers, and **omit document contents, cookies, and tokens**.

### Exercise 34 — Clocks and Causality

**No.** NTP skew, queueing, and logging delays break cross-host timestamp ordering. Rely on **trace/request/message IDs, local program order, send→receive relationships, and DB commit metadata**, respecting clock uncertainty.

### Exercise 35 — Privacy

**Never log raw request bodies** containing passwords, OTPs, recovery secrets, tokens, or personal payloads. Log minimal structured schemas, redact at emission, govern retention/access, and avoid injecting secrets into central log pipelines.

### Exercise 36 — Hash Chains

**No.** One attacker able to rewrite both logs and the final hash can forge a consistent chain. Add **independent trust anchors, separately keyed signatures/MACs, sequence gap alerts, and restricted delete rights**.

### Exercise 37 — Login Alerts

Could reflect credential stuffing, yet also broken client updates, authorized test scripts, SSO hiccups, or user scripts holding stale passwords. Correlate accounts/IPs/devices, endpoints, and results before mass-locking; apply targeted throttling, user alerts, and incident escalation for true abuse.

### Exercise 38 — Stateful Role Grants

**No.** `APPROVED` tracks authorization only; emit `APPLIED` strictly once downstream provisioning succeeds. Pair request IDs, transactional outboxes, bounded retries/dedup, per-step events, and downstream state reconciliation.

### Exercise 39 — Revoked Access Before Export Download

Follow explicit **policy**—for sensitive data, **re-verify authorization at download time**, issue short-lived scoped URLs, and support artifact invalidation. Request-time approval does not prove download-time entitlement; guard stored artifacts and audit downloads.

### Exercise 40 — Integrated Design

Sound architecture:

1. **Authenticate** sessions/tokens via trusted server validation enforcing lifetimes and revocation.
2. **Construct principal context** strictly from verified auth sources: user, verified active tenant, permissions, assurance level.
3. **Read route:** tenant-scoped order lookup checking owner/share/role and classification; return minimal permitted DTO.
4. **Refund route:** require explicit `orders.refund`, verify order state, apply SoD/amount limits, and enforce commit-time authorization inside transactions to block TOCTOU.
5. **Idempotency:** key on refund intent, target order, and principal/scope; store outcomes via unique constraints/transactions so retries never double-refund.
6. **Auditing:** log request/decision/commit-or-fail events capturing actor/action/resource, tenant, trace/request ID, and policy version with zero secrets or payment numbers.
7. **Revocation:** specify role/session/token revocation propagation across APIs, cache TTL ceilings, and in-flight request rules.
8. **Testing:** verify authorized allow, unauthenticated deny, cross-tenant deny, read cannot trigger refund, invalid order state, duplicate retry idempotency, DB rollback handling, audit failure behavior, and concurrent requests.

Security rests not on a single "check role" middleware, but on a **verified chain of guarantees at every boundary**.

**Exercise takeaway:** Valid identity, scoped authorization, and truthful auditing are three distinct yet cooperative goals. A validly signed token can hit the wrong service audience; a tenant-filtered query can still permit the wrong action; an `ALLOW` audit can still precede a DB rollback. Verify each assertion at authoritative data and protocol boundaries.

## 42. Implementation Checklist for AuthN, AuthZ, and Auditing

Use this checklist to inspect **designs, code, configs, tests, and logs** directly—never check off an item just because a product name appears on a diagram.

### A. Identification and Authentication

1. **Where is the principal resolved?** Is there a verified boundary between untrusted callers and your identity provider/server?
2. **Are identifiers confused with credentials?** Usernames, emails, and `user_id` values never prove login.
3. **Are maintained libraries/protocols used?** Zero homegrown cryptography or custom password checks.
4. **Are password verifiers stored properly?** Memory-hard password KDF, unique random salts, tuned parameters, and upgrade paths?
5. **Are guessing attempts throttled?** Protected across login, OTP, password reset/recovery, and token endpoints?
6. **Do sensitive paths enforce MFA / step-up auth?** Team understands TOTP vs. phishing-resistant WebAuthn?
7. **Is account recovery weaker than login?** Hardened verification and audited recovery flows?
8. **How do disabled accounts affect active sessions?** Clear revocation SLA?
9. **Are service identities separate from user identities?** Explicit delegation when services act on users' behalf?

### B. Sessions, Tokens, and Protocols

10. **Are session IDs unpredictable and rotated on privilege changes?** Session fixation prevented?
11. **Are cookies properly flagged?** `Secure`, `HttpOnly`, `SameSite`, host/path scoping, lifetimes?
12. **Are CSRF and XSS addressed explicitly?** Knowing cookie flags alone fall short?
13. **Are tokens kept out of URLs, logs, and git?** Proper storage and rotation lifecycles?
14. **Do validators strictly verify signatures?** Never trusting raw JSON decoding alone?
15. **Are issuer, audience, type, and timestamps enforced?** Bounded clock skew configured?
16. **Are scopes paired with resource rules?** `read` scopes never expose every tenant?
17. **Do refresh tokens rotate with reuse detection where supported?** Appropriate storage by client class?
18. **Are OAuth/OIDC flows hardened?** Exact redirect URIs, `state`, `nonce`, PKCE, and proper ID vs. access token usage?
19. **Can leaked tokens be contained?** Clear revocation paths and access forensics?

### C. Authorization Decisions and Enforcement

20. **Do policies evaluate subject/action/resource/context?** Beyond a single global `is_admin` flag?
21. **Is default deny enforced?** Clear policy when fields vanish, PDPs error, or permissions are ambiguous?
22. **Are RBAC/ABAC/ReBAC rules composed cleanly?** Tested `AND`/`OR`, inheritance, and exceptions?
23. **Are policy attributes sourced safely?** Never trusting caller-submitted tenants or roles?
24. **Is object-level authz enforced everywhere?** Detail, list, search, count, export, batch, and background jobs?
25. **Are permissions split by action?** Read never implies update, delete, export, or approve?
26. **Is multi-tenancy enforced end-to-end?** DB queries, cache keys, storage paths, events, and search indices?
27. **Are admin roles scoped cleanly?** Admin in Tenant A has zero rights in Tenant B?
28. **Do services, DBs, and OS processes follow least privilege?** Temporary grants, rotation, and duty separation?
29. **Is SoD checked at transaction execution?** Enforcing requester ≠ approver invariants?
30. **Is TOCTOU addressed?** Handling permission or state mutations between check and commit?
31. **Do policy caches bound revocation lag?** High-risk actions re-verified directly?
32. **Do PEPs genuinely block unauthorized side effects?** Not just hiding UI or logging warnings before committing?
33. **Are emergency break-glass paths controlled?** Time-boxed, approved, and fully audited?

### D. Access Auditing and Evidence Protection

34. **Is event taxonomy unambiguous?** Distinct `auth.login_failed`, `authorization.denied`, and `operation.failed`?
35. **Do audit events record actor/action/resource/outcome?** Plus tenant, policy version, correlation IDs?
36. **Are decisions separated from execution outcomes?** `allow` does not imply committed success?
37. **Are occurred, ingested, and committed times distinct?** Respecting clock drift and pipeline lag?
38. **Are credentials and PII kept out of logs?** Source-side redaction and minimal schemas?
39. **Who reads, exports, or deletes logs?** Isolated permissions separating app writers from audit administration?
40. **Are logs tamper-evident with gap detection?** Independent trust anchors where needed?
41. **What happens when collectors lag or fail?** Explicit buffering, retries, drop policy, and idempotency?
42. **Do audits align with true commit points?** Outbox patterns or transaction reconciliation?
43. **Are retention, backup, and restore policies sound?** Compliant durations, encryption, and recovery tests?
44. **Does anomaly monitoring handle false positives?** Verified alerts tied to response playbooks?
45. **Is access to audit logs itself audited?** Oversight over investigative queries and exports?

### E. Mandatory Tests

46. **Unauthenticated requests** fail cleanly without leaking data in errors.
47. **Authenticated unauthorized requests** fail cleanly; read access cannot trigger delete/export.
48. **Cross-ID and cross-tenant probes** fail across all endpoints, lists, searches, and exports.
49. **Invalid tokens** (wrong audience/issuer/expired/bad signature) fail even if decodable.
50. **Logout and role/session revocation** propagate within SLA across every replica.
51. **Concurrent requests** honor state/permission invariants without duplicate side effects.
52. **Audit collector outages** never silently fail sensitive actions open outside policy.
53. **Audit fixtures contain zero secrets** while retaining investigative metadata.
54. **Background exports and jobs** preserve tenant scope and service identities.
55. **Incident drills** rehearse tracing and revoking credentials in authorized labs.

### Quick Decision Table

| Scenario | First Question to Ask | Core Mechanism |
| --- | --- | --- |
| Unauthenticated user | Is there valid identity proof? | Authentication / session / token |
| User reads someone else's order | Authorized for this specific order? | Object-level authorization |
| Admin accesses another tenant | Where is the role scoped? | RBAC + tenant scoping |
| Worker acts for a user | Who are the actor and delegated subject? | Service identity + delegation |
| Login endpoint hammered | Credential attack + rate policy active? | Throttling, MFA, monitoring |
| Changing payout email | Sufficient recent auth assurance? | Step-up / recovery policy |
| Emergency permission revoke | What do validators, caches, replicas trust? | Revocation / TTL / invalidation |
| API allows yet DB rolls back | Which event shows true state? | Audit decision vs. commit outcome |
| Logs arrive out of order | Clock sources and causal links? | Trace IDs, clock context |
| Sensitive bulk export | Actor, scope, ticket, rows, artifact? | Structured audit + review |
| Audit collector down | Can business operations continue? | Risk policy, durable buffer |
| Admin-related incident | Who granted access, when, approved? | SoD, privileged access audits |

## 43. Glossary and Summary

### Key Vocabulary

| Term | Brief Definition |
| --- | --- |
| **Identification** | Claiming/declaring an identity |
| **Authentication (AuthN)** | Verifying evidence binding a request to a principal |
| **Authorization (AuthZ)** | Deciding whether an operation on a resource is allowed |
| **Accounting / Auditing** | Recording usage, decisions, and key events for reconciliation/forensics |
| **Principal / Subject** | Entity with identity/rights / acting entity in a policy check |
| **Credential** | Proof/carrier of authentication (password, key, token) |
| **MFA / Passkey** | Multi-factor auth / origin-bound public-key authentication |
| **Password verifier / Salt** | Stored password proof / unique per-record KDF input |
| **Session** | Server state or credential tying requests to an authenticated session |
| **Bearer token** | Credential usable by whoever possesses it within its valid scope |
| **JWT** | Claim token format requiring signature/claim verification per context |
| **OAuth / OIDC** | Delegation framework / identity authentication layer atop OAuth |
| **CSRF / XSS** | Cross-site unintended credentialed requests / untrusted script execution |
| **Permission / Role / Scope** | Allowed action / named permission set / bounded capability grant |
| **ACL / Capability** | Per-resource permission list / unforgeable transferable authority handle |
| **RBAC** | Role-Based Access Control |
| **ABAC** | Attribute-Based Access Control |
| **ReBAC** | Relationship-Based Access Control |
| **PEP / PDP** | Policy Enforcement Point / Policy Decision Point |
| **Default deny** | Reject whenever authorization cannot be proven |
| **IDOR / BOLA** | Accessing unauthorized objects due to missing object-level authorization |
| **Tenant** | Customer/organization domain with isolated data and permissions |
| **Least privilege** | Granting only minimal rights per actor, task, scope, and duration |
| **Separation of Duties** | Splitting execution and approval of sensitive actions across principals |
| **TOCTOU** | Conditions mutating between check time and commit/use time |
| **Audit event / Correlation ID** | Structured event record / ID linking distributed request steps |
| **Tamper-evident log** | Logging scheme exposing tampering under verified trust anchors |
| **Retention** | Policy governing storage duration and disposal of logs/records |
| **Revocation** | Invalidating permissions, credentials, or sessions prior to or at expiry |

### End-to-End Integration Diagram

```mermaid
flowchart TD
    C["Request from user or service"] --> I["Verify AuthN and session/credential"]
    I -- "Invalid" --> D1["Deny + security event"]
    I -- "Valid" --> P["Principal + trusted context"]
    P --> Z["AuthZ: action + resource + tenant + policy"]
    Z -- "Deny" --> D2["Deny + audit decision"]
    Z -- "Allow" --> E["Enforce at resource/transaction"]
    E --> O["Operation outcome / commit state"]
    O --> A["Audit outcome + correlation"]
    D1 --> L["Protected audit pipeline"]
    D2 --> L
    A --> L
    L --> M["Monitoring + investigation + retention"]
```

### Five Core Principles

1. **Identity is not authorization:** usernames, tokens, and sessions identify callers only after verification, and permissions still must match the requested object and operation.
2. **Permissions must fit scope:** holding `editor` never suffices across tenant walls, locked objects, or unapproved transitions.
3. **Enforce at execution boundaries:** UI, gateway, policy engine, database, and background workers must align; skipping one opens bypasses.
4. **Access decisions differ from operation outcomes:** `ALLOW` does not guarantee `COMMITTED`; timeouts never guarantee zero side effects.
5. **Audit trails are sensitive data assets:** log truthful semantics and needed evidence without leaking secrets, protecting integrity, access, retention, and distributed time limits.

### Final Conclusion

**Authentication** establishes which principal stands behind a request using verified evidence. **Authorization** evaluates that principal, action, object, and context to permit or deny execution. **Access auditing** builds reliable trails for operations, reconciliation, and forensics while requiring protection against becoming a new breach vector.

These three pillars connect straight to computer science fundamentals: sets and relations in RBAC/ReBAC, boolean logic in ABAC, process/session state in operating systems, credentials and protocols across networks, transactions and isolation in databases, and clock skew in distributed systems.

Only when a system can answer **"who requested it, which policy allowed or denied it, what commit state resulted, and how trustworthy evidence was preserved"** through verifiable rules does it establish a foundation to protect data and respond to incidents **consistently, accountably, and reliably**.
