# Designing an Authentication Flow

A complete authentication flow must explain more than "the user enters the right credentials and logs in successfully." The design needs to specify who authenticates the user, how the application trusts the result, when a session is created, when re-authentication is required, and what happens when the user loses an authenticator or the account is locked.

This practice lab builds a flow for a **hypothetical internal document management portal**. Learners need to produce an implementable and testable design while keeping a clear boundary between identity authentication and operation authorization. The timeouts and policies below are exercise choices, not default values prescribed by a standard.

## 1. Problem Statement and Exit Criteria

The portal serves employees and administrators, logging in through an organization-selected Identity Provider—IdP. The application has a web frontend and backend on the same origin. Accounts are pre-provisioned via HR workflows; self-registration into the portal using only a matching domain email is not permitted.

The design must satisfy:

- Employees log in via the IdP; the portal does not collect IdP passwords or OTP codes.
- An application session is created only when both the authentication result and internal account conditions are valid.
- Administrative permission-granting operations require a stronger or fresher authentication context per the policy agreed with the IdP.
- The browser holds only an opaque application session identifier cookie; IdP-related tokens are managed backend-side.
- Invalid, replayed, expired, or incomplete callbacks must terminate the corresponding login attempt without creating a session or elevating authentication level.
- Account locking, recovery, authenticator changes, and logout must have clear session-handling behavior.

Deliverables for the exercise include a sequence diagram, state model, temporary and session data tables, re-authentication policy, failure branches, and a test matrix. Implementing an identity provider or writing a custom OIDC library from scratch is not yet required.

Workload identities and native mobile apps require separate client designs. Do not use the browser cookie flow verbatim as the authentication mechanism for all client types in the system.

## 2. Architectural Choice for the Exercise

The illustrative design uses a backend acting as a **Backend for Frontend — BFF**. The backend is an OIDC client capable of holding client credentials; the browser redirects to the IdP but does not directly exchange the authorization code for tokens.

OIDC adds an identity layer on top of OAuth 2.0. This exercise chooses **Authorization Code Flow combined with PKCE using `S256`**. RFC 9700 recommends PKCE for confidential clients and requires protecting redirect flows against attacks such as CSRF or code injection. Source: [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html).

| Component | Responsibility in the Design |
|---|---|
| Browser | Renders UI, performs redirects, and sends session cookie |
| Backend/BFF | Creates login transactions, handles callbacks, exchanges code, validates tokens, and manages sessions |
| IdP | Authenticates users, manages authenticators, and issues protocol responses |
| Internal account store | Maps external identities to internal users, account state, and memberships |
| Authorization layer | Decides what a user may do on each resource |

The project team must pre-configure issuer, client ID, redirect URI, and client authentication method with the IdP. Do not select a token endpoint or key source from an arbitrary URL supplied by an untrusted callback or token.

In this exercise, only one IdP is approved. When expanding to multiple IdPs, add defenses against issuer confusion, tenant mapping, and per-provider configuration; simply adding an "IdP address" input box does not meet those requirements.

## 3. Defining States and Trust Boundaries

Separate the state of a **login attempt** from the state of an **authenticated session**:

| Object | Illustrative State | Meaning |
|---|---|---|
| Login transaction | `PENDING` | Awaiting response from IdP, user not yet proven authenticated |
| Login transaction | `PROCESSING` | One callback has claimed exclusive processing rights |
| Login transaction | `COMPLETED`, `FAILED`, `EXPIRED` | Attempt has ended and must not be reused |
| Application session | `ACTIVE` | Has verified identity and valid session lifetime |
| Application session | `REVOKED`, `EXPIRED` | No longer usable to access protected resources |

A `PENDING` transaction must not access authenticated APIs. Similarly, successful authentication at the IdP does not mean the portal must create a session: the internal account may be locked, unprovisioned, or lack membership.

