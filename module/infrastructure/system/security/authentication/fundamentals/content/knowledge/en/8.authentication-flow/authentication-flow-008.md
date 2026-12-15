# Success Path (Successful Authentication Flow)

> **Chapter:** Authentication flow  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — identity authentication principles using credentials, passwords, MFA, passkeys, and certificates; using tokens, sessions, identity federation, and account recovery; modeling trust boundaries to mitigate phishing, replay, and login abuse.  
> **Focus:** Tracing a legitimate request from **unauthenticated** to **authenticated**, receiving an appropriate session or token, and accessing an **authorized** resource. Every step must have explicit success conditions verified by a trusted component.

## Learning objectives

After this lesson, learners will be able to:

1. Explain the **success path** (or **happy path**) of an authentication flow and distinguish authentication outcomes from authorization decisions.
2. Identify the roles of the user, client, authenticator, authentication server/verifier, Identity Provider (IdP), application, and API; map the **trust boundaries** between them.
3. Describe the secure execution order from login request, challenge, credential verification, MFA, and session/token establishment to the first API request.
4. Compare the success paths of **password + TOTP**, **passkeys/WebAuthn**, **OIDC Authorization Code + PKCE**, and **service-to-service authentication** via mTLS or appropriate credentials.
5. Recognize mandatory checks to prevent phishing, replay, session fixation, cookie/token theft, and improper account linking.
6. Read state diagrams, sequence diagrams, and verification pseudocode, applying them to testable authentication flow designs.

## 1. What is a success path?

A **success path** is the expected sequence of events when a legitimate principal follows every step correctly and the system verifies all conditions to establish an authenticated state.

Short example:

1. Lan opens the learning application's login page.
2. Lan selects an account and proves control over a registered credential.
3. The server verifies the evidence and applicable policy.
4. If policy requires MFA, Lan validly completes the next factor.
5. The server creates a secure session or issues an appropriately scoped token.
6. Lan requests to view her course; the API verifies the session/token **and checks permission to view that exact course**.
7. The application returns the permitted data.

Succeeding at step 4 or 5 **does not mean** all future requests are approved. An authenticated user may still lack admin privileges or permission to view someone else's courses.

### Defining "success" precisely

| Milestone | Valid conclusion | What must NOT be inferred |
| --- | --- | --- |
| Client receives HTTP 200 on the login page | Communication received an application response. | Does not prove valid credentials; never rely on status 200 alone. |
| Password or assertion accepted by verifier | One piece of evidence passed verification. | Does not guarantee MFA completion or sufficient policy for sensitive operations. |
| All flow auth requirements satisfied | Authentication context can be established per policy. | Does not grant access to every resource. |
| Session/token created and delivered to right client | Client has a mechanism to present login state on subsequent requests. | Token may not apply to every API; bearer tokens still carry theft risks. |
| API validates proof and permissions | This specific request may proceed. | Does not grant unlimited permission for other requests. |

A **true success path is a chain of secure verifications**, not merely "enter right password and redirect to dashboard".

## 2. Participating components and trust boundaries

An authentication flow can involve the following roles:

| Component | Responsibility | Trust limits |
| --- | --- | --- |
| **User / principal** | Initiates login and controls a valid authenticator. | Actions can be phished or manipulated; never grant privileges on self-claims. |
| **Client (browser/mobile app)** | Renders UI, sends requests, and receives session state. | Can be modified, spoofed, or hit by XSS; client-sent data must be verified. |
| **Authenticator** | Protects or uses secrets/keys to generate authentication evidence. | Must be bound to an account with lifecycle management; devices can be lost or compromised. |
| **Verifier / auth service** | Issues challenges when needed, checks credentials, evaluates policy, decides auth. | Trusted component; must protect secrets, keys, links, and challenge state. |
| **IdP** | Authenticates principals and supplies federated results to trusting apps. | App accepts assertions/tokens only from configured sources, audiences, and flows. |
| **Application (Relying Party, RP)** | Receives auth outcome, maps principal, creates app session, orchestrates UX. | Must verify IdP outputs; never merge accounts by email arbitrarily. |
| **API / resource server** | Validates access proof and resource permissions. | Never trusts client-set `userId`, `role`, or `mfaPassed` flags. |
| **Identity / session store** | Stores credential bindings, account status, sessions, and policies. | Only authorized components may read/write; needs protection and revocation. |

