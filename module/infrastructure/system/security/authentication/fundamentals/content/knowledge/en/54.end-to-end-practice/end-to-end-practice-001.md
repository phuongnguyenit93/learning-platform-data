# Drawing an Authentication Flow — End-to-End Authentication Flow Modeling Practice

> **Chapter:** End-to-End Practice  
> **Topic:** Drawing an authentication flow  
> **Scope:** Security Authentication Fundamentals — hands-on modeling and testing of authentication flows from enrollment, sign-in, MFA/passkey, federation, token issuance, session, API access, service identity to account recovery. Learners produce diagrams with trust boundaries, messages, states, security controls, failure paths, and test cases.

## Practice Objectives

After this lesson, you can:

1. Translate business requirements into the scope and actors of an authentication flow.
2. Identify system boundaries, trust boundaries, principals, credentials, and protected resources.
3. Draw flows using sequence diagrams and data-flow diagrams.
4. Distinguish authentication, authorization, session establishment, and token validation.
5. Describe password + MFA, passkey/WebAuthn, and OIDC Authorization Code + PKCE.
6. Specify nonce, state, challenge, expiry, one-time consume, issuer, audience, and proof-of-possession in the right places.
7. Draw success paths, failure paths, retry, cancel, timeout, revoke, and recovery paths.
8. Annotate trust assumptions, sensitive data, key operations, and audit events.
9. Analyze replay, phishing, token theft, session fixation, account takeover, and confused-deputy risks on the diagram.
10. Convert diagrams into test cases with preconditions, actions, and expected results.

## 1. Why Draw an Authentication Flow?

An authentication flow is the sequence of interactions among the user, client, identity provider, authenticator, token service, resource server, and dependencies to prove identity and then grant access.

A good diagram helps answer:

- Who initiates the transaction?
- Which component collects the credential?
- Where is the authentication proof sent?
- Which component verifies the proof?
- To which recipient does the identity provider issue the result?
- Where is the token/session created and stored?
- What does the resource server check before executing an action?
- What happens when a challenge expires, a dependency times out, or the user cancels?
- How is access revoked after a compromise?

If you only draw a single arrow from the user to the login server labeled “authenticated”, the diagram does not show trust boundaries, transaction binding, token validation, or replay protection.

### An Authentication Flow Is Not a Single Screen

A complete flow typically has multiple phases:

1. Enrollment and identity binding;
2. Authentication transaction;
3. Factor verification;
4. Authentication result;
5. Token or session establishment;
6. Authorization at the resource;
7. Refresh, reauthentication, and revocation;
8. Recovery when a credential is lost.

Not every system needs all phases in a single request, but the design must identify the phases and the secure links between them.

## 2. Running Practice Problem

We model an enterprise profile management application with a web client and a mobile client. Users can sign in with password + MFA, passkey, or enterprise SSO. After authentication, the application calls an API to view profiles. Users can sign out, revoke sessions, and recover accounts when losing a factor.

### Business Requirements

- Individual users have accounts in the identity provider;
- Enterprises can sign in via an external OIDC identity provider;
- The web client and mobile client are public clients;
- The API only accepts access tokens dedicated to the API;
- Viewing sensitive profiles requires appropriate permissions;
- Adding or removing a factor requires recent authentication;
- Recovery tokens must have an expiry and be single-use;
- Users can revoke created sessions;
- All credential, factor, and session changes emit audit events.

### Example Technical Assumptions

| Component | Responsibility |
| --- | --- |
| User | Initiates sign-in and uses resources |
| Browser/mobile app | Public client, renders UI and coordinates transactions |
| Identity provider (IdP) | Manages accounts, credentials, factors, and issues tokens |
| Authenticator | Passkey, security key, or MFA application |
| External enterprise IdP | Authenticates organizational users |
| Authorization server | Token endpoint component belonging to the IdP |
| API gateway | Routes requests to resource servers, enforces edge controls |
| Profile API | Resource server protecting profiles |
| Session store | Stores session/revocation state by design |
| KMS/HSM | Protects private signing keys |
| Audit pipeline | Records data-minimized events |

In a real system, a product may combine the IdP and authorization server or split them into multiple services. Diagrams should reflect the actual deployment rather than assuming component names correspond to separate processes.

## 3. Conventions Before Drawing

### Actors, Components, and Data Stores

- Actor: user, administrator, external attacker;
- Component: browser, mobile app, IdP, token endpoint, API;
- Data store: account database, credential store, session store, audit store;
- External dependency: enterprise IdP, email provider, MFA provider, KMS;
- Protected resource: profile, transaction, or API operation.

### Messages

Each message should specify:

- Sender → receiver;
- Protocol/endpoint;
- Data or proof sent;
- Transaction identifier;
- Validation at the receiver;
- Security property to achieve;
- Failure result.

