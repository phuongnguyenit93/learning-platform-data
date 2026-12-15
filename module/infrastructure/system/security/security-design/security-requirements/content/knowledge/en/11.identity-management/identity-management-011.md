# Identity federation

## 1. What is identity federation?

**Identity federation** enables a system to rely on authentication assertions or identity attributes provided by another party within an explicitly established trust relationship.

For example, an enterprise lets employees use corporate accounts to sign into a vendor's project management portal. The enterprise handles employee authentication; the project portal verifies the received evidence and decides which data the person may access.

Identity federation does not mean the application "trusts everything sent by the login provider." The application must define:

- Which issuing organizations are trusted and within what scope.
- Which types of evidence are accepted.
- How evidence is verified.
- How external identities map to internal accounts.
- Which attributes can influence access permissions.
- What happens when users are locked, signing keys rotate, or the identity provider suffers an outage.

In security requirements design, the goal is turning "support enterprise login" into an implementable, testable, and operable contract. Configurations and time thresholds in this lesson exemplify a hypothetical system, not universal product defaults.

## 2. Parties and trust boundaries

### 2.1. Primary roles

| Component | Responsibility |
|---|---|
| User | Initiates login and performs business requests |
| Identity provider — IdP | Authenticates users, issues evidence per agreed protocol and policy |
| Relying party — RP / Service provider — SP | Validates evidence, links accounts, creates sessions, enforces access policies |
| Browser | Redirects or transports messages; not a trusted source for received content |
| Resource service / API | Verifies access evidence intended for it and resource permissions |
| Federation administrator | Configures issuers, endpoints, keys, attribute mappings, and tenant scopes |

RP is commonly used in OpenID Connect; SP is commonly used in SAML. One product may play multiple roles, so specs must clarify roles per connection.

For instance, an identity broker acts as RP toward an enterprise IdP while acting as IdP toward downstream apps. Downstream apps trust the broker and its transformation rules; do not overlook this link during risk analysis.

### 2.2. General trust flow

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as RP/SP Application
    participant I as Configured IdP
    participant P as Internal Account & Permission Policy
    U->>B: Open application
    B->>A: Request login
    A->>B: Initiate login transaction
    B->>I: Redirect to selected IdP
    I->>U: Authenticate per policy
    I-->>B: Protocol response
    B->>A: Deliver response to callback
    Note over A,I: Verify correlation and exchange code if protocol requires
    A->>A: Validate evidence per profile
    A->>P: Map identity, check status and membership
    P-->>A: Internal decision
    A-->>B: Create session or reject