Not every system deploys each role as a separate service. In a simple app, verifier, application, and session store may live on the same server. In SSO, the IdP usually runs externally. **Verification responsibilities must remain explicit regardless of deployment topology.**

### Boundary diagram

~~~mermaid
flowchart LR
    subgraph Untrusted["User / client side"]
        U["User"]
        C["Browser / mobile"]
        K["Authenticator"]
        U --> C
        U --> K
    end
    subgraph Trusted["Service side"]
        V["Verifier / IdP"]
        S["Session service"]
        R["App / API"]
        D[("Identity and policy")]
        V --> D
        V -->|"Valid outcome"| S
        S --> R
        R --> D
    end
    C -->|"Requests, evidence"| V
    K -->|"Assertion / OTP per flow"| C
    C -->|"Cookie / token per request"| R
~~~

Arrows in the diagram **do not imply automatic trust**. For example, a JWT is trusted only after the receiving service checks signature, issuer, audience, expiration, and applicable conditions; an IdP outcome is trusted only within a properly configured federation relationship.

## 3. Preconditions for a success path to happen

Before login begins, several preconditions usually hold:

1. **Identity/account exists and is eligible for login.** Account creation or real-world identity proofing belongs to a separate enrollment process.
2. **Credential or authenticator is validly bound** to the account—e.g., password hash, passkey public key, TOTP secret, or accepted service certificate.
3. **Authentication policy is defined:** evidence types, MFA, user verification rules, assurance level, attempt caps, and permitted actions.
4. **Transport channel is protected:** app uses HTTPS/TLS and properly configures domains, origins, redirect URIs, RP IDs, keys, or trust anchors.
5. **System can maintain login state:** secure session ID generator, session store, token signing/validation, and lifetime policies.
6. **Recovery and revocation paths are designed:** succeeding today must not let a later-revoked credential continue working.

These are **preconditions**. When unmet, the system must route to an error or recovery branch; the success path must never "relax checks for convenience" just to force login through.

## 4. State machine: from unauthenticated to valid session

A clean design names each state and its transition conditions explicitly.

~~~mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> AuthenticationStarted: Start valid flow
    AuthenticationStarted --> ChallengeIssued: Issue challenge / transaction
    ChallengeIssued --> EvidencePresented: Client presents evidence
    EvidencePresented --> PrimaryVerified: Verifier succeeds
    PrimaryVerified --> AdditionalVerification: Policy needs MFA / step-up
    AdditionalVerification --> AuthenticationSatisfied: Supplemental factor valid
    PrimaryVerified --> AuthenticationSatisfied: Policy satisfied
    AuthenticationSatisfied --> SessionEstablished: Create session / issue secure token
    SessionEstablished --> ResourceRequest: Client sends subsequent request
    ResourceRequest --> AccessGranted: Proof + permissions both valid
    AccessGranted --> [*]
~~~

The diagram shows only the **success branch**. In real systems, any step can transition to *denied, expired, controlled retry, recovery prompt, or termination*. Never jump straight from **EvidencePresented** to **SessionEstablished** unless the verifier has confirmed every condition.

Key state-machine points:

- **ChallengeIssued** carries state, lifetime, and binding to a transaction/flow; reject mismatched challenges.
- **PrimaryVerified** is insufficient when MFA is required.
- **AuthenticationSatisfied** is a **trusted server-side conclusion**, never a browser-set flag.
- **SessionEstablished** must prevent session fixation, bound lifetimes, and store permitted auth context.
- **AccessGranted** applies to a **specific request** after authorization, not a permanent blanket privilege.

## 5. Processing steps of a general success path

### Step 1 — Initiate the authentication request

The client initiates the flow at the login endpoint or redirects to an IdP. The server binds the request to a **transaction** or appropriate state to avoid mixing concurrent logins and to support attempt limits.

Depending on the method, the user may enter a username, pick a passkey, select an IdP, or use passwordless discovery. A username/email is an **input identifier**, not identity proof.

**Success condition:** flow initiated in a valid context; no authenticated session is issued merely for loading the page.

### Step 2 — Issue a challenge or prompt for evidence

For WebAuthn, the verifier generates a **fresh, unpredictable, random challenge**. For passwords, the client sends the secret over a protected channel for verification; for OIDC, the RP initiates a federated transaction with anti-confusion/CSRF values and PKCE for authorization codes.

**Success condition:** evidence prompt is bound to the right flow, right service, and valid lifetime/policy.

