# External identity provider — Requirements for integrating external identity providers

## 1. How does IdP integration change the authentication problem?

An external identity provider (external IdP) is an authoritative system that authenticates users, which an application relies upon through a protocol and trust agreement. Users prove credential control to the IdP; the application verifies evidence issued by the IdP before deciding whether to create a session and grant access.

In the **Authentication requirements** chapter, IdP integration must be specified as a trust boundary. A goal like "sign in with corporate accounts" must become concrete requirements covering accepted issuers, intended evidence audiences, target accounts, assurance levels, lifetimes, revocation, and failure behavior.

Moving password verification to an IdP does not transfer all of the application's security responsibilities. The application must still protect local sessions, enforce tenant boundaries, map identities accurately, enforce authorization, and terminate access when users lose permissions. A valid signature alone does not prove the bearer is authorized for all data.

The running example throughout this lesson is a multi-tenant administrative portal. Each enterprise may connect its own IdP. Users belonging to tenant A must never access tenant B merely because both use the same identity service or share identical emails.

## 2. Terminology and scope of responsibility

| Component | Role | What to clarify in specifications |
|---|---|---|
| IdP or OpenID Provider | Authenticates subjects and issues protocol evidence | Which issuers are trusted, by which methods, and at what assurance level |
| Relying Party or Service Provider | Application relying on authentication outcomes | How evidence is verified and session-creation conditions |
| Authorization Server | Issues tokens for API access under OAuth | Never assume every issued token serves for sign-in |
| Resource Server | API receiving access tokens | Verify tokens intended for that API and enforce access rights |
| Local identity store | Stores application accounts and identity links | Internal identifiers, tenants, active status, and link history |
| Provisioning service | Creates, updates, suspends, or deletes accounts from authoritative sources | Sync latency and which source governs status |
| Session service | Maintains application sessions post-sign-in | Session age, reauthentication, revocation, and response when IdP is unavailable |

### Choosing the right protocol for the right responsibility

| Protocol or mechanism | Primary role in this context | What must not be inferred automatically |
|---|---|---|
| OpenID Connect, OIDC | Provides authentication and identity layer atop OAuth | Holding an ID token does not grant every permission in the application |
| OAuth | Authorizes resource access via tokens | Any access token is not valid sign-in evidence for every application |
| SAML | Conveys authentication assertions and attributes in federation | Valid signature does not replace audience, recipient, lifetime, and transaction checks |
| SCIM or equivalent provisioning link | Syncs account lifecycles and attributes | Successful sync does not prove a sign-in transaction was authenticated |

An IdP may sit inside the organization or be operated by another party. Either way, the application needs an explicit trust contract. Never use deployment location as an excuse to skip protocol checks.

## 3. From threat model to requirements

Before choosing libraries or writing callbacks, identify assets and failure scenarios. Assets include tenant access rights, privileged accounts, tokens, client credentials, verification keys, and identity data.

| Risk ID | Threat scenario | Requirement objective |
|---|---|---|
| R-01 | Accepting tokens from out-of-scope IdPs or tenants | Bind approved issuers, connections, and tenants |
| R-02 | Using tokens issued for another application or API | Verify token type, audience, and client |
| R-03 | Attacker linking victim's account to their own identity | Link via control-proof evidence, never auto-merge by email |
| R-04 | Injecting or replaying sign-in responses | Transaction binding, anti-CSRF, and anti-replay |
| R-05 | Departed employee retains active application session | Sync suspensions and revoke sessions within measurable bounds |
| R-06 | IdP attributes self-elevate user to administrator | Attribute-to-permission mapping with clear source and scope |
| R-07 | Discovery endpoints or key URLs abused to probe internal networks | Fetch metadata/keys only from trusted configs with network controls |
| R-08 | IdP outage pushes app to open weaker sign-in paths | Specify failure and recovery behaviors preserving assurance |
| R-09 | Tokens, client secrets, or personal data leak into logs | Minimize collection, protect secrets, and filter at source |
| R-10 | Signing key leaked or tenant config tampered with | Key rotation, trust revocation, and change-control workflows |