A failed login attempt does not automatically invalidate all valid sessions already existing in the browser. For example, a replayed old callback must be rejected, but should not become a way for an outsider to arbitrarily log out a victim. Whether to preserve or revoke existing sessions must be based on specific events and policies.

## 4. Creating a Login Transaction

When the user chooses to log in, the browser calls the BFF initiation endpoint. This design uses `POST /auth/start`, bound to a pre-login context and appropriate CSRF protection. The BFF generates independent random values for each attempt:

| Value | Role |
|---|---|
| `state` | Binds the callback to the initiating transaction and browser |
| `nonce` | Binds the ID Token to the corresponding authentication request |
| `code_verifier` | Secret for the PKCE attempt, held only by the backend in this design |
| `code_challenge` | Value derived from the verifier to send to the authorization endpoint |

With `S256`, the challenge is computed from the SHA-256 hash of the verifier, then base64url-encoded without padding. The mechanism and verifier requirements are defined in [PKCE — RFC 7636](https://www.rfc-editor.org/rfc/rfc7636.html). In implementation, use the transaction-generation capabilities of the chosen library with a cryptographic random source rather than assembling from timestamps or user IDs.

A server-side record may contain:

```yaml
transactionId: login-tx-example
purpose: LOGIN
stateReference: server-held-reference
browserBindingReference: pre-login-browser-context
expectedIssuer: https://idp.example
clientId: document-portal
redirectUri: https://portal.example/auth/callback
nonceReference: server-held-reference
pkceVerifierReference: encrypted-temporary-storage
requestedContext: workforce-login-policy
returnRoute: /documents
expiresAfterSeconds: 300
state: PENDING
```

This is an illustrative schema; references are not values usable as real tokens. Transaction data is stored in a dedicated store with restricted access and a time-to-live. The verifier must be retrievable to exchange the code, so an irreversible hash of it cannot be stored alone.

`returnRoute` is selected from allowed internal routes, never accepting an arbitrary external URL to redirect to after login. The browser-binding context must be protected, not merely a transaction ID appearing publicly in the URL.

Each tab can have its own transaction; do not share a single `latestNonce` or `latestVerifier` variable across all login attempts. Also limit the number of pending transactions so the initiation endpoint does not become an unbounded temporary data generator.

## 5. Happy-Path Sequence Diagram

```mermaid
sequenceDiagram
    participant U as Browser
    participant B as Backend/BFF
    participant I as IdP
    participant A as Internal Account Store
    participant S as Session Store
    U->>B: POST /auth/start with valid context
    B->>B: Generate state, nonce, PKCE, and transaction
    B-->>U: Redirect to authorization endpoint
    U->>I: OIDC request with code challenge
    I->>I: Authenticate and apply MFA policy
    I-->>U: Redirect back to callback with code, state
    U->>B: GET /auth/callback?code=...&state=...
    B->>B: Verify binding, claim transaction processing rights
    B->>I: Exchange code with verifier and client authentication
    I-->>B: Token response
    B->>B: Validate result and authentication context
    B->>A: Look up user by issuer, subject
    A-->>B: Active account, valid membership
    B->>S: Create new server-side session
    B-->>U: Session cookie and redirect to internal route
```

The request sent to the IdP uses `response_type=code`, scope containing `openid`, registered redirect URI, along with `state`, `nonce`, `code_challenge`, and `code_challenge_method=S256`. Only request additional scopes or claims when functionality genuinely requires them.

The authorization code appears in the code flow callback, but access tokens and refresh tokens must not be placed in UI URLs in this design. The callback page should not include unnecessary third-party resources; logging configuration must avoid capturing full queries containing the code. After processing, redirect to a clean application URL.

## 6. Designing Callback Processing in Verification Order

A callback is untrusted input. Having a parameter named `code` does not prove it was issued by the expected IdP for the current attempt. The BFF needs to verify input structure, transaction, browser binding, and expiration before proceeding.

Processing rights for the transaction must be claimed atomically, such as transitioning `PENDING` to `PROCESSING` if state and expiration still match. If two callback requests arrive concurrently, only one request may proceed. Attempts that fail after processing starts are terminated; the user can initiate a new attempt rather than reusing a code whose exchange status is uncertain.

After exchanging the code via a server-side channel, use an OIDC library to validate the ID Token against the trust configuration:

| Item | What to Verify in Design |
|---|---|
| Issuer | `iss` matches configured issuer |
| Audience | `aud` contains client ID; handle `azp` per specification and applicable profile |
| Token protection | Verify signature, key, and approved algorithms in this design |
| Timing | Token is not expired; time checks and clock skew tolerance are explicitly configured |
| Attempt binding | `nonce` is present and matches because the initial request sent nonce |
| Context | `acr`, `auth_time` satisfy policy when requested by the flow |

Details are specified in [OpenID Connect Core, Section ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation). Do not treat JWT decoding as token validation.

A conceptual flow can be written as:

```text
handleCallback(request):
    input = parseAndValidateCallbackParameters(request)
    tx = loadPendingTransactionBoundToBrowser(input.state, request)
    claimTransactionOnce(tx)

    if input represents an IdP error:
        finishTransactionAsFailed(tx)
        return safeLoginFailure()

    tokens = exchangeCodeAtConfiguredIdP(input.code, tx.pkceVerifier)
    identity = validateOidcResult(tokens, tx)
    requireRequestedAuthenticationContext(identity, tx)

    account = findProvisionedAccount(identity.issuer, identity.subject)
    requireActiveAccountAndCurrentMembership(account)
    requireCompatibleCurrentBrowserSession(account, tx)

    session = createFreshServerSession(account, identity, tx)
    finishTransactionAsCompleted(tx)
    return sessionCookieAndAllowedRedirect(session, tx.returnRoute)
```

This is a description of responsibilities, not complete code to copy into production. Error branches, timeouts, state races, and rollbacks must also be implemented; a new session must not be exposed to the browser before session-creation conditions complete. If final processing fails after creating a temporary session record, there must be a way to revoke or clean up that record.

Account mapping uses the verified issuer and subject pair. In this exercise, email serves only for contact or display; do not automatically merge two accounts because of matching emails. Nor should a stale callback silently switch the account of a browser session that has moved to another user; switching accounts is a separate intent requiring explicit handling.

## 7. Application Session Management

Upon successful login, the BFF generates a new, random session ID containing no personal information. Do not directly promote a pre-login session identifier into a privileged session by keeping the same ID. Example cookie:

```http
Set-Cookie: __Host-portal_session=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute. `HttpOnly` restricts JavaScript from reading the cookie, while `SameSite` is a supporting layer against CSRF. These attributes and session lifecycle management requirements are explained in [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

This design chooses a top-level `GET` callback via query and `SameSite=Lax` for appropriate binding cookies. If switching to a cross-site `POST` callback, cookie behavior must be re-evaluated; do not disable state or browser-binding checks just to make the callback work.

In this exercise, internal configuration can be chosen as:

```yaml
loginTransactionTtlSeconds: 300
sessionIdleTimeoutMinutes: 15
sessionAbsoluteTimeoutHours: 8
sensitiveOperationAuthenticationMaxAgeSeconds: 300
```

Values must be tuned to system risk and needs. Idle timeout and absolute timeout are enforced server-side; refresh tokens do not infinitely extend the application session's absolute timeout.

The session store can hold internal user ID, issuer/subject reference, creation and activity timestamps, absolute expiration, revocation state, authentication context, and relevant authentication timestamp. Tokens stored backend-side must be protected according to usage purpose with restricted read permissions; do not log raw tokens in audit events.

`HttpOnly` does not prevent an XSS script from sending requests using the current session. The portal still needs output protection, script source controls, and application-level safeguards. A BFF reduces certain token exposure paths but does not make the UI immune to XSS.

### CSRF Protection for Cookie-Based Operations

For state-changing operations, the design uses the framework's CSRF mechanism or a backend-verified synchronizer token, combined with appropriate origin checks. Do not use `GET` to grant permissions or change authenticators. Source: [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

The login transaction `state` does not replace CSRF tokens for post-login APIs. The two values are used in different contexts; the design must show where each type is created, transmitted, and verified.

## 8. MFA and Step-Up for Sensitive Actions

The IdP is responsible for executing authentication factors. The portal only uses verified results according to the integration contract. Do not accept an `mfaPassed: true` field sent by the browser to elevate session level.

MFA requires distinct authentication factors; a password plus a PIN verified by the same mechanism does not automatically constitute two factors. Resetting or changing factors can also create a bypass if weakly designed. See [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

In this exercise, administrative permission-granting operations have a dedicated policy: the result must achieve the context agreed upon by the organization with the IdP, and the authentication timestamp must be no older than five minutes. The context name is a value in the integration contract; do not assume an arbitrary `acr` string equals a NIST level.

If the current session does not satisfy this, the BFF creates a new transaction with `purpose=STEP_UP`, bound to the current user, session, and permission-granting intent. Upon return, both identity and context must be verified; authenticating a different account must not elevate the original session.

OIDC provides the `auth_time` claim and `max_age` parameter; the meaning of `acr` must be interpreted according to the applicable profile. The token issuance time `iat` does not replace when the user was actually authenticated. Source: [OpenID Connect Core, ID Token section](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

After a successful step-up, the user reconfirms the sensitive action via a valid request. The BFF still verifies role-granting permission, tenant, and target account at execution time. Step-up does not grant regular employees administrative permissions they have not been approved for.

If the IdP does not return the required claims or returns a weaker context than required, the sensitive action remains blocked. Do not relax conditions merely because the user returned to the callback successfully.

## 9. Token Refresh, Logout, and Revocation

If the BFF needs refresh tokens to call delegated services, refresh happens server-side. In this exercise, token scopes are limited to functionality and refresh tokens are not requested just to have an extra token type. Protection, rotation, or token binding must align with IdP support and the client model. See [RFC 9700, Token Protection section](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.2).

A refresh failure must not reconstruct permissions from stale invalid data. When concurrent requests occur, the BFF needs to coordinate refresh so requests do not corrupt a rotation chain or overwrite new tokens with old results.

The design must distinguish these events:

| Event | Handling in the Illustrative Design |
|---|---|
| Portal logout | Revoke session at server and clear corresponding cookie |
| End session at IdP | Use supported integration mechanism if product requires SSO logout |
| Internal account lock | Block access per account state and handle related sessions |
| User requests logout on all devices | Revoke user's session set within confirmed scope |
| Account compromise detected | Trigger incident handling, related sessions, and authenticators |

Logout is initiated via a CSRF-protected operation in this design. Deleting the cookie while leaving the server-side session intact does not achieve revocation if the session ID was exposed. Conversely, logging out of the portal does not automatically prove the SSO session at the IdP and all tokens of other systems have been destroyed.

For an account lock to take effect on active sessions, the portal needs a state-checking path or a revocation mechanism with a defined latency bound. The design team must specify how to implement and test it, rather than checking `active` once at login and ignoring all subsequent changes.

## 10. Recovery and Changing Authenticators

In this architecture, password or authenticator recovery is performed at the IdP per organizational process. The portal does not add its own "enter email to bypass MFA" form. If a support screen is needed, it only directs users to the approved process.

For token-based recovery flows, important properties include cryptographic randomness, expiration, single-use, and protection against account enumeration or excessive requests. Changing a password alone is also insufficient to address all consequences of an account compromise. Source: [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

The capstone design needs to answer: who confirms the recovery request, what pre-established evidence can be used, how the user is notified, and how old sessions are handled. Do not trust recently changed recovery information if the account itself is suspected of compromise.

After recovery, the design requires the user to go through the normal login flow again before using the portal. Business permissions are not expanded because the user just went through support. For administrative accounts, changing or removing authenticators requires strict conditions and appropriate audit evidence.

## 11. Failure Branches to Specify Before Implementation

| Scenario | Expected Behavior |
|---|---|
| Missing state, invalid browser binding, or expired transaction | Reject callback, do not create a new session |
| Callback already claimed for processing or already finished | Do not reprocess code and do not create a second session from that attempt |
| User cancels authentication at IdP | Terminate transaction, allow actively initiating another attempt |
| Token endpoint timeout or invalid code reported | Do not treat user as logged in; terminate attempt per design |
| Invalid issuer, audience, nonce, or invalid token | Do not create or elevate session |
| Cannot verify key under bounded key refresh policy | Do not bypass signature verification to proceed |
| Internal account locked or lacks membership | Do not issue portal access session even if IdP authenticated |
| Step-up context not met | Do not execute sensitive action |
| Session store cannot verify trusted state | Do not serve protected resources by guessing session validity |

User-facing messages should be understandable and include a support reference ID, without containing tokens, verifiers, client secrets, or unnecessary internal details. Logs need to distinguish protocol errors, account denials, and infrastructure failures so operations teams can pinpoint root causes.

Between the IdP and BFF, rate-limiting responsibilities must be divided: the IdP protects authenticator entry steps; the BFF protects transaction creation, callbacks, and support endpoints. Do not rely solely on a single IP address since users may share networks; also avoid creating mechanisms that make it easy for outsiders to mass-lock accounts.

## 12. Capstone Test Matrix

The following scenarios are criteria for learners to build tests, not test results from a live system:

| Group | Test Case | Evidence to Observe |
|---|---|---|
| Success | Valid login with provisioned account | New server session exists, proper cookie, and correct internal identity |
| Binding | Move callback from browser A to B | No session created for B from that transaction |
| Replay | Send two concurrent callbacks for same transaction | Only one callback claims processing rights |
| Multi-tab | Open two independent login attempts | No cross-mixing of nonce or verifier across attempts |
| Token | Tamper with issuer, audience, nonce, or signature | Each case blocked before session creation |
| Account | IdP authenticates validly but portal account is locked | No new access session |
| Identity | Two subjects share the same display email | Accounts are not automatically merged |
| Session fixation | Pre-login identifier known by another party | Authenticated session uses new ID; old ID cannot access |
| CSRF | Send permission-granting request missing CSRF token | Permissions do not change |
| Step-up | IdP returns low context or stale auth timestamp | Sensitive function remains blocked |
| Step-up | Re-authenticate with a different user | Original user's session is not elevated |
| Authorization | Regular employee completes step-up | Still lacks administrative grant permission if policy disallows |
| Revocation | Lock account while a session is active | Access blocked within declared latency contract |
| Logout | Resend cookie of a revoked session | Server rejects that session |
| Infrastructure | Transaction store or session store fails | No fallback branch allowing login |
| Privacy | Inspect logs, URLs, and error responses | No access tokens, refresh tokens, or auth secrets exposed |

For each denied case, also inspect side effects: no active new session, no unauthorized authentication level update, and no sensitive business execution. An error screen does not prove the backend did nothing beforehand.

## 13. Finalizing the Design Document

Learners can self-review their design using three consecutive questions: where does this fact come from, which component verifies it, and which decision is allowed to rely on it? If the answer is only "the frontend sent it" or "the token looks well-formed", a trust boundary is missing.

The handover package needs to identify IdP configuration sources, client secret management, temporary data and timeouts, session creation/revocation, MFA and step-up contracts, user support flows, failure matrix, and test evidence. If using a specific Java library or framework, add configuration and tests matching the chosen version rather than reimplementing protocol verification inside a controller.

A good authentication flow ends with a session holding a verified identity, still consistent with account state, and revocable. From that session, every operation on a resource must still pass through the application's own authorization decision.