### Step 3 — Client/Authenticator presents evidence

The user enters a password/TOTP, or the authenticator signs the challenge into an assertion. In SSO, the user presents credentials to the IdP under IdP policies and the app receives the protocol result.

**Success condition:** the client delivers evidence to the **right recipient** over an appropriate channel; displaying "Submitted" does not mean the verifier accepted it.

### Step 4 — Verifier checks evidence

The verifier runs method-specific checks: password against dedicated hash; TOTP against secret and time window with anti-reuse; WebAuthn verifies challenge, origin/RP ID, signature, credential, and required flags; service auth verifies tokens/certificates per policy.

Simultaneously confirm the account/credential remain active, transaction is unexpired, attempt caps hold, and risk status is acceptable.

**Success condition:** evidence is valid and bound to the **exact principal** resolved during verification, never a client-declared `userId`.

### Step 5 — Complete MFA or step-up checks when required

When policy demands MFA, the verifier confirms completion only after **all mandatory factors** pass and bind to the same login request and principal.

Passing a password check **must never mint a full session** if TOTP/security key steps remain unfinished. A restricted temporary state allowing only MFA completion may be used; that state **is not a full login session** and must not access regular APIs.

**Success condition:** required assurance level satisfied, with no policy reason to deny.

### Step 6 — Establish authentication context and session

The server creates a **new, random, unpredictable session ID** or issues tokens per architecture. If a prior session existed, rotate the session identity per policy to mitigate **session fixation**. Server context can store:

- Internal principal ID (subject ID).
- Timestamp when policy-compliant authentication completed, plus verified methods/assurance level.
- Creation time, expiration, status, and session scope.
- Signals supporting logout, revocation, step-up, and auditing.

**Success condition:** session carrier is delivered to the proper client with suitable lifetimes and protections; authenticator secrets never appear in responses.

### Step 7 — Client receives outcome and enters the application

The client receives the session cookie via **Set-Cookie** or an appropriate token mechanism and navigates to the post-login view. The UI relies on **valid server responses**, never assuming login succeeded just because `localStorage` holds `"loggedIn=true"`.

**Success condition:** the client can send follow-up requests and the app resolves status via server-side mechanisms.

### Step 8 — API verifies session/token and enforces authorization

When the client loads private data, the API verifies:

1. Is the session ID/token valid, from a trusted source, and neither expired nor revoked per architecture?
2. Is the proof intended for this API, with matching audience/scope and context?
3. Does the principal have permission for the **specific action on the specific resource**?
4. Does the operation demand extra assurance, freshness, or step-up?

**Success condition:** only requests passing **both authentication and authorization** receive data or execute actions.

### Step 9 — Maintain, bound, and terminate the session

During an active session, the system continues enforcing timeouts, logout, credential changes, account locks, and risk events. High-sensitivity actions may trigger re-authentication/step-up instead of trusting the initial login indefinitely.

A full success path therefore **does not end at one redirect**; it spans proper use and lifecycle management of the authentication result.

## 6. Sequence diagram: login, session issuance, and data retrieval

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Client as Browser / Mobile
    participant Auth as Verifier / Auth service
    participant Store as Identity & session store
    participant API as Resource API
    User->>Client: Start login
    Client->>Auth: Request opening auth flow
    Auth->>Store: Lookup policy and matching credentials
    Store-->>Auth: Verification metadata
    Auth-->>Client: Valid challenge / transaction
    User->>Client: Present evidence via authenticator
    Client->>Auth: Submit evidence in current flow
    Auth->>Auth: Verify evidence and policy
    opt Additional factor needed
        Auth-->>Client: Request appropriate MFA
        User->>Client: Complete MFA challenge
        Client->>Auth: MFA evidence
        Auth->>Auth: Verify same subject/transaction
    end
    Auth->>Store: Create new session, record auth context
    Store-->>Auth: Valid session
    Auth-->>Client: Set-Cookie / auth outcome
    Client->>API: Request with cookie/token
    API->>Store: Check status and permissions if needed
    Store-->>API: Principal, status, policy
    API-->>Client: Return authorized data
~~~

This diagram is **conceptual**. In WebAuthn, the authenticator typically produces an assertion passed through the browser to the verifier. In OIDC, actors and messages differ considerably. Never treat this diagram as a literal wire specification for every protocol.

## 7. Example A — Success path with password and TOTP