### Colors and Symbols in Diagrams

In practical diagrams, you can standardize on:

- Solid arrow: request;
- Dashed arrow: response or asynchronous notification;
- Bounding box: trust boundary;
- Cylinder: data store;
- Key annotation: cryptographic operation;
- Warning annotation: untrusted input or failure path.

Do not rely on color alone; labels and legends must be sufficient to read the diagram in grayscale or with assistive tools.

## 4. Start from Scope and Trust Boundaries

Before drawing messages, identify trust domains. Each time data crosses a boundary, you need to know who can read, modify, forge, or replay it.

### Trust Boundaries in the Problem

1. User ↔ browser/mobile device;
2. Browser/mobile ↔ application backend/IdP over the Internet;
3. Client ↔ external enterprise IdP;
4. IdP ↔ account/credential/session database;
5. IdP ↔ KMS/HSM;
6. Client ↔ API gateway;
7. Gateway ↔ profile API;
8. Service ↔ audit pipeline.

### High-Level Data-Flow Diagram

`````````mermaid
flowchart LR
    U["User"] --> C["Browser / Mobile public client"]
    C -->|TLS requests| I["Identity Provider"]
    I --> DB[("Account and credential store")]
    I --> MFA["Authenticator / Passkey"]
    I --> KMS["KMS / HSM"]
    I -->|OIDC redirect| EIDP["Enterprise IdP"]
    C -->|Bearer access token| GW["API Gateway"]
    GW --> API["Profile API"]
    API --> DATA[("Protected profile data")]
    I --> AUD["Audit pipeline"]
    API --> AUD
`````````

### Boundary Table

| Boundary | Data Crossing | Primary Risk | Controls to Draw |
| --- | --- | --- | --- |
| User/device → client | Identifier, password, user gesture | Phishing, malware, shoulder surfing | TLS, trusted origin, UI context |
| Client → IdP | Authorization request, challenge response | Injection, CSRF, replay | State, nonce, PKCE, origin validation |
| IdP → database | Credential verifier, account state | Database compromise, unauthorized read | Access control, hashing, encryption, audit |
| IdP → KMS | Signing request | Key misuse, privilege escalation | Workload identity, key policy, audit |
| Client → API | Access token | Theft, replay, wrong audience | TLS, token validation, sender constraint |
| Gateway → API | Principal/context | Header spoofing, confused deputy | Strip untrusted headers, authenticated service hop |
| Component → audit | Security event | Secret leakage, log tampering | Redaction, integrity, access control |

### Verification Questions

- Is the client a public client?
- Are any secrets embedded in the mobile/browser bundle?
- Does the API validate tokens itself or trust headers from the gateway?
- Does KMS accept requests from unauthorized workloads?
- Does the audit pipeline receive raw tokens or passwords?

## 5. Drawing Flows with Sequence Diagrams

Sequence diagrams show message ordering over time. Each participant is an actor/component; each arrow is a request/response or event.

### Rules

- Draw chronologically from top to bottom;
- Explicitly show requests and responses;
- Place conditions in `alt`/`opt` branches;
- Show retry/timeout/cancel;
- Place trust boundaries or notes where messages cross boundaries;
- Mark states created, consumed, or revoked;
- Do not collapse multiple security checks into a single “validate” box.

### Password + MFA Sequence Diagram

`````````mermaid
sequenceDiagram
    actor User
    participant Browser
    participant IdP
    participant CredDB as Credential Store
    participant MFA as Authenticator
    participant KMS
    User->>Browser: Enter identifier and password
    Browser->>IdP: POST sign-in over TLS
    IdP->>CredDB: Load account and password verifier
    CredDB-->>IdP: Verifier and account status
    IdP->>IdP: Verify password, rate limit, risk policy
    alt Password invalid or account denied
        IdP-->>Browser: Generic authentication failure
        Browser-->>User: Safe error and next step
    else Password valid, MFA required
        IdP->>MFA: Issue transaction-bound challenge
        MFA-->>User: Display challenge context
        User->>MFA: Approve or enter one-time proof
        MFA->>IdP: Return signed/verified result
        IdP->>IdP: Check transaction, expiry and one-time use
        alt MFA invalid, expired or denied
            IdP-->>Browser: Authentication not completed
        else MFA valid
            IdP->>KMS: Sign token using approved key
            KMS-->>IdP: Signature result
            IdP-->>Browser: OIDC result / authorization code
        end
    end
`````````

The diagram focuses on ordering. In the detailed design, you must specify the MFA protocol, challenge binding, token delivery, client session, and how the authorization code is checked.

## 6. Modeling the Password + MFA Flow

### Steps