Each requirement must tie to source risks and accountable components. "Support secure SSO" is insufficient for acceptance. Clarify which responses the app must reject, where it blocks them, and what test evidence proves it.

## 4. Trust profile for each IdP connection

Do not have only a single `sso_enabled` boolean. Every connection needs a configuration profile and accountable owner.

| Attribute | Content to specify |
|---|---|
| Connection ID | Stable internal ID, permitted application tenant, and connection status |
| Protocol | OIDC or SAML plus supported options |
| Issuer | Exact accepted issuer or entity ID |
| Client or SP | Application client ID, audience, or entity ID per environment |
| Endpoints & metadata | Trusted configuration source, refresh rules, and network access permissions |
| Keys & algorithms | Verification key source, permitted algorithms, and key-rotation process |
| Assurance level | Authentication methods, MFA or phishing-resistance requirements, evidence interpretation |
| Identity mapping | External link key, mandatory attributes, and tenant rules |
| Lifecycle | Account creation conditions, suspension, unlinking, and session revocation |
| Operations | Owner, incident contacts, SLAs, audit logs, and how to suspend trust |

### Sample configuration requirement

> **EIP-TRUST-01:** The application may initiate and complete sign-in only via an active, approved IdP connection belonging to the target tenant. Issuer, client ID, redirect URI, and key sources must come from managed configuration; never take them directly from user-supplied claims or URLs at callback.

For OIDC, issuers must match per protocol rules; never strip paths, drop trailing slashes, or use substring matching for "flexibility." A multi-tenant platform can serve many organizations from one ecosystem; beyond issuer, separate tenant conditions may be needed per agreed provider semantics.

Discovery helps retrieve metadata, yet does not establish trust on its own. Applications must know beforehand which issuers are allowed, verify metadata matches the issuer, and control retrieved endpoints. Configuration must never allow calling arbitrary internal URLs, redirecting across foreign domains, or sending credentials to unapproved endpoints.

Client registrations must separate production from test environments with exact redirect URIs, avoiding broad wildcards. If supporting multiple URIs, register and test each per provider matching rules. Changes to connections, issuers, key sources, or permission mappings require access control and audit logs.

## 5. Illustrative OIDC flow requirements

Suppose the admin portal manages sign-in and sessions on a backend. The product profile chooses Authorization Code Flow with PKCE (`S256`); tokens stay on the backend while the browser receives an application session cookie. This is a design choice for the example, not guidance to deploy identically across every client type.

Mobile apps or public clients cannot hold client secrets like backends. Never embed a secret in JavaScript or app packages and treat that client as holding a server-only secret. Client authentication configurations must match the client type and IdP capabilities.

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as App Backend
    participant I as Approved IdP
    participant D as Account & Session Store
    U->>A: Request sign-in for tenant
    A->>D: Save transaction, state, nonce, and PKCE binding
    A-->>U: Redirect to trusted authorization endpoint
    U->>I: Perform authentication
    I-->>U: Redirect back to redirect URI with code & state
    U->>A: Callback
    A->>D: Verify and claim transaction handling
    A->>I: Exchange code with code verifier & proper client auth
    I-->>A: Protocol tokens
    A->>A: Verify token, issuer, audience, and context
    A->>D: Check account, tenant, and session creation rules
    A-->>U: New local session cookie