Consider an app using a password as the first factor and a TOTP app as the second factor.

### 7.1 Success flow

1. Minh visits the login page over HTTPS and enters his identifier and password.
2. The server fetches the verification record, enforces attempt controls, and checks the password against a **salted hash** produced by a dedicated algorithm such as Argon2id.
3. Password matches; the server creates a short-lived **pending_mfa** state bound to the account and current transaction.
4. Minh opens his registered TOTP app and enters a currently valid code.
5. The server checks the code against **that exact account's** secret, honoring the time window, attempt limits, and replay prevention for accepted codes.
6. The server marks the auth transaction complete, invalidates the temporary state, and creates a **fresh session ID**.
7. The server sets the session cookie and returns success; Minh opens his course page.
8. The API checks session validity and course access permissions, then returns Minh's data.

### 7.2 Server-side pseudocode

~~~text
function loginWithPasswordAndTotp(identifier, password, totpCode, context):
    transaction = loadActiveAuthenticationTransaction(context)
    if transaction is absent or transaction.isExpired:
        return REJECT_SAFELY

    account = resolveAccountForAuthentication(identifier)

    if shouldRateLimit(context, account):
        return REJECT_SAFELY

    if !verifyPasswordUsingStoredPasswordHash(account, password):
        recordFailedAttempt()
        return REJECT_SAFELY

    markPrimaryVerified(transaction, account.internalId)

    otpAuthenticator = getActiveTotpAuthenticator(account.internalId)
    if otpAuthenticator is absent:
        return REJECT_SAFELY

    if !verifyTotp(
            otpAuthenticator,
            totpCode,
            acceptableTimeWindow,
            replayProtection):
        recordFailedAttempt()
        return REJECT_SAFELY

    if !passesAdditionalPolicies(account, context):
        return REJECT_SAFELY

    finishAndInvalidateTransaction(transaction)
    session = issueNewSession(
        subjectId = account.internalId,
        authenticationMethods = ["password", "totp"],
        lastQualifyingAuthAt = currentTime,
        expiryPolicy = configuredPolicy
    )
    return setProtectedSessionCookie(session)
~~~

The pseudocode deliberately omits TOTP math, password verification, and session ID generation. Those steps must use vetted libraries and configurations; the snippet illustrates **trust order and state transitions**. In two-request flows, password and TOTP verification occupy separate endpoints; the pending-MFA transaction must remain bound, expire quickly, and grant zero privileges beyond completing MFA.

### 7.3 Security outcome

This qualifies as MFA when two distinct factor classes are properly enrolled and verified. Still, TOTP remains vulnerable to **real-time phishing**: a spoofed site can harvest both password and code and relay them immediately to the real server. Consequently, for workflows demanding strong phishing resistance, consider passkeys/FIDO2 or policy-compliant alternatives.

Never log passwords or TOTP codes. User-facing error messages must avoid carelessly revealing account existence; this protects the flow even when describing the happy path.

## 8. Example B — Success path with passkey/WebAuthn

Passkeys rely on public-key cryptography. During enrollment, a **public key and credential ID** bind to the account; the **private key** stays protected inside the authenticator and is never sent to the server during normal authentication.

### 8.1 Successful authentication flow

1. The user navigates to the app's exact origin and selects passkey login. Depending on design, the UI may ask for an account first or use a **discoverable credential**.
2. The server generates a fresh, unpredictable random challenge and stores it with the transaction, expiration, and **Relying Party ID (RP ID)**.
3. The browser calls WebAuthn to retrieve an assertion from a suitable authenticator. The authenticator may prompt for local PIN or biometric unlock and sign with the private key.
4. The browser sends the assertion to the server. The server validates **challenge**, **origin**, **RP ID hash**, signature against the stored public key, credential ID, **user presence** and **user verification** flags if required by policy, and other protocol checks.
5. The server maps the verified credential to the right account, checks account status and policy, and marks the challenge consumed.
6. The server establishes a session or issues a fresh authentication result with a valid response.
7. The client uses the session to call APIs; APIs authorize each resource individually.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant Authenticator as Passkey authenticator
    participant Server as WebAuthn verifier
    User->>Browser: Choose passkey login
    Browser->>Server: Request authentication options
    Server-->>Browser: Fresh challenge, RP ID, options
    Browser->>Authenticator: navigator.credentials.get(options)
    Authenticator->>Authenticator: Verify user locally if required
    Authenticator-->>Browser: Signed assertion
    Browser->>Server: Send assertion and transaction
    Server->>Server: Verify challenge/origin/RP ID/signature/flags
    Server->>Server: Map credential to eligible subject
    Server-->>Browser: Authenticated session