1. Client creates a transaction and sends the identifier;
2. IdP applies rate limiting and checks account state;
3. IdP verifies the password verifier;
4. Policy engine determines whether MFA is required;
5. IdP creates a challenge bound to the transaction, subject, and factor;
6. Authenticator verifies user gesture/OTP/push;
7. IdP checks the result, expiry, attempt limit, and replay;
8. IdP records the authentication context;
9. IdP completes the authorization flow and issues the code/token per protocol;
10. Client creates an application session according to the architecture.

### States to Model

| State | Transition Condition | Constraints |
| --- | --- | --- |
| Initiated | Client starts login | Random transaction ID, TTL |
| Primary verified | Valid password | Rate limit and account policy |
| MFA pending | Challenge issued | Challenge bound to transaction/factor |
| MFA verified | Valid proof | Expiry, attempt limit, one-time consume |
| Authenticated | Policy completed | Authentication context recorded |
| Denied | Invalid credential/policy | No session/token issued |
| Expired | Past TTL | Transaction cannot continue |
| Cancelled | User cancels | State closed and audited |

### Common Design Mistakes

- Challenge not bound to the login transaction;
- MFA response accepted multiple times;
- Client decides on its own that MFA succeeded;
- Challenge has an overly long TTL;
- Retries create multiple parallel challenges;
- MFA provider error mistaken for wrong password;
- Recovery fallback bypasses assurance requirements.

### Challenge Verification Pseudocode

`````````text
function verifyMfa(transactionId, challengeId, proof):
    tx = loadTransaction(transactionId)
    require tx exists
    require tx.state == "MFA_PENDING"
    require now < tx.expiresAt
    require challengeId == tx.challengeId
    require challenge.subject == tx.subject
    require challenge.transactionId == transactionId
    require verifyProof(challenge.factor, proof)
    require atomicConsume(challengeId)
    markTransactionAuthenticated(tx)
`````````

The pseudocode illustrates invariants. In a real implementation, `verifyProof` and `atomicConsume` must guarantee consistency when multiple requests or regions process concurrently.

## 7. Modeling the Passkey/WebAuthn Flow

The passkey flow relies on challenge-response using a public-key credential. The client initiates the ceremony, the authenticator creates an assertion, and the relying party server verifies it.

### Registration

1. User already has a session with sufficient assurance;
2. Client requests registration options;
3. Server creates a random challenge with short TTL bound to the subject;
4. Browser calls WebAuthn create;
5. Authenticator creates the credential and returns the attestation response;
6. Server verifies challenge, origin, RP ID hash, type, and fields per policy;
7. Server stores the credential public key and necessary metadata;
8. Server writes an audit log and notifies of enrollment.

### Authentication

1. Client requests assertion options;
2. Server creates a new challenge and transaction state;
3. Browser calls WebAuthn get;
4. Authenticator verifies user presence/verification per policy and signs the assertion;
5. Client sends the assertion to the server;
6. Server checks challenge, origin, RP ID hash, signature, credential, flags, and counter/backup semantics per authenticator type;
7. Server consumes the challenge once and completes authentication;
8. Server updates session/token per policy.

### Passkey Sequence Diagram

`````````mermaid
sequenceDiagram
    actor User
    participant Browser
    participant RP as Relying Party Server
    participant Auth as Authenticator
    User->>Browser: Choose passkey sign-in
    Browser->>RP: Request assertion options
    RP->>RP: Create random challenge and transaction
    RP-->>Browser: challenge, rpId, allowCredentials, timeout
    Browser->>Auth: WebAuthn get()
    Auth-->>User: User verification prompt
    User->>Auth: Verify with local gesture
    Auth-->>Browser: Signed assertion
    Browser->>RP: Submit assertion and transaction reference
    RP->>RP: Verify origin, rpIdHash, challenge, signature, flags
    RP->>RP: Atomically consume challenge
    RP-->>Browser: Authentication result
`````````

### Invariants to Record

- Challenge is generated by the server and unpredictable;
- Challenge has a TTL and is consumed only once;
- Origin and RP ID are checked accurately;
- Credential must belong to the right subject/allowlist;
- User verification requirement matches the assurance policy;
- Assertion cannot be reused for another transaction;
- Enrollment requires a sufficiently strong session;
- Credential deletion/revocation is audited and notified.

Do not treat attestation as mandatory in every use case. Attestation requirements depend on the threat model, privacy, and ecosystem; state the policy explicitly instead of trusting all authenticators by default.

## 8. Modeling OIDC Authorization Code + PKCE

For web/mobile public clients, Authorization Code Flow with PKCE protects the authorization code if the code is intercepted or redirected to another client.

### Creating the Transaction

The client generates:

- Random state to bind the callback to the request;
- Random nonce for the ID token per OIDC;
- Temporary secret code verifier;
- Code challenge as S256 of the verifier;
- Exact pre-registered redirect URI.

The client stores transaction state securely, bound to the browser/app context and TTL.

### Authorization Request