```

### 5.1. Binding the sign-in transaction

> **EIP-OIDC-01:** Every sign-in must have a short-lived server-side transaction bound to the IdP connection, tenant, redirect URI, and initiating browser context. `state` and `nonce` must be randomly generated, time-limited, and verified for purpose; a transaction must never create multiple successful sessions.

`state` binds the response to the transaction and helps prevent login CSRF. `nonce` binds the ID token to the authentication request. PKCE binds authorization code exchange to the holder of the code verifier. These three serve distinct roles; never drop one simply because another was implemented.

Transactions must save post-sign-in redirect destinations in controlled form, never allowing callbacks to redirect to arbitrary URLs. Never place secrets or unnecessary personal info inside `state` or query strings.

Test multi-tab and concurrent transactions too. Never take the tenant currently shown in the UI to override the tenant bound inside the transaction. Callbacks missing transactions, failing state, mismatching connections, or expired must reject prior to session creation.

Cookie attributes must align with how the IdP returns responses. GET-redirect callbacks vs. POST callbacks behave differently under SameSite. Choose cookie and CSRF controls suited to the actual flow rather than loosening settings blindly to fix callback errors and losing browser protections.

### 5.2. Authorization code exchange

Codes must be sent only to the token endpoint of the bound connection. The backend must supply the matching code verifier, exact redirect URI, and client authentication per approved profile. If using client secrets or client private keys, keep that material in a secrets vault with narrow read access and rotation processes.

Never put codes, code verifiers, client secrets, or tokens into logs. Never let callers specify token endpoints in callbacks. Code-exchange errors must never flip into successful sign-ins or auto-create fallback local accounts.

### 5.3. ID token verification

Verification must use a suitable protocol library and an explicit verification profile. The list below details conditions to specify, without replacing full protocol and profile rules.

| Condition | Mandatory behavior |
|---|---|
| Evidence type | Process ID tokens only where ID tokens are expected; never infer sign-in identity from arbitrary access tokens |
| Algorithm | Accept only configured algorithms; never let token headers expand the allowed list |
| Signature | Verify using keys from the trusted source of the exact connection |
| Issuer | Exact match to issuer bound to the transaction |
| Audience & authorized party | Check `aud` and `azp` per applicable rules to confirm token targets this client |
| Time | Check `exp`, other protocol time claims, and bounded clock skew |
| Nonce | Match transaction nonce when profile requires and nonce was sent |
| Subject | Valid `sub` present to form identity link key |
| Additional bindings | Verify tenant, assurance level, and related data per approved profile |

Never trust decoded claims before verification. Limited routing fields may be inspected, yet trust decisions must rely on known transaction configurations. Headers like `kid` are merely lookup hints within the trusted key set; never a license to fetch an arbitrary key from a URL inside the token.

If the application calls UserInfo, endpoint and access token must belong to the exact connection; returned subject must match the verified ID token's subject before combining attributes. If product APIs accept access tokens, those APIs need their own verification profile including API-specific audience and scopes; checking merely that a token came from the same IdP is insufficient.

## 6. When integrating SAML

SAML differs structurally from OIDC yet demands identical clarity on trust sources, transactions, audiences, and replay defenses. Never mechanically translate OIDC claim names to SAML field names and treat both protocols as identical.

A SAML profile must define:

- IdP and SP Entity IDs, trusted metadata sources, and permitted verification certificates or keys.
- Assertion consumer service endpoints, bindings, audience, recipient, and destination per applicable flow.
- Signature requirements for Response or Assertion, ensuring data consumed is the exact data protected.
- Binding `InResponseTo` to issued requests in SP-initiated flows, alongside `RelayState` controls.
- Time validity and subject confirmation conditions; maximum tolerated clock skew.
- Mechanism recording Response or Assertion IDs to block replay across the entire acceptance window, including clock skew.
- Interpretation of stable identifiers, attributes, and authentication assurance context.

XML signatures must be verified consistently with how parsers select elements. If verification checks one assertion while the application reads another, a valid signature fails to protect the sign-in decision. Use protocol-designed libraries, configure parsers safely, and test duplicate or ambiguous XML structures.

In the example product, accept only SP-initiated flows. Responses unbound to an issued request are rejected. If IdP-initiated sign-in is needed, build a separate profile and risk assessment; never disable transaction-binding checks across all responses to accommodate one exception.

## 7. Linking external identities to application accounts

### 7.1. Use stable issuer-scoped keys

In OIDC, a linking key typically rests on the **issuer and subject** pair. Store connection and tenant scope per product model too. Never treat `sub` as globally unique without the issuer.

In SAML, identifiers must rest on a stable provider agreement specifying issuer scope and subject-identifier semantics. Never assume every NameID is immutable or suitable as an account key.

Email is a mutable contact attribute that can change, be reassigned, or differ semantically across organizations. `email_verified` also does not prove two subjects from two issuers are the same person, or that the person holds membership in a specific tenant.

> **EIP-ID-01:** Applications must not automatically link external identities to existing accounts solely by matching email, display name, or email domain. Linking must rest on pre-bound identities or an approved control-proof workflow.

### 7.2. First-time account creation

Just-in-time provisioning creates accounts upon initial sign-in. This workflow needs explicit conditions, such as a valid invitation, pre-provisioned membership, or an approved tenant onboarding policy.

A valid token bearing a corporate-domain email does not automatically warrant granting an admin account. If allowing domain-based creation, state how domain ownership is verified, membership conditions, and initial role scope. New accounts should receive minimal initial permissions per product policy.

### 7.3. Linking, unlinking, and switching IdPs

Linking additional identities must require proving control over both the current account and the new identity at appropriate assurance. Actions need audit logs, notifications, and collision checks: one external identity must never silently move from account A to account B.

Unlinking must not strand an account without any valid access method outside managed procedures. Switching IdPs, changing issuers, or changing subject-generation schemes requires migration planning; never bulk-update by email and assume identity continuity.

If someone leaves an organization and their email is reassigned to another person, the newcomer must never inherit the old account solely via matching emails. Link states and account history must handle this scenario.

## 8. Authentication assurance and authorization

### 8.1. Determining what the IdP proved

The application needs to know which method the transaction used, when it occurred, and whether it meets the target operation's assurance level. A successful sign-in at an IdP does not implicitly prove MFA or phishing resistance.

In OIDC, claims like `acr`, `amr`, and `auth_time` can aid evaluation, yet meanings must rely on provider contracts. Seeing a string `mfa` in a claim is insufficient to conclude phishing resistance. SAML requires comparable agreements on authentication context.

> **EIP-ASSUR-01:** Sensitive administrative operations must require product-approved assurance levels and proof of authentication timestamp. In the illustrative profile, qualifying authentication must occur at most 5 minutes before the operation. Missing or unrecognized evidence must trigger reauthentication or denial, never silent assurance downgrades.

If using `max_age`, requested authentication contexts, or equivalents, the application must verify the response proves the condition was met. Sending parameters to the IdP alone is insufficient. When reauthentication is required, an IdP returning an existing SSO session immediately does not automatically satisfy freshness requirements.

### 8.2. Access rights still follow dedicated policies

Groups, roles, or attributes from an IdP are inputs to permission decisions. Policy must state which claims are authoritative, which connections may supply those attributes, and the corresponding tenant scope.

- Never map a group named `admin` from any IdP to system-wide administrator.
- Never let arbitrary claims override the tenant bound inside the sign-in transaction.
- Missing, invalid, or unmappable attributes must resolve to a contract-safe privilege floor, never defaulting to high privileges.
- Application-level suspension must override a successful authentication result from the IdP.
- Changes to group-to-permission mappings must be governed and traceable as authorization policy changes.

For instance, a group `finance-reviewers` grants report-review rights only within that connection's tenant. Product-wide configuration admin rights need a distinct policy and matching authoritative source.

## 9. Account lifecycle and access revocation

### 9.1. Decoupling sign-in from lifecycle synchronization

Having SSO does not imply having deprovisioning. If an application queries the IdP only at sign-in, a user disabled at the source may keep using local sessions for hours.

Specifications must answer who creates accounts, which source governs active status, how changes are detected, and when all checkpoints must enforce them. Provisioning APIs, events, status introspection, or periodic sync can be used; any choice must prove its time bounds.

| ID | Illustrative requirement | Required evidence |
|---|---|---|
| EIP-LIFE-01 | When an app admin suspends an account, new requests with in-scope app sessions and tokens must be rejected across all regions within at most 60 seconds of commit | Test all verifiers, including caches holding stale entries |
| EIP-LIFE-02 | When the authoritative identity source records user disablement, in-scope app access must stop within at most 5 minutes | Measure from source event, through sync, to rejection across regions |
| EIP-LIFE-03 | Suspension or membership removal must prevent new session creation, even if ID tokens or assertions remain cryptographically valid | Signing in with valid evidence for a suspended account must fail |

The 60-second and 5-minute bounds are illustrative decisions. To achieve 5 minutes, detection, transport, processing, and cache convergence budgets must sum inside that limit. For instance, 4-minute max detection plus 1-minute max enforcement meets budget; a 5-minute polling job plus 1-minute processing exceeds it.

If an IdP provides sync slower than the target, teams must alter architecture or adjust requirements via explicit risk decisions. Never commit to targets the application cannot observe or enforce.

### 9.2. Revocation scope must be inventoried

Web sessions, refresh tokens, app access tokens, IdP-issued tokens, and integration credentials may have distinct revocation mechanisms. Local sign-out does not guarantee SSO sessions at the IdP or sessions in other apps ended.

A self-contained access token can still be accepted until expiration if APIs verify only signatures. If stopping access within 60 seconds is required, architecture needs state checks, security versions, or equivalents meeting that bound. Pushing an event to a queue does not prove all APIs enforced it.

Applications must distinguish:

1. User signing out of current session.
2. Revoking all local sessions for the account.
3. Ending SSO sessions or handling IdP logout notifications.
4. Suspending trust in an IdP connection due to a trust incident.
5. Revoking API credentials or access outside web session lifecycles.

If supporting back-channel logout or similar notifications, authenticate the source, audience, event contents, and replay defenses per protocol. Never let an arbitrary public request carrying `sub` or `sid` log someone else out.

### 9.3. Do not re-enable accounts from late data

Provisioning events can be retried or arrive out of order. Version numbers, source timestamps, or ordering mechanisms are needed so stale updates never re-activate a suspended account. Account restoration must be a permitted state transition backed by source evidence.

## 10. Key management, client credentials, and trust incidents

### 10.1. IdP verification keys

Applications must have key-fetching and caching strategies. During normal IdP rotation, old and new keys overlap briefly; during key compromise, response must outpace planned rotation.

A requirement profile should state:

- Trusted metadata and JWKS or certificate sources per connection.
- Refresh cadence, cache TTL, and limits on using stale data when key sources fail.
- Handling unknown `kid`s: bounded refresh allowed, then reject if still no valid key matches.
- Refresh rate-limiting and request coalescing so forged tokens cannot trigger query storms against the IdP.
- Emergency mechanism to block a key or connection, even while cached.

> **EIP-KEY-01:** Without a matching trusted key or when signature verification fails, no session may be created. Key-fetch failures must never skip signature checks, accept unconfigured algorithms, or substitute keys from another connection.

If cached keys are permitted during network errors, state clear lifetimes and conditions. A non-expired cache does not prove a key remains unrevoked. Emergency suspension needs an independent control path suited to incident response targets.

### 10.2. Credentials used by the application to call the IdP

Client secrets or client authentication keys must be managed as service secrets: separated per environment, least-privilege access, never logged, owned, and rotatable. If credential overlap is allowed during planned rotation, bound the duration and revoke old credentials post-cutover.

Never reuse one secret across environments purely to simplify deployment. Never send credentials to endpoints learned from untrusted URLs. Upon suspected compromise, revoke and rotate credentials while assessing potentially misissued tokens, sessions, and permissions.

### 10.3. Suspending trust in a connection

> **EIP-INC-01:** The product must have a controlled administrative operation to suspend an IdP connection. In the illustrative profile, suspension must block new sign-ins and invalidate sessions bound to that connection across all regions within at most 60 seconds of commit.

Sessions must store their connection source to enforce this requirement. Storing only a `user_id` without source or trust-version info may prevent scoped connection-level revocation.

## 11. Availability and recovery during IdP incidents

IdP outages must never become excuses to allow sign-ins without valid evidence. Simultaneously, applications must anticipate user and operational impact.

| Scenario | Behavior to specify |
|---|---|
| Authorization or token endpoint unresponsive | Set timeouts and retry budgets; create no new sessions; show retryable message |
| Key fetch fails with valid cache present | Use cache only within approved conditions and lifetimes; never relax policies |
| No matching key found | Deny sign-in; log secret-filtered internal reason |
| User status sync failing | Apply data-staleness bounds and risk policy; alert before breaching revocation SLA |
| Active local session valid | May continue policy-permitted actions if local checks pass; never auto-extend session due to IdP error |
| Action requires fresh reauthentication | Without qualifying evidence, action cannot proceed |
| Connection or key suspected compromised | Use emergency suspension and revocation workflow; never keep trusting via normal cache policy |

Never silently enable local password sign-in for everyone when SSO fails. If the organization needs emergency accounts, give them narrow scope, approved protection methods, explicit permissions, per-use alerts, and post-use reviews. Emergency paths must never become routine ways to bypass tenant policies.

Restoring configs or databases from old backups must never re-enable suspended connections, revive revoked secrets, or reactivate old sessions. Restore workflows must reconcile trust states and revocation events before opening services.

## 12. Data, logging, and operational evidence

Request only scopes and attributes required for defined purposes. Display names, avatars, org groups, or member lists can be personal data with distinct usage bounds. Never request extra fields merely because the provider offers them.

| Data | Illustrative protection requirement |
|---|---|
| Client secrets, private keys, code verifiers | Secrets vault or protected short-lived storage; limited access and data age |
| Authorization codes, ID/access/refresh tokens, SAML assertions | Never log verbatim to logs, internal redirect URLs, analytics, or error messages |
| Session cookies & transaction data | Protect per server/client model; keep hidden from scripts when unneeded |
| Issuer, subject, and account links | Control read, modification, retention, and deletion rights per data policy |
| Sign-in, linking, suspension, and config-change events | Log correlation ID, connection, tenant, internal account, outcome, and reason label |

With backend-managed sessions in the example, tokens need not be exposed to browser JavaScript. Session cookies need protective attributes, lifetimes, and request-forgery defenses. Other client types require tailored protection profiles instead of copying this model blindly.

Inspect gateways, proxies, tracing systems, error reporters, and support dashboards too. Never disable one log line in the callback and conclude leaks are gone.

Useful metrics include sign-in success rates per connection, verification errors by category, key cache age, suspension sync latency, and revocation convergence time. Set alerts around contractual thresholds. Never use real tokens as diagnostic data or metric labels.

## 13. Sample requirement profile and test traceability

Suppose enterprise tenants require OIDC, invite-only account creation, admin privileges using phishing-resistant methods agreed with the IdP, and stopping access when users leave the org. The product profile can lock in these requirements:

| ID | Concrete requirement | Risk and enforcement point |
|---|---|---|
| EIP-PROF-01 | Accept only issuers and IdP tenants inside approved connections; app tenant derives from server-side transaction | R-01; config and callback |
| EIP-PROF-02 | Use Authorization Code with PKCE S256; transactions expire in 5 minutes and complete at most once | R-04; sign-in backend and transaction store |
| EIP-PROF-03 | ID tokens must pass signature, algorithm, issuer, audience, time, nonce, and profile checks | R-02, R-04; verifier |
| EIP-PROF-04 | First-time accounts are created only with valid invitations; never auto-link by email | R-03; identity service |
| EIP-PROF-05 | Map groups only from approved sources within tenant scope; privileged roles follow separate policies | R-06; authorization service |
| EIP-PROF-06 | Local suspension takes effect in 60 seconds; upstream source disablement takes effect in 5 minutes, including active sessions | R-05; provisioning, session store, all verifiers |
| EIP-PROF-07 | Missing keys or IdP errors must not create sessions by skipping checks; cached data has explicit age bounds | R-08, R-10; key service and sign-in coordinator |
| EIP-PROF-08 | Never log codes, tokens, assertions, or secrets; emit events for all link and config changes | R-09, R-10; entire data-collection pipeline |

The 5-minute and 60-second figures are illustrative choices for this profile. Before implementation, document IdP capabilities, latency budgets, and infrastructure conditions required to meet them. An externally dependent requirement lacking commitments or measurements must be flagged as a design gap.

### Behavioral acceptance scenarios

```gherkin
Scenario: Token with valid signature but wrong audience
  Given a sign-in transaction for client A
  And an ID token with a valid signature intended only for client B
  When the callback processes that token
  Then no application session is created
  And an internal error label is logged without logging the token