~~~

### 8.2 Why does this success path resist phishing?

WebAuthn binds responses to RP ID and origin per protocol rules while enforcing fresh challenges. A spoofed website on another domain cannot trivially harvest a **reusable password** or an assertion valid for the real RP.

However, passkey login **does not eliminate** session-cookie theft, XSS, device compromise, or weak account recovery. Assurance also depends on how the authenticator stores keys, user verification enforcement, key syncing, and applicable requirements.

**Never assume every passkey automatically equals MFA or AAL3.** Evaluate authenticator type, UV flags, policy constraints, and the full assurance profile before applying formal AAL labels.

## 9. Example C — SSO success path with OpenID Connect and PKCE

In SSO, the application (**Relying Party/RP**) delegates identity verification to a trusted **Identity Provider (IdP)**. A common flow is **OIDC Authorization Code Flow** with **PKCE**.

### 9.1 Main steps

1. The user requests login at the RP. The RP creates a transaction and **state** to bind request/callback, **nonce** if required by the flow, plus a secret **code_verifier** and derived PKCE **code_challenge**.
2. The RP redirects the browser to the configured IdP's **authorization endpoint** with appropriate parameters such as client ID, registered redirect URI, scopes, state, nonce, and code_challenge.
3. The IdP authenticates the user per policy (potentially including MFA/passkeys) and, once flow conditions pass, redirects the browser back to the registered **redirect URI** with an **authorization code** and state.
4. The RP verifies the callback belongs to the initiated transaction, **state** matches, and callback guards pass. The RP exchanges the code at the IdP's **token endpoint** over an appropriate channel, presenting **code_verifier** and client authentication if required by client type.
5. The IdP verifies code and PKCE and issues tokens per protocol. The RP validates the **ID token** per configuration: signature and algorithm, **issuer**, **audience**, **expiration**, nonce, and required conditions.
6. The RP maps the verified **issuer + subject** pair from the ID token to the **exact internal account**. Never auto-merge two accounts solely because emails match.
7. The RP creates an **application session** for the user. When calling APIs, access tokens must target the **corresponding resource server** and be validated per policy; ID tokens are not arbitrary substitutes for API tokens.
8. APIs check principal permissions and access context for each request.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant RP as Application (RP)
    participant B as Browser
    participant IdP as Identity Provider
    U->>RP: Request login
    RP->>RP: Generate state, nonce, PKCE verifier/challenge
    RP-->>B: Redirect to authorization endpoint
    B->>IdP: Authorization request
    IdP->>IdP: Authenticate user per policy
    IdP-->>B: Redirect to RP with code + state
    B->>RP: Callback with code + state
    RP->>RP: Match transaction and state
    RP->>IdP: Exchange code at token endpoint with code_verifier
    IdP-->>RP: Valid token response
    RP->>RP: Verify ID token, issuer, audience, nonce
    RP->>RP: Map issuer + subject to account
    RP-->>B: Establish RP session
~~~

The diagram depicts a web architecture with an **RP backend** handling code exchange. In SPAs/mobile apps, token storage and exchange depend on client type, security profiles, and BFF/PKCE designs. Never assume a client secret placed inside a public app can stay secret.

### 9.2 Three critical distinctions

An **OIDC ID token** delivers authentication event details to the exact client once verified. An **OAuth access token** accesses authorized resources matching its audience and scopes. A **refresh token**, if issued, obtains fresh tokens per policy and requires secure storage, bounds, and rotation/revocation.

A newly issued token with a fresh **`iat` does not prove the user just re-authenticated**. If sensitive actions require freshness, rely on **`auth_time`** semantics and IdP-supported re-authentication/step-up flows with proper validation.

**SSO is not a new authentication factor.** The IdP executes specific auth methods; the receiving app must inspect sufficient trusted context when policy demands a given assurance level.

## 10. Example D — Service-to-service success path

In distributed systems, the principal can be a **service** rather than a human.

Suppose an **order service** calls a **payment API**:

1. The order service holds its own identity and provisioned/registered credentials.
2. When establishing **mTLS**, each side verifies the other's certificate and proves private-key possession per TLS rules; the API maps the authenticated service identity per policy.
3. Alternatively, the service uses a **workload/client access-token** flow (e.g., OAuth client credentials where suitable) and presents a token scoped to the payment API.
4. The API verifies service identity, key/certificate or token status, audience, expiration, and least-privilege permissions for the operation.
5. The API permits only authorized actions and logs relevant events.

Logical example:

~~~text
Service A --mTLS or valid access token--> API B
API B:
  verify service credential / token
  establish service identity
  check permitted operation and resource scope
  execute operation only if allowed
~~~

**A client-supplied service name in an HTTP header is not a credential.** Likewise, a valid device/service certificate does not prove an end user completed MFA.

When an API acts **on behalf of a user**, use an appropriate delegation or token-exchange model distinguishing the **calling service** from the **represented user**; never blindly copy a `userId` from a request as an authenticated identity.

## 11. Sessions and tokens: how to sustain a successful outcome?

Most apps avoid prompting for passwords, passkeys, or MFA on **every** request. After qualifying authentication, the system preserves an access context via sessions or tokens.

| Mechanism | What is stored/presented | Required checks |
| --- | --- | --- |
| **Server-side session** | Browser holds session ID; server stores state and bound principal. | Unpredictable ID, exists, unexpired, unrevoked, right context, authorized. |
| **Access token** | Client presents token to matching resource server. | Signature/MAC if used, issuer, audience, expiration, scopes, status, and policy bindings. |
| **Refresh token** | Credential authorized to request fresh access tokens within scope. | Secure storage, bounded lifetime, reuse detection/rotation or binding, and revocation by design. |
| **ID token (OIDC)** | Delivers login info from IdP to the exact RP client. | Verify token and protocol context; never substitute for another API's access token. |

### Web session setup response example

~~~http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: __Host-sid=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

This is a **structural example**, containing no real session ID. Cookies prefixed with **`__Host-`** must meet browser rules: `Secure`, `Path=/`, and no `Domain` attribute. **`HttpOnly`** blocks direct JavaScript reads; **`Secure`** restricts transmission to secure connections; **`SameSite`** helps reduce certain CSRF scenarios, yet **does not replace full CSRF defenses**, especially on state-changing requests.

For browser apps, many architectures prefer `HttpOnly` session cookies or a **Backend for Frontend (BFF)** to keep sensitive tokens out of JavaScript. Storing long-lived bearer tokens where JavaScript can easily read them magnifies XSS impact.

### Lifetimes and state transitions

- **Idle timeout:** limits how long an inactive session remains usable.
- **Absolute timeout:** caps total lifetime regardless of activity.
- **Session rotation:** refreshes the session ID across sensitive milestones, especially transitioning from unauthenticated to authenticated.
- **Logout/revocation:** terminates validity within architectural bounds; self-contained tokens can remain valid until expiration without extra controls.
- **Reauthentication/step-up:** re-verifies or elevates assurance when an action demands it.

Holding a valid session means only that **current access proof passed applicable checks**; it is never a permanent guarantee about who sits at the keyboard.

## 12. Success at the API: authenticate first, then authorize

Suppose Minh logged in successfully and wants to view a course. The API cannot rely solely on a URL containing a course ID.

~~~http
GET /api/courses/course-123/progress HTTP/1.1
Host: learn.example.test
Cookie: __Host-sid=<opaque-random-value>
Accept: application/json
~~~

The server must:

1. Extract session proof using the configured mechanism.
2. Verify the session is valid, unexpired, and unrevoked.
3. Resolve the **trusted `subjectId`** from the session or token; never take `subjectId` from a client-supplied payload.
4. Check whether `subjectId` is authorized to view **course-123** or its learning progress.
5. Apply business rules and assurance/freshness checks if required.
6. Return exact data for the exact principal; otherwise deny.

~~~text
function getCourseProgress(request, courseId):
    principal = authenticateRequestOnServer(request)
    if principal is absent:
        return UNAUTHENTICATED

    if !isActive(principal.subjectId):
        return DENIED

    if !canViewProgress(principal.subjectId, courseId):
        return FORBIDDEN

    progress = loadPermittedProgress(principal.subjectId, courseId)
    return OK(progress)
~~~

**Control point:** even if the client sends `role=admin`, `isAuthenticated=true`, or another username, the API must still rely strictly on **verified proof and trusted authorization sources**. Prevent IDOR/BOLA via per-resource authorization.