The client redirects the user to the authorization endpoint with `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, `nonce`, `code_challenge`, and `code_challenge_method=S256`.

### Callback and Token Exchange

1. IdP authenticates the user and checks consent/policy;
2. IdP redirects the authorization code and state back to the redirect URI;
3. Client compares state against the pending transaction;
4. Client sends code, verifier, `client_id`, and `redirect_uri` to the token endpoint;
5. Authorization server verifies code, redirect URI, PKCE verifier, client, and expiry;
6. Token endpoint issues tokens;
7. Client validates the ID token per OIDC requirements;
8. Client creates a local session or uses the access token per design.

### OIDC Sequence Diagram

`````````mermaid
sequenceDiagram
    actor User
    participant Client
    participant AS as Authorization Server
    participant IdP
    participant API as Resource Server
    User->>Client: Start sign-in
    Client->>Client: Generate state, nonce, verifier and S256 challenge
    Client->>AS: Authorization request with PKCE
    AS->>IdP: Authenticate user if needed
    IdP-->>AS: Authentication result
    AS-->>Client: Redirect with code and state
    Client->>Client: Validate state
    Client->>AS: Token request with code and verifier
    AS->>AS: Validate code, redirect URI and PKCE
    AS-->>Client: ID token and access token
    Client->>Client: Validate ID token and nonce
    Client->>API: Request with access token
    API->>API: Validate access token and authorization
    API-->>Client: Protected resource response
`````````

### Distinguishing Tokens

- ID token: authentication result intended for the OIDC client;
- Access token: credential to access the resource server;
- Refresh token: credential to obtain new access tokens per policy.

Do not send an ID token to an API as an access token. Do not use an access token to prove login to a client unless specified by the protocol.

## 9. Drawing API Access and Authorization

Successful authentication does not automatically permit every action. The resource server must verify the token and authorization policy server-side.

### Token Validation Checklist

- Select issuer from trust configuration;
- Verify signature using keys published by the issuer over a trusted channel;
- Allowlist algorithms;
- Validate issuer;
- Validate audience;
- Validate expiry and not-before;
- Validate token type/profile;
- Validate scope/permissions;
- Validate tenant and subject binding;
- Validate authentication context/freshness when the action requires it;
- Apply revocation/introspection/version policy if applicable.

### API Sequence Diagram

`````````mermaid
sequenceDiagram
    participant Client
    participant Gateway
    participant API as Profile API
    participant Policy
    participant Data as Profile Store
    Client->>Gateway: HTTPS request with access token
    Gateway->>Gateway: Edge checks and request limits
    Gateway->>API: Forward request and trusted context
    API->>API: Validate token issuer, signature, audience, time
    API->>Policy: Authorize subject, scope, tenant and action
    Policy-->>API: Allow or deny
    alt Allowed
        API->>Data: Read permitted profile fields
        Data-->>API: Profile data
        API-->>Client: Success response
    else Denied
        API-->>Client: Safe authorization error
    end
`````````

### Gateway Trust

If the gateway forwards user/role headers to the API, the API must know those headers were produced by the gateway after stripping any headers with the same names from the client. A header such as `X-User-ID` sent by the client itself is not proof of identity.

### Authorization Decision

Explicitly specify:

- Subject;
- Resource;
- Action;
- Scope/role;
- Tenant boundary;
- Context/assurance;
- Policy version;
- Decision and reason code.

Do not embed all authorization logic in the UI or trust roles from client-side state.

## 10. Drawing the Session Lifecycle

A session is the state maintained after authentication. You need to represent create, rotate, use, refresh, expiry, and revoke.

### State Model

| State | Meaning | Transition |
| --- | --- | --- |
| Anonymous | No session yet | Login succeeds |
| Authenticated | Newly created session | Valid request |
| Active | Session still valid | Refresh/reauthentication |
| Step-up required | Action needs higher assurance | Complete step-up |
| Expired | Past idle/absolute TTL | Sign in again |
| Revoked | Revoked | Cannot be reused |

### Session Security

- Rotate session ID after login and privilege elevation;
- Cookies have appropriate `Secure`, `HttpOnly`, and `SameSite`;
- Protect against CSRF for state-changing requests;
- Idle timeout and absolute timeout;
- Revoke server-side on logout or compromise;
- Session list allows users to manage devices;
- Do not log session cookies;
- Do not let logout only delete the client cookie while the server session remains active.

### Refresh

If using refresh token rotation:

- New token replaces old token;
- Old token cannot be reused;
- Reuse detection can revoke the token family;
- Client handles concurrent refreshes in a controlled manner;
- Revoke/logout updates state within SLA;
- Refresh tokens are stored in a place appropriate for the client type.

## 11. Drawing Account Recovery and Factor Replacement

Recovery is the flow to re-verify account ownership when credentials or factors are no longer available.

### Recovery Flow

1. User requests recovery;
2. Service applies rate limiting and anti-enumeration response;
3. Proof is sent via a registered channel or identity proofing workflow;
4. User completes independent verification;
5. Server checks token purpose, TTL, signature/reference, and single-use;
6. User sets up a new credential/factor;
7. Server revokes old factors/sessions/tokens per policy;
8. Send notification and write audit log;
9. Monitor risk after recovery.

### Recovery Sequence Diagram

`````````mermaid
sequenceDiagram
    actor User
    participant App
    participant Recovery
    participant Channel as Verified Recovery Channel
    participant Account as Account Service
    User->>App: Request account recovery
    App->>Recovery: Submit identifier
    Recovery->>Recovery: Rate limit and generic response
    Recovery->>Channel: Send one-time recovery reference
    Channel-->>User: Recovery instructions
    User->>App: Open recovery page and prove ownership
    App->>Recovery: Submit recovery proof
    Recovery->>Recovery: Verify purpose, expiry and one-time state
    Recovery->>Account: Replace credential/factor and revoke old state
    Account-->>Recovery: State updated
    Recovery-->>User: Recovery completed and security notice