Scenario: Do not merge accounts by matching email
  Given an internal account linked to issuer I1 and subject S1
  And an identity from issuer I2 sharing the same email
  When identity I2 signs in for the first time
  Then it does not auto-link into the existing account
  And proceeds only via an approved onboarding or linking workflow

Scenario: Do not switch tenants via callback data
  Given a server-side transaction belonging to tenant A and connection IA
  When the callback carries parameters or claims requesting access to tenant B
  Then no session is created for tenant B
  And no tenant B permissions are granted to the user

Scenario: Replayed callback creates no extra session
  Given a transaction that already completed sign-in successfully
  When replaying the same callback or sending two concurrent requests
  Then the transaction cannot succeed a second time

Scenario: Unknown keys are not auto-trusted
  Given a token carrying a kid absent from the trusted key set
  When bounded key refresh still finds no matching key
  Then sign-in is rejected
  And no key is fetched from an arbitrary URL inside the token

Scenario: Suspension blocks existing sessions too
  Given a user with active sessions across all regions
  When local suspension commits at T0
  Then all new in-scope requests are rejected at or after T0 plus 60 seconds
  And new sign-ins are also rejected even with cryptographically valid IdP evidence

Scenario: IdP outage does not lower assurance
  Given an admin action requiring fresh authentication within 5 minutes
  And the user holds only evidence older than the limit
  When the IdP is unavailable
  Then the admin action is not permitted to execute
  And no weaker sign-in path is auto-enabled