## 13. Success paths and preventing phishing, replay, and session hijacking

A flow can *function correctly* yet lack security controls. When designing the happy path, know **which control guards each step**.

| Risk | Vulnerable step | Appropriate control |
| --- | --- | --- |
| **Password/OTP phishing** | Client enters evidence into a fake site. | HTTPS/exact origin, prefer phishing-resistant WebAuthn/passkeys when risk demands; clear channels and flow checks. |
| **Credential stuffing** | Bulk password guessing. | Risk-based rate limits, breached-password checks where appropriate, MFA, abuse monitoring. |
| **Challenge/OTP replay** | Resubmitting valid evidence. | Fresh challenges, lifetimes, nonce/flow bindings, blocking OTP reuse within accepted windows. |
| **MFA bypass** | Issuing session after first factor. | Minimal-privilege pending-MFA state; mint full session only after all mandatory factors pass. |
| **Session fixation** | Retaining pre-login session ID. | Issue/rotate fresh session ID upon elevating auth state. |
| **Session hijacking** | Stealing cookies or bearer tokens. | Protected cookies, XSS mitigation, scoped/short-lived tokens, revocation, monitoring, and re-authentication. |
| **CSRF** | Browser sends authenticated cookies unexpectedly. | CSRF tokens or equivalent controls, SameSite as support, origin checks where suitable. |
| **OIDC mix-up / callback tampering** | Accepting callback/tokens from wrong flow or IdP. | Transaction binding, state, issuer, redirect URI, PKCE, nonce, and token verification. |
| **Improper federated account merge** | Merging IdP identities solely by email. | Map issuer+subject, verify control of target accounts before linking. |
| **Recovery abuse** | Swapping authenticators via weak reset paths. | Commensurate recovery/enrollment protections; notify changes and revoke/handle old sessions/credentials. |
| **Post-login privilege abuse** | Swapping IDs or self-declaring roles. | API authorizes by principal, object, action, and context. |

**No single control protects every step.** MFA raises the bar when attackers have one factor; passkeys cut phishing risk; session controls and authorization protect **post-login** operations.

## 14. Logging and testing the success path

Success flows need enough audit trail for operations, anomaly detection, and incident response, without putting secrets in logs.

### Events to observe

- Transaction start and requested method, using non-sensitive transaction IDs.
- Completed authentication methods; whether required MFA/assurance policies passed.
- New session creation, session rotation, or re-authentication prompts.
- Which IdP was used, with internal subject ID and appropriately minimized/redacted identifiers.
- Whether APIs permitted or denied sensitive actions based on authorization checks.
- Security-relevant credential changes, account lockouts, and logouts.

**Never log:** plaintext passwords, OTP codes, TOTP secrets, private keys, raw session IDs, intact access/refresh tokens, or unnecessary biometric data. Internal sessions can be referenced by a separate audit ID or non-reusable derived identifier.

### Meaningful test scenarios

| Scenario | Correct success-path outcome |
| --- | --- |
| Valid credential, policy requires no MFA | Verifier authenticates, issues fresh session, enters exact account. |
| Valid password and mandatory MFA | **Only after** valid MFA is a full session created. |
| WebAuthn assertion with valid challenge/origin/RP ID | Verifier accepts if all other checks pass; spent challenge cannot be reused. |
| OIDC callback with matching state and valid code + PKCE | RP verifies tokens, maps issuer+subject, and opens session for the right account. |
| User authorized to view resource | API accepts valid session/token and returns **only permitted data**. |
| Successful login after anonymous session | Server issues/rotates fresh session ID to stop fixation. |
| Sensitive action requiring re-authentication | Proceeds only with fresh, sufficient assurance context. |

To verify that a success path is **meaningfully secure**, also pair negative tests at each checkpoint: wrong/expired challenge, incomplete MFA, wrong-audience token, revoked session, and unauthorized resource. Those belong to dedicated failure-path tests, proving the success path never skips validation.

## 15. Common misconceptions about "login succeeded"

**Misconception 1 — "Frontend redirected to the dashboard, so the user is authenticated."**  
No. UIs can be tampered with. APIs must independently verify sessions/tokens via trusted mechanisms.

**Misconception 2 — "Knowing the email/username suffices to identify the account owner."**  
No. Identifiers only locate or reference a profile; the verifier must validate evidence bound to it.