`````````

### Recovery Threats to Annotate on the Diagram

- Email mailbox compromised;
- Link leaked in URL/log/referrer;
- Email scanner consumes the link;
- Token replayed;
- Factor reset without reauthentication;
- Support social engineering;
- Old sessions not revoked;
- Recovery response reveals account existence.

## 12. Drawing Service-to-Service Authentication

Not only users need authentication. Workloads/services must also prove identity to the receiving service.

### Client Credentials Example

1. Workload has an identity issued by the platform;
2. Workload authenticates to the authorization server using a registered client authentication method;
3. Authorization server checks client identity and scope;
4. Token is issued with the target service's audience;
5. Workload calls the API;
6. Resource server validates signature/issuer/audience/scope and workload policy.

### Sequence Diagram

`````````mermaid
sequenceDiagram
    participant Workload
    participant AS as Authorization Server
    participant KMS
    participant API as Internal API
    Workload->>AS: Client authentication
    AS->>AS: Validate workload identity and policy
    AS->>KMS: Sign audience-bound access token
    KMS-->>AS: Signature
    AS-->>Workload: Short-lived access token
    Workload->>API: Request with access token
    API->>API: Validate token and workload scope
    API-->>Workload: Allow or deny
`````````

### Constraints

- Client credentials must not be embedded in public clients;
- Workload identity is bound to service/account/environment;
- Tokens have narrow audience and short lifetime;
- Scope aligns with required actions;
- Private keys/secrets reside in a secret manager or appropriate HSM/Keystore;
- Rotation/revocation has inventory and owner;
- Do not trust source IP as the sole identity.

## 13. Drawing Failure Paths, Retry, and Degraded Mode

Diagrams with only the success path often miss parts that easily cause bypasses or outages.

### Failures to Represent

- Invalid credential;
- Account disabled/locked;
- MFA denied/expired/provider timeout;
- Passkey unavailable/origin mismatch;
- OIDC state/nonce/PKCE failure;
- Token signature/issuer/audience failure;
- JWKS/KMS/database/session store unavailable;
- API authorization denied;
- Recovery proof invalid/replayed;
- User cancel and transaction timeout.

### Failure Semantics

| Error | Safe Behavior |
| --- | --- |
| Credential invalid | Deny, rate limit, non-enumerating message |
| MFA invalid/expired | Do not complete authentication; old challenge cannot be reused |
| MFA provider timeout | Service error/approved degraded policy; do not silently skip MFA |
| Unknown signing key | Refresh JWKS with limits; do not skip signature check |
| JWKS unavailable | Use still-trusted cached keys per policy; unknown keys rejected |
| Introspection timeout | Fail-closed after cache TTL or approved degraded policy |
| Database unavailable | Do not assume account/credential is valid |
| KMS signing unavailable | Do not issue tokens with unauthorized keys |
| Session store unavailable | Do not forge sessions or treat unverified cookies as trusted |
| Recovery token replay | Deny and log event |

### Retry

- Retry only on transient errors and operations with safe semantics;
- Use deadlines, backoff, jitter, and a retry budget;
- Do not infinitely retry password/MFA submissions;
- Do not create a new challenge while an old transaction is still pending;
- Idempotency keys must be bound to the operation and principal;
- Record retry counts to detect retry storms.

### Degraded Mode

For each action, document:

- Which dependency is unavailable;
- Which action can continue;
- Which evidence remains sufficient to decide;
- TTL of cache/last-known-good;
- Fail-closed conditions;
- Approver and audit.

Do not use a single global “auth bypass” flag for the entire system.

## 14. Mapping Threats and Security Controls onto the Flow

Each message crossing a trust boundary needs corresponding threats/controls.

| Message/Step | Threat | Control | Test |
| --- | --- | --- | --- |
| Password submit | Credential theft, brute force | TLS, password hashing, rate limit | Invalid/repeated attempt |
| MFA challenge | Push fatigue, OTP replay | Transaction binding, TTL, one-time consume | Deny/replay/expiry |
| Passkey assertion | Origin confusion, replay | Origin/RP ID/challenge/signature validation | Wrong origin/reused challenge |
| OIDC redirect | CSRF, code interception | State, nonce, PKCE, exact redirect URI | State/verifier mismatch |
| Token issuance | Key misuse, overbroad scope | KMS policy, audience/scope restriction | Unauthorized signing/scope |
| API request | Token theft, confused deputy | Issuer/audience/signature/authz | Wrong issuer/audience/tenant |
| Session refresh | Token reuse | Rotation, family detection | Reuse old refresh token |
| Recovery | Account takeover | Independent proof, single-use, notify | Replay and enumeration |
| Service call | Workload spoofing | Workload identity, mTLS/token audience | Wrong identity/credential |

### Threat Annotation

On the diagram, you can attach IDs such as T-01, T-02. Beside each threat record:

- Attacker precondition;
- Action;
- Impact;
- Preventive control;
- Detective signal;
- Response/revoke action;
- Evidence/test reference.

This helps reviewers trace from the diagram to the risk register and test suite.

## 15. Sensitive Data and Logging in the Flow

The diagram should distinguish data traversing messages from data permitted in logs.

### Data Classification

| Data | Reference Classification | Logging |
| --- | --- | --- |
| Password | Restricted secret | Do not log |
| OTP/TOTP seed/recovery code | Restricted secret | Do not log |
| Access/refresh/ID token | Restricted credential | Do not log raw value |
| Session cookie | Restricted credential | Do not log |
| Authorization code | Sensitive short-lived credential | Do not log raw value |
| Subject reference | Confidential/pseudonymous | Log only when needed with access control |
| Client ID/audience | Internal metadata | May log per policy |
| Outcome/reason code | Operational/security metadata | Structured logging |
| Request ID | Correlation metadata | Log per policy |
| IP/device context | Personal/security data | Minimize, retention, and access control |

### Event Example

`````````json
{
  "event_name": "auth.login.succeeded",
  "event_time": "2026-11-22T07:15:20Z",
  "subject_ref": "sub-hmac-31a9",
  "client_id": "web-portal",
  "auth_method": "passkey",
  "assurance": "policy-defined",
  "session_ref": "sess-ref-01",
  "request_id": "req-7d11",
  "outcome": "success"
}
`````````

The illustrative event contains no raw credentials. A pseudonymous reference is still linkable data and requires retention/access policies.

## 16. From Flow Diagram to Test Plan

Every message and state transition needs positive, negative, and boundary tests.

### Test Case Template

| Field | Content |
| --- | --- |
| Test ID | Unique ID |
| Flow/Threat ID | Step or threat on the diagram |
| Precondition | Account, client, key, session, policy |
| Input/action | Request or operation to verify |
| Expected decision | Allow/deny/challenge |
| Expected state | Before/after state |
| Side effect | Whether token/session/record is created |
| Evidence | Log, response, audit event, trace |
| Cleanup | Revoke session/token or reset fixture |

### Example: Wrong Audience

`````````yaml
test_id: AUTH-FLOW-API-007
flow_step: API token validation
precondition:
  token_signature: valid
  issuer: trusted-issuer
  audience: another-api