```

For SAML, add test cases for wrong recipient, audience, `InResponseTo`, expiration, replayed assertions, and XML structures where the verified element differs from the element consumed by the app. For provisioning, test late arrivals, retries, out-of-order events, and disconnections. For key rotation, test normal overlap, revoked keys, and floods of unknown `kid` requests.

## 14. Common specification mistakes

| Phrasing or decision | Why it is insufficient | How to clarify |
|---|---|---|
| "Trust all tokens from the chosen ecosystem" | May span many issuers, tenants, and other apps | Lock down exact issuers, audiences, connections, and tenant rules |
| "Matching email means same person" | Emails change, get reassigned, or span sources | Use stable scoped identity keys and linking workflows |
| "Valid signature allows sign-in" | Skips time, purpose, and transaction binding | Check completely per protocol and product profile |
| "SSO enabled handles offboarding" | App sessions hold independent lifecycles | Specify provisioning, local status, and revocation SLA |
| "Map all role claims directly" | Tenant IdPs might grant out-of-scope roles | Control claim sources and permission boundaries |
| "Having MFA suffices for privileged actions" | Unclear method, freshness, and phishing resistance | Agree on assurance semantics and verify evidence |
| "Skip checks when IdP errors" | Turns dependency failures into takeovers | Define failure behavior and controlled emergency paths |
| "App logout means global logout" | SSO sessions and other apps may stay active | State exact scope and capability of each logout mechanism |

## 15. Deliverables required before implementation

A complete IdP integration specification must provide trust profiles for each connection, flow diagrams, protocol verification rules, account-linking keys, and session-creation conditions. Dedicated decisions are needed for authorization, assurance levels, user lifecycles, revocation, data protection, and dependency-outage behavior.

Development teams must trace from every risk to requirements, enforcement components, and test evidence. Operations teams must know how to rotate keys, suspend connections, handle deprovisioned users, and restore systems without reviving revoked trust states.

The desired outcome is an unambiguous contract: which evidence the application trusts, within what scope, for how long, under what conditions, and how it stops trusting when those conditions no longer hold.