```

This is a conceptual flow. With OIDC Authorization Code Flow, the callback carries an authorization code; the app exchanges it at the token endpoint and validates the ID token. With SAML Web Browser SSO using POST, the response carries an assertion per the chosen profile.

Crucially, evidence passing through the browser must still be verified server-side before creating sessions or granting permissions.

## 3. How do federation, SSO, OAuth, and provisioning differ?

| Concept | Problem solved | What is not automatically guaranteed |
|---|---|---|
| Federation | Trusting identities across systems or admin domains | Accurate business permissions inside the application |
| Single sign-on — SSO | Reducing repeated authentication across apps | Local accounts and sessions immediately revoking when locked at IdP |
| OAuth 2.0 | Granting resource access via delegation model | Defining a complete user login protocol |
| OpenID Connect — OIDC | Identity layer over OAuth 2.0 for user authentication | Replacing application permission decisions across all objects |
| SAML 2.0 | Exchanging assertions per profiles, including federated login | Every SAML config sharing identical security properties |
| Provisioning / deprovisioning | Creating, updating, disabling accounts and related links | Issued sessions or tokens automatically losing validity |

OIDC defines an identity layer and authentication claims on top of OAuth 2.0. Do not treat arbitrary OAuth access tokens as login evidence. See [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html).

SCIM is a protocol for cross-system identity management; it supplements account lifecycle governance rather than replacing login protocols. See [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644.html).

Systems with federation and SSO still need separate specifications for account creation, memberships, permissions, sessions, revocation, and auditing.

## 4. Establishing the trust contract before allowing logins

A federation connection must be governed as a versioned security configuration.

### 4.1. Decisions that must be explicitly recorded

| Decision group | Content to specify |
|---|---|
| Trusted party | Exact issuer or entity ID; which tenants may use it |
| Protocol | OIDC or SAML; supported profiles, flows, and bindings |
| Destinations | Exact registered redirect URIs or assertion consumer services |
| Keys and algorithms | Trusted key sources; permitted algorithms; key rotation workflow |
| Subject | Which external identifier links to internal accounts |
| Attributes | Mandatory claims, authoritative sources, normalization rules |
| Assurance | Required authentication level, auth freshness, step-up rules |
| Lifecycle | Creating, disabling, restoring, and deleting links |
| Incidents | Behavior when IdP fails, metadata goes stale, or keys leak |
| Evidence | Logs, admin change actors, test results |

A syntactically valid issuer does not mean the issuer is approved by the application. Adding a new IdP must pass an authorized configuration workflow rather than dynamically accepting issuers appearing inside tokens.

Metadata and discovery aid configuration automation without creating trust authority. Pre-define approved issuers, how metadata is fetched, consistency checks, and network access restrictions.

### 4.2. Multi-tenant model

Suppose an application serves two customers:

- Tenant A trusts IdP A.
- Tenant B trusts IdP B.

A valid token from IdP A must not grant access to tenant B merely because a user alters a tenant ID in a URL, cookie, or request body.

If one issuer serves multiple organizations, checking issuer alone may fail to distinguish organizations. Contracts must define authoritative organization attributes and bind them to internal tenants. Never assume email domains prove membership.

Sample requirement:

> Federation connections may be used only for tenants linked in server-side configuration. Systems must deny login or access when an identity lacks valid membership in the target tenant, even if signatures and evidence lifetimes are valid.

## 5. Identity mapping and account linking

### 5.1. Do not use email as the sole identity key

Emails can change, be recycled, have aliases, or come from an IdP trusted only for a different scope. Auto-merging accounts by email can lead to account takeover.

For typical OIDC designs, use the issuer and subject pair to identify external identities:

```text
external identity = (issuer, subject)
external identity + verified connection configuration
    -> internal principal
internal principal + internal membership
    -> tenant scope and permissions
```

Multi-tenant apps may add connection IDs or org scopes per their chosen model. That does not replace checking issuer, subject, and membership.

For SAML, contracts must pick appropriate subject identifiers with scope and stability rules. Never assume every NameID is persistent; transient identifiers cannot maintain long-term account bindings without extra mechanisms.

Illustrative mapping configuration:

```yaml
connectionId: federation-tenant-a
tenantId: tenant-a
protocol: OIDC
issuer: https://identity.example/tenant-a
clientId: project-portal
identityMapping:
  subjectClaim: sub
  allowAutomaticEmailLinking: false
provisioning:
  mode: INVITATION_REQUIRED
roleMapping:
  defaultRole: NONE