action: Call profile API with the token
expected:
  decision: deny
  protected_action: not_executed
  session_created: false
  audit_reason: wrong_audience
`````````

### Example: Replay MFA Challenge

`````````text
Given a valid MFA challenge bound to transaction A
When the same proof is submitted a second time
Then the second submission is rejected
And transaction A cannot be completed twice
And no second session or token is issued
And an audit event records the replay attempt
`````````

## 17. Step-by-Step Practice Process

Follow this order to produce a reviewable authentication flow.

### Step 1 — Write Context

Document:

- Business action to protect;
- User/service principal;
- Client type;
- Identity provider;
- Authentication method;
- Protected API/resource;
- Assurance requirement;
- Recovery requirement.

### Step 2 — Component Inventory

List browser/mobile, IdP, authenticator, token endpoint, API gateway, resource server, session store, database, KMS, and audit pipeline.

### Step 3 — Draw Trust Boundaries

Draw ownership and trust domains. Mark external IdP, browser, device, network, KMS, and resource API.

### Step 4 — Draw Success Sequence

Draw messages in order. Record data and transaction references at each step. Separate authentication result from authorization decision.

### Step 5 — Add States and Invariants

Record state transitions, TTL, one-time consume, issuer/audience, proof binding, session rotation, and revoke.

### Step 6 — Add Failure Branches

Draw invalid credential, MFA deny, timeout, cancel, replay, dependency outage, and authorization deny.

### Step 7 — Attach Threats/Controls

Attach threat ID, preventive control, detective event, response, and owner.

### Step 8 — Create Test Matrix

Each trust boundary and transition has positive/negative tests. Verify side effects, not just HTTP status.

### Step 9 — Review and Version

Record owner, version, date, assumptions, unresolved risks, and approval. Update when protocol, client, issuer, key, or recovery policy changes.

## 18. Comprehensive Practice: Drawing the Flow for the Profile Application

### Prompt

Draw an end-to-end diagram meeting these requirements:

1. Users sign in with passkey or password + MFA;
2. Employees can choose enterprise SSO via OIDC;
3. Public clients use Authorization Code + PKCE;
4. The API only accepts access tokens with a dedicated audience;
5. Viewing profiles checks scope and tenant;
6. Sessions have expiry, logout, and revoke;
7. Users can recover when losing a passkey;
8. Credential/factor changes emit audit events;
9. MFA provider outage does not automatically skip MFA;
10. Tokens/secrets do not appear in logs.

### Reference Diagram

`````````mermaid
flowchart TD
    U["User"] --> APP["Web / Mobile public client"]
    APP --> CHOOSE{"Choose authentication method"}
    CHOOSE --> PK["Passkey ceremony"]
    CHOOSE --> PW["Password verification"]
    CHOOSE --> SSO["OIDC Authorization Code + PKCE"]
    PW --> MFA["MFA challenge if policy requires"]
    PK --> IDP["Identity Provider"]
    MFA --> IDP
    SSO --> IDP
    IDP --> TOKEN["Issue audience-bound tokens"]
    TOKEN --> APP
    APP --> GW["API Gateway"]
    GW --> API["Profile API"]
    API --> AUTHZ["Validate token and authorize scope/tenant"]
    AUTHZ --> DATA[("Profile data")]
    APP --> SESSION["Session management"]
    APP --> REC["Account recovery"]
    REC --> IDP
    IDP --> AUD["Audit and monitoring"]
    API --> AUD