**Misconception 3 — "A right password merits a full session even before MFA completes."**  
No. When MFA is mandatory, temporary state only supports completing the challenge; never grant normal access privileges.

**Misconception 4 — "TOTP expires quickly, so it cannot be replayed."**  
No. Codes can still be reused within their validity window unless the server enforces proper anti-reuse controls.

**Misconception 5 — "Passkeys worked, so every request in the session is safe."**  
No. Sessions/tokens can be stolen; each resource still requires authorization and sometimes re-authentication.

**Misconception 6 — "OIDC access tokens and ID tokens are interchangeable."**  
No. Each serves a distinct purpose, audience, and verification ruleset.

**Misconception 7 — "Two accounts with the same email can be auto-linked."**  
No. Federated identity linking must rely on issuer, subject, and proper proof of account control.

**Misconception 8 — "Client sends `mfaPassed=true` so the API knows MFA passed."**  
No. Rely solely on server/IdP-verified auth context, never client-set flags.

**Misconception 9 — "Any HTTP 200 means a security success."**  
No. Check exact business state, verification steps, permissions, data, and flow constraints.

## 16. Self-check exercises

**Question 1.** Name at least four checks the server must complete before creating a session after password + TOTP login.

**Answer:** Verify password via secure storage; confirm TOTP belongs to an enrolled authenticator for the **same account**; confirm code is valid and unused per policy; confirm attempt caps, account status, and MFA policies all pass. The server then issues a fresh session, protects cookies/tokens, and records needed context.

**Question 2.** What must a passkey verifier check inside an assertion?

**Answer:** At minimum applicable WebAuthn checks: fresh challenge matching the transaction, origin/RP ID, registered credential ID and public key, signature, user presence/user verification flags per policy, credential status, and related conditions. Never trust merely because the browser reported "success".

**Question 3.** Why must pending-MFA state never be allowed to call private data APIs?

**Answer:** Because the user satisfied only part of the policy; granting full access before remaining factors pass creates an MFA bypass.

**Question 4.** When an OIDC callback returns `code` and `state`, what must the RP do before creating a session?

**Answer:** Match state/transaction; exchange the code over the right channel with PKCE and client requirements; verify the ID token (issuer, audience, signature, expiration, nonce when needed); map issuer+subject to the exact account; only then establish a valid session.

**Question 5.** A client holds a valid access token yet requests someone else's course progress. Why might the API deny it?

**Answer:** A valid token only authenticates or conveys scoped access; the API must still enforce authorization on the **specific resource** for the authenticated principal.

**Question 6.** Why rotate or mint a fresh session ID after login instead of reusing the anonymous session ID?

**Answer:** To mitigate session fixation: an attacker might already know or control the old ID, so promoting it into an authenticated session lets them hijack access.

**Question 7.** Does an access token with a recently updated **`iat`** prove the user just re-authenticated?

**Answer:** No. `iat` marks token issuance time; a fresh token can come from a refresh token or older SSO session. Rely on trusted authentication context to evaluate freshness per policy.

**Question 8.** Why doesn't mTLS between two services prove the end user completed MFA?

**Answer:** mTLS proves a service/device controls a private key, not human authentication factors. If acting on a user's behalf, separate user authentication/delegation controls are required.

**Question 9.** If a system reports login success yet an API accepts **`role=admin`** from a JSON body to permit data edits, which boundary was violated?

**Answer:** The API trusted client-declared authorization data across the trust boundary. Roles/permissions must be resolved and checked by an authoritative component.

**Question 10.** Identify three critical places requiring replay protection in a success path.

**Answer:** Cryptographic authentication challenges/nonces; OTP codes within their validity window; tokens or request messages protected by expiration, audience checks, and business-appropriate anti-replay/binding controls.

## Key takeaways

An **authentication success path** is a chain of conditions **verified by an authoritative server/IdP**: start a valid transaction, submit and check identity-bound evidence, complete MFA if required, establish a protected session/token, and authorize every API call. Authentication outcomes and authorization decisions remain two separate steps.

Whether implementing passwords, TOTP, passkeys, certificates, or OIDC, preserve the core principles: **right principal, right evidence, right transaction, right issuer and audience, right policy, and right permission scope**. Phishing and replay protections safeguard evidence; cookie/token hardening and session controls safeguard post-login state; authorization and step-up safeguard sensitive actions. A flow counts as securely successful only when **no mandatory verification step is skipped**.