```

This is a conceptual config, not a specific library's schema.

### 5.2. Account linking requires proving control

If a user wants to connect a federated identity to an existing account, the app needs a separate flow: authenticate the current account with appropriate freshness, authenticate the identity to link, and check membership policies.

Never merely ask the user to type the email of the account to connect. Likewise, forbid tenant A admins from linking their identity to a privileged principal in tenant B.

Switching IdPs, changing issuers, or changing subject mappings constitutes identity migration. It requires reconciliation plans, duplicate handling, and recovery; never silently alter mapping keys on a live system.

### 5.3. Account provisioning at first login

Just-in-time provisioning can create accounts at first login. Creation conditions must be explicit: permitted connection, confirmed membership, valid invitation, or authoritative attribute source.

"Successful authentication" must not mean "create an account with broad default permissions." For sensitive resources, a valid design creates the account in a zero-permission state until internal provisioning completes.

## 6. Protocol evidence verification requirements

### 6.1. Choosing a verifiable profile

Saying "tokens must be valid" is too vague. Define the profile, token or assertion types, mandatory checks, and failure outcomes.

For a hypothetical web app, one may select:

> The application uses OIDC Authorization Code Flow with PKCE S256, exact registered HTTPS redirect URIs, single-use login transactions, and signed ID tokens under approved algorithms.

This is the example's design choice. Redirect protections and PKCE should align with [RFC 9700 — OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700.html).

### 6.2. The example's OIDC profile

Before creating a session, the app must complete verification using a suitable protocol library, including:

1. Correlate response to the initiated login transaction and expected IdP.
2. Validate correlation values per design, such as browser-bound single-use `state`.
3. Exchange the code at the configured token endpoint using the transaction's matching `code_verifier`.
4. Verify ID token signature with the trusted issuer's key and an allowlisted algorithm.
5. Verify issuer matches configuration exactly; audience contains the right client ID; handle multi-audience and authorized party rules per profile.
6. Verify expiration and mandatory time conditions; accept clock skew only within published bounds.
7. Because this example always sends `nonce`, verify the ID token's `nonce` matches the transaction, then consume the transaction to prevent reuse.
8. Verify required assurance attributes for intended actions.
9. Map subject, account status, and tenant before creating a session.

Exact ID token rules appear in [OIDC Core, ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation). Never replace validation libraries with bare JWT decoding or ad-hoc claim comparisons.

ID tokens serve RPs authenticating users. APIs require access evidence designed for APIs; never accept ID tokens in place of access tokens simply because both use JWT format. Validation rule sets must distinguish tokens meant for different purposes. See [RFC 8725, section 3.12](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.12).

Some access tokens are not JWTs. Verification must follow the contract between issuer and resource service, not string appearance.

### 6.3. SAML profiles must be equally explicit

If selecting SAML Web Browser SSO, specifications must state bindings, initiation flows, and signing or encryption requirements per chosen profile.

For the example's SP-initiated flow:

- Verify issuer and key source from configured trust relationships.
- Verify signatures per profile; ensure content used to create sessions is the exact verified content.
- Verify audience, recipient, and destination per applicable rules.
- Match `InResponseTo` against a still-valid request.
- Verify time conditions, subject confirmation, and mandatory conditions.
- Block assertion replay per policy and validity windows.
- Map accounts only after completing all checks.

Exact rules depend on profile and binding; cross-check [OASIS SAML 2.0 Profiles, Web Browser SSO](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

IdP-initiated flows may lack a corresponding SP request. If supported, specify a profile and fitting anti-replay, wrong-destination, and session-confusion defenses; never arbitrarily drop SP-initiated checks just to "make login work."

For XML, use securely configured SAML libraries and parsers; never extract an `Assertion` element manually and use its contents while ignoring its relationship to signed sections.

## 7. IdP attributes and authorization decisions

A valid signature proves origin and integrity under a trust relationship; it does not prove every claim has authority to dictate internal policies.

| Received attribute | Controlled usage |
|---|---|
| Stable subject | External identity mapping |
| Email and display name | Profile or contact per policy; never auto-merge accounts |
| Organization / tenant claim | Check against authoritative source contract |
| Group or role | Map via allowlists, restricted to tenant scope |
| Authentication context | Evaluate authentication level per concrete agreement |
| Authentication timestamp | Evaluate freshness when actions require step-up |

For example, `role=admin` from a customer's IdP must not turn a user into a SaaS platform administrator. If supported, it maps only to a specific internal role of that tenant within configuration limits.

Matching group names across two IdPs also confer no shared meaning. Mappings must bind to connection and source, not merely group name strings.

Missing mandatory claims, wrong claim types, or unsupported values must yield deterministic outcomes. Never treat missing groups as holding all groups; never silently retain old permissions forever when policy requires refreshing.

### Assurance levels and step-up

Saying "logged in via SSO lets them do anything" ignores action risk levels.

Sample requirement:

> Before modifying production federation configuration, systems must require an authentication level meeting the IdP-agreed assurance profile with an authentication timestamp no older than 5 minutes, or execute an approved step-up workflow.

Do not merely search for any string "mfa" inside a token. Define claims, accepted values, IdP-committed semantics, and behavior when the IdP cannot comply. Authentication method names alone do not fully represent authentication quality or freshness.

## 8. Session governance, revocation, and deprovisioning

### 8.1. Separating independent states

Following a federated login, systems may simultaneously hold:

- Login session at the IdP.
- Pending login transaction at the RP.
- Application local session.
- Access tokens and refresh tokens if issued by the flow.
- Internal account status and memberships.

Locking an account at the IdP blocks new logins yet does not automatically wipe all sessions or invalidate all issued tokens. Specify propagation mechanisms and maximum times until access truly terminates.

### 8.2. Measurable revocation requirements

An admin portal example:

> After receiving and authenticating an identity-disable event from an authoritative source, the application must mark the account unpermitted to access and invalidate associated sessions within 60 seconds. APIs must stop accepting revoked permissions within at most 2 minutes per designed mechanisms.

These are two markers after event receipt, not an end-to-end commitment from when the user was locked at the IdP. If the end-to-end target is 5 minutes, allocate budgets across source detection, event transport, processing, caches, and token acceptance.

An unexpired JWT can still pass offline signature checks. To achieve revocation faster than token lifetimes, add mechanisms such as status lookups, revocable sessions, or deny lists by design. Never merely lower TTLs in documents without verifying every access path.

### 8.3. Logout is not a single concept

Specs must separate application logout, IdP session termination, logout propagation, and credential revocation. Browser logout does not by default guarantee access tokens lost validity across all APIs.

If supporting logout notifications or security events, verify message origin, target subject, timestamp, and anti-replay. Update only the exact session or identity, never mistakenly disabling an entire tenant.

## 9. Keys, metadata, and incident operations

### 9.1. Key sources must stay within trust relationships

Never let a token specify an arbitrary URL and fetch keys from it to verify that very token. Trusting a key must stem from approved configuration or metadata.

An unknown `kid` is only a key lookup hint, not proof the new key is trusted. Bound refresh frequency, timeouts, response sizes, and network destinations to prevent abuse. Risks around key-pointing headers and claim handling are detailed in [RFC 8725, section 3.10](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.10).

### 9.2. Scheduled key rotation vs. key compromise

For scheduled rotation, a defined overlap window may be needed so still-valid evidence continues verifying. For compromised keys, continuing to accept the old key on a routine schedule can extend spoofing windows.

Requirements should clarify:

- Who may update keys and metadata.
- How changes are verified as belonging to the right issuer.
- Cache staleness limits.
- Behavior upon encountering unknown keys.
- How to emergency-disable a key or connection.
- How sessions and grants created from suspect evidence are handled.

Disconnecting an IdP blocks only new evidence if the app keeps old sessions. Incident playbooks must cover already-issued state too.

### 9.3. IdP unavailability

An operational policy may choose:

> Do not create new sessions if mandatory verification cannot complete. Valid local sessions continue only within defined bounds depending on risk level and account status checkability.

This is a designed decision, not implicit behavior. Still-trusted key caches help verify some evidence without calling the IdP directly, though they do not supply the latest revocation statuses.

Emergency access accounts, if any, need usage conditions, expirations, monitoring, and post-event audits. Never automatically fall back everyone to weaker local login when SSO fails.

## 10. Threats and corresponding requirements

| Threat | Design flaw | Required requirement |
|---|---|---|
| Issuer spoofing | Trusting token-declared issuer without bounds | Use approved connections only and verify exact match |
| Wrong-recipient token use | Checking signature only | Validate audience and recipient profile |
| Token substitution | Accepting any signed JWT | Distinguish purposes and validation rule sets |
| Replay | Re-accepting old responses to create sessions | Single-use transaction correlation and protocol anti-replay |
| IdP mix-up in multi-connection systems | Callback unbound to expected IdP | Protect transactions against mix-up |
| Email-collision takeover | Auto-merging accounts from other sources | Linking requires proof of control |
| Cross-tenant breach | Membership taken directly from user params | Bind connection, identity, and tenant server-side |
| Claim-based privilege escalation | External roles treated as platform-wide privileges | Bounded mapping and internal permission checks |
| Attacker-chosen key fetching | Trusting key URLs inside unverified messages | Trusted key sources and network restrictions |
| Lingering privileges post-departure | Blocking only new logins | Deprovisioning, session invalidation, and API revocation bounds |
| Federation config abuse | Users self-edit issuers or role mappings | Admin privileges, approvals, and change audits |

This feeds specifications; it does not claim implementing one row eliminates all risk from that attack class.

## 11. Sample acceptance-ready requirements set

### FED-01 — Restricting trusted connections

> The application must authenticate only via federation connections approved and enabled for the target tenant. Any change to issuers, endpoints, trusted keys, or privileged mappings must be authorized, versioned, and carry governance evidence.

### FED-02 — Verification before session creation

> Before creating a session, the application must complete the chosen profile's verification suite, covering issuer, policy-compliant signature, audience, validity window, and transaction bindings. Any mandatory check failure must block session creation.

### FED-03 — Separating identity from permissions

> Federated authentication outcomes grant no internal privileges automatically. All access must rely on mapped principals, account states, tenant memberships, and corresponding permission policies.

### FED-04 — Controlled account linking

> Systems must not auto-link accounts solely on email. Linking workflows must verify control of involved identities per policy and block unauthorized cross-tenant linking.

### FED-05 — Time-budgeted revocation

> Systems must publish access-termination time bounds per session and credential type, measured from a clearly defined event marker. Tests must cover credentials issued before the identity was disabled.

### FED-06 — Evidence and data protection

> Federation decisions must record outcome code, connection, tenant, internal principal when resolved, policy version, and correlation ID. Never log full tokens, assertions, authorization codes, refresh tokens, or client secrets.

Sensitive fields must be minimized. Internal or appropriately protected identifiers serve audits; debugging must never turn log stores into credential dumps.

## 12. Testing critical boundaries

| Scenario | Expected outcome |
|---|---|
| Valid evidence from unregistered issuer | Reject |
| Valid issuer and signature yet audience is another app | Reject |
| Subject or group altered post-signing | Verification fails |
| Using ID token at access-token-only endpoint | Reject per profile |
| State or nonce mismatching example transaction | No session created |
| Replaying callback after transaction consumed | No additional session created for that transaction |
| Using another request's SAML response in SP-initiated | Reject |
| Two IdPs return same email yet different identities | Do not auto-merge accounts |
| Identity in tenant A accesses tenant B | Reject lacking valid membership |
| External role claim requesting platform-wide privileges | Do not auto-grant privileges |
| Scheduled key rotation with active caches | Logins work cleanly under rotation policy |
| Token declaring unapproved key URL | Do not fetch or trust arbitrary keys |
| IdP timeout when mandatory verification required | Do not bypass check to create session |
| Disable identity after sessions and access tokens exist | Access terminates within each committed time budget |
| Connection suspended due to incident | New evidence rejected; old sessions handled per plan |
| Inspecting logs of success and failure flows | Decision evidence present, zero credentials leaked |

To measure revocation, test down to real resource APIs, not just account status in admin screens. To measure tenant isolation, test target tenant data, not merely the displayed tenant name post-login.

These test cases are criteria for implementation and acceptance; writing requirements does not prove any system meets them yet.

## 13. Completing the federation specification

A complete specification answers three layers of questions.

**Trust layer:** who issues evidence, for what purpose the application trusts them, and how keys and metadata are governed?

**Decision layer:** which evidence is accepted, how it is verified, how identities map, and how permissions stay bounded per tenant?

**Lifecycle layer:** how accounts and permissions change, how long sessions live, how quickly revocation occurs, and how incidents and migrations are handled?

Identity federation centralizes authentication and reduces managing many credentials, while shifting part of the security dependency to the identity provider. Security requirements must make that dependency explicit and keep resource authorization in the right authoritative place.