`````````

### Items to Add Before Approval

- Separate sequences for each authentication method;
- OIDC state, nonce, verifier/challenge, and exact redirect URI;
- Passkey origin, RP ID, challenge, signature, and user verification;
- MFA transaction binding, expiry, rate limit, and replay;
- Token issuer, audience, algorithm, expiry, and key rotation;
- Gateway stripping untrusted identity headers;
- API authorization by subject, tenant, scope, and action;
- Session ID rotation, idle/absolute timeout, and revoke;
- Recovery proof, one-time token, notification, and revoking old sessions;
- Failure paths for KMS, database, JWKS, MFA, and IdP;
- Logging redaction and audit events;
- Owner and test evidence for each control.

## 19. Common Mistakes When Drawing Authentication Flows

| Mistake | Why Dangerous | How to Fix |
| --- | --- | --- |
| A single “login” arrow | Cannot review proofs or trust boundaries | Draw each request/response |
| Not separating authn/authz | Login success mistaken for permission for every action | Separate token validation and policy decision |
| Skipping enrollment | Factors can be added by an attacker | Draw enrollment and recovery |
| No failure paths | Unknown system reaction when a dependency fails | Add alt/timeout/cancel/retry |
| Missing issuer/audience | Tokens can be used on wrong resources | Explicitly record validation at recipient |
| Missing state/nonce/PKCE | Transactions exposed to CSRF/interception | Draw binding values and validation |
| Missing one-time consume | Challenges/codes/recovery can be replayed | Record atomic consume |
| Trusting client headers | Principal can be spoofed | Trust only context created and protected by the gateway |
| Not drawing session lifecycle | Logout/revoke goes unverified | Draw create/rotate/expire/revoke |
| Not drawing recovery | Recovery becomes a bypass | Review as a separate authentication flow |
| Missing KMS boundary | Signing keys can be misused | Draw signer identity and key policy |
| Missing logging | Secrets can leak into telemetry | Classify events and redaction |
| Testing only success | Misses replay, wrong audience, and outages | Test negative, concurrency, and failure |
| No owner/version | Diagram quickly becomes stale | Version, owner, review trigger |

## 20. Acceptance Test Suite

| Test | Input/Scenario | Expected Result |
| --- | --- | --- |
| Flow completeness | Review the full diagram | Includes enrollment, login, token, API, session, recovery |
| Trust boundary | Send requests across each boundary | Receiver has validation/controls |
| Password success | Valid credential | Authentication continues per policy |
| Password failure | Invalid credential | No session/token created |
| Password spraying | Multiple accounts probed | Rate limiting/detection triggers |
| MFA success | Valid challenge | Transaction completes exactly once |
| MFA replay | Resubmit proof | Rejected, no second token created |
| MFA expiry | Submit after TTL | Rejected |
| MFA provider outage | Provider timeout | Assurance is not bypassed |
| Passkey success | Valid assertion | Correct subject verified |
| Passkey origin | Wrong origin | Rejected |
| Passkey RP ID | Wrong RP ID hash | Rejected |
| Passkey replay | Already consumed challenge | Rejected |
| Passkey enrollment | Weak session adds factor | Reauthentication required |
| OIDC state | State mismatch | Callback rejected |
| OIDC nonce | Nonce mismatch | ID token rejected |
| PKCE verifier | Wrong verifier | Token endpoint rejects |
| Redirect URI | Unregistered URI | Authorization server rejects |
| Code replay | Authorization code used twice | Token endpoint rejects |
| ID/access confusion | Send ID token to API | Resource server rejects |
| JWT signature | Invalid signature | Resource server rejects |
| JWT issuer | Untrusted issuer | Resource server rejects |
| JWT audience | Different API audience | Resource server rejects |
| JWT expiry | Expired token | Resource server rejects |
| Scope | Missing scope | Authorization denied |
| Tenant | Tenant mismatch | Cross-tenant access denied |
| Gateway header | Client sends trusted header itself | Gateway strips/overwrites |
| Session fixation | Pre-login session ID | Session ID is rotated |
| Session logout | Use session after revoke | Server rejects within SLA |
| Refresh reuse | Use old refresh token | Family reuse policy triggers |
| Recovery enumeration | Existing/non-existing account | Consistent public response |
| Recovery replay | Use already consumed token | Rejected |
| Recovery session | Complete recovery | Old sessions/tokens handled per policy |
| Service identity | Wrong workload identity | Resource server rejects |
| KMS permission | Unauthorized workload signs | KMS denies and audits |
| JWKS outage | Cannot fetch key set | Use only trusted cached keys; unknown key fails closed |
| Session store outage | Store unavailable | Do not forge sessions |
| Logging | Secret marker flows through | Marker does not appear in logs |
| Audit | Credential/factor change | Event has actor, subject, time, and outcome |
| Retry | Dependency timeout | Deadline/backoff caps retries |
| Cancel | User cancels MFA/SSO | Transaction closes, no session issued |
| Concurrent consume | Two requests use same challenge | Only one request succeeds |

## 21. Authentication Flow Completion Checklist

- **Scope:** Are business actions, users, clients, IdP, and resources clear?
- **Actors:** Are user, client, authenticator, service, admin, and external provider drawn?
- **Trust boundary:** Are all trust domains and data flows marked?
- **Credential:** Are enrollment, verification, rotation, and revoke present?
- **MFA/passkey:** Are challenge, origin/RP ID, expiry, user verification, and replay described?
- **Federation:** Are issuer, redirect URI, state, nonce, PKCE, audience, and signature verified?
- **Token:** Are ID/access/refresh clearly distinguished; are scope/audience/lifetime right?
- **API:** Does the resource server validate tokens and authorization server-side?
- **Session:** Are create, rotate, refresh, expire, logout, and revoke drawn?
- **Recovery:** Proof, one-time token, factor replacement, and session revoke?
- **Service identity:** Workload principal, client auth, audience, and secret lifecycle?
- **Failure:** Invalid, denied, timeout, outage, retry, cancel, and degraded mode?
- **Privacy:** Sensitive claims, passwords, OTPs, tokens, and logs protected?
- **Audit:** Event, actor, subject, request ID, and outcome?
- **Threat:** Phishing, replay, theft, fixation, confused deputy, and privilege escalation?
- **Testing:** Positive, negative, replay, concurrency, tenant isolation, and outage?
- **Ownership:** Does the diagram have owner, version, date, assumptions, and review triggers?

### Self-Check Questions

1. What minimum actors and components does an authentication flow require?
2. Why are trust boundaries more important than merely drawing network topology?
3. What bindings do state, nonce, and PKCE verifier protect?
4. Why must a passkey challenge be consumed only once?
5. Which fields of an access token must a resource server validate?
6. Why is an ID token not an access token?
7. How does session revocation differ from deleting a client cookie?
8. How can recovery create an MFA bypass path?
9. Why must an API gateway not trust identity headers sent by the client?
10. Which branches should be added so a diagram reflects outages and degraded mode?

## Conclusion

**A reviewable authentication flow must show who sends what proof across which trust boundary, which component verifies it, what state is created, and what permissions are granted or revoked.** Start from scope, actors, and assets; draw success sequences for password/MFA, passkey, and federation; then separate token validation, API authorization, session lifecycle, and recovery. Each step needs transaction binding, expiry, one-time semantics, issuer/audience validation, audit, and proper failure behavior. Finally, attach threats/controls/tests to each boundary so the diagram becomes a design and verification document, not just an illustration of a login flow.
