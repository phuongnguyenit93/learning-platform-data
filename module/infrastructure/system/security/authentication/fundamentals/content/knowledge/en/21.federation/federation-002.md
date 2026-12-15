# Identity provider

> **Chapter:** Federation  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** The role of the Identity Provider in federated authentication and SSO, establishing trust with relying applications, issuing assertions/tokens, identity mapping, lifecycle management, and handling centralization risks.

## 1. What is an Identity Provider?

An **Identity Provider (IdP)** is an authoritative system that authenticates a principal and provides proof of identity or authentication results to another application/service. Instead of every application managing its own passwords and MFA, an organization can use one IdP to authenticate users and share that result with trusted applications.

For example, an employee signs in to the HR portal with a corporate account. The HR portal redirects the user to the organization's IdP. The IdP verifies a password or passkey, enforces MFA, and issues an authentication result according to an agreed protocol. The HR portal validates that result and creates its own application session.

An IdP typically manages some or all of the following:

- User accounts and identifiers.
- Credentials such as passwords, passkeys, security keys, certificates, or MFA methods.
- Authentication policies, risk-based authentication, and step-up.
- Login sessions at the IdP.
- Issuance of assertions or tokens to relying applications.
- Signing keys, metadata, and trust information for federated parties.

The IdP **does not automatically decide every permission inside an application**. The application receiving the authentication result still needs to map the identity, enforce authorization, and check permissions on specific resources.

### Learning outcomes

After this lesson, learners will be able to:

- Distinguish between an IdP, relying party (RP), service provider (SP), authorization server, and resource server.
- Explain federation and Single Sign-On (SSO).
- Describe how an IdP and an application establish trust and exchange assertions/tokens via SAML or OpenID Connect.
- Validate issuer, subject, audience, signature, nonce, state, and expiration per protocol.
- Design identity mapping, provisioning, offboarding, and account linking.
- Recognize risks when an IdP or federation flow is compromised.

## 2. IdP, RP, and participating parties

In a federated system, each party has a distinct role:

| Component | Role | Example |
|---|---|---|
| **User / Subject** | Principal seeking access to a service | Employee Lan |
| **Identity Provider (IdP)** | Authenticates the principal and issues identity information | Enterprise IdP |
| **Relying Party (RP)** | Application relying on authentication results from the IdP | HR portal |
| **Service Provider (SP)** | Term commonly used in SAML for a service receiving assertions | SaaS application |
| **Authorization Server** | Issues tokens under OAuth 2.0 | OAuth/OIDC server |
| **Resource Server** | API protecting data/functionality using access tokens | Reporting API |
| **Browser / client** | Coordinates redirects and message exchanges | User's browser |

In OpenID Connect, the application is typically called a **Relying Party (RP)** and the system providing authentication is an **OpenID Provider (OP)**, usually fulfilling the IdP role. In SAML, the service receiving the assertion is typically called a **Service Provider (SP)**.

Terminology depends on the protocol; do not assume every IdP is a single monolithic product or that every RP has the same architecture.

### The IdP and the application do not share the same responsibilities

The IdP can confirm that a user has signed in and provide a subject, authentication method, or certain attributes. The application must still answer:

- Which local account does this subject map to?
- Is the local account still active?
- Which tenant, group, or organization does the user belong to?
- Do they have permission to perform a specific action?
- Are attributes from the IdP allowed to be used for that decision?

If the IdP sends the claim **department=Finance**, the application should not blindly grant access to all financial data. The source, trustworthiness, freshness, and the application's authorization policy must be verified.

## 3. Federation and Single Sign-On

**Identity federation** is a model in which one party accepts identity information or authentication results issued by another party under a defined trust agreement and protocol.

**Single Sign-On (SSO)** allows users to authenticate once at the IdP and access multiple applications without re-entering credentials at each application, provided the IdP session remains valid and policy permits.

~~~mermaid
flowchart LR
    U["User"] --> B["Browser"]
    B --> A["Identity Provider"]
    A -->|"Authenticate + MFA"| A
    A -->|"Assertion / ID token"| B
    B --> R1["App A / RP"]
    B --> R2["App B / RP"]
    B --> R3["App C / RP"]
    R1 --> D1["App A session"]
    R2 --> D2["App B session"]
    R3 --> D3["App C session"]
~~~

In SSO, the IdP may maintain its own login session. Each RP may still create its own separate session. Therefore:

- Signing out of one application does not necessarily sign out of the IdP.
- Signing out of the IdP does not automatically clear every session across RPs without a coordination mechanism.
- A valid IdP session does not mean every application must grant access; an RP may require step-up or deny access per policy.
- When an account is disabled at the IdP, RPs need a mechanism to update status and revoke sessions/tokens within an acceptable latency.

### SSO is not password sharing

Applications do not need to receive the IdP password. The user is redirected to the IdP or uses a protocol-defined authentication flow; the RP receives a verifiable assertion/token. If an application asks users to enter their corporate password into a custom form to "connect SSO," that is a dangerous design smell and creates phishing opportunities.

## 4. Establishing trust between IdP and RP

Federation is only secure when parties know clearly **who is issuing**, **who is allowed to receive**, and **what proof is accepted**.

Setup typically involves:

1. **Identifying the parties:** determine the IdP's entity ID/issuer and the RP's identifier/client ID.
2. **Exchanging metadata/configuration:** endpoints, redirect URIs, certificates or JWKS, supported algorithms, and protocols.
3. **Establishing trust keys:** the RP knows the public keys/certificates used to verify assertions/tokens; the IdP knows the RP's valid clients and endpoints.
4. **Configuring constraints:** audience, recipient, destination, redirect URI, response mode, and scopes.
5. **Testing:** verify exact issuer, signature, expiration, nonce/state, and error paths.
6. **Operations:** key rotation, metadata updates, change monitoring, and revoking integrations.

### Trust metadata is not an arbitrary URL

Metadata may be exchanged manually or fetched from a configured endpoint. Do not allow requests to freely choose an issuer or metadata URL and have the server fetch keys from an untrusted source. That can open up SSRF, key substitution, or acceptance of a rogue IdP.

With OIDC, an issuer typically has a discovery document and a JWKS URI. The RP must start from a registered/configured issuer, verify the issuer in discovery, and fetch keys from the JWKS endpoint belonging to that source. The **kid** field in a JWT is merely a hint for selecting a key from the trusted JWKS set; it must never be used to construct arbitrary URLs or file paths.

With SAML, metadata usually contains the entity ID, endpoints, and signing/encryption certificate details. The RP must manage metadata as trust configuration with version, source, and approval controls.

## 5. SAML and OpenID Connect

Two common federation protocols are SAML 2.0 and OpenID Connect (OIDC). They have different message models, yet both enable applications to receive authentication results from an IdP.

| Feature | SAML 2.0 | OpenID Connect |
|---|---|---|
| Primary data | XML assertion/response | JSON claims in an ID token (JWT) |
| Common mechanism | Browser SSO via HTTP Redirect/POST binding | OAuth 2.0 authorization flow |
| Issuer identifier | Entity ID | Issuer (iss) |
| Subject identifier | NameID or subject/attribute per profile | `sub` scoped to the issuer |
| Recipient | SP | OIDC client/RP |
| Signature | XML Signature per profile/configuration | JWS or token mechanism specified by the protocol |
| Request/response controls | InResponseTo, Destination, Recipient, Audience, and assertion conditions | state, nonce, redirect URI, issuer, audience, and token validation |
| Common usage | Enterprise and SaaS SSO | Web/mobile apps and modern federated login |

Do not choose a protocol solely based on format readability. Consider partner support, threat model, maintained libraries, and operational requirements.

### SAML Response and Assertion

In SAML, the IdP can send a SAML Response containing one or more Assertions. The RP must verify the signature per profile, issuer, audience, recipient, destination, validity period, and request correlation when SP-initiated.

Key fields to inspect:

- **Issuer:** entity ID of the trusted IdP.
- **Subject / NameID:** principal identifier per agreed rules.
- **Conditions / NotBefore / NotOnOrAfter:** conditions and validity time window of the assertion.
- **AudienceRestriction:** ensures the assertion is intended only for the designated SP.
- **Recipient / Destination:** ensures the response was delivered to a valid endpoint.
- **InResponseTo:** correlates the response with the corresponding AuthnRequest in an SP-initiated flow.
- **AuthnStatement:** information about the authentication event and authentication context.

The RP must use a trustworthy SAML library, validate XML Signatures properly per profile, and protect against XML Signature Wrapping. Do not write your own security XML parser or simply find one validly signed node and trust other nodes in the document.

### OpenID Connect ID token

OIDC builds on OAuth 2.0 and adds an authentication layer. The **ID token** carries claims about the user's authentication result for the client/RP. Important claims may include:

- **iss:** issuer.
- **sub:** stable subject within the issuer scope.
- **aud:** client ID or allowed audiences.
- **exp, iat:** expiration and issuance timestamps.
- **nonce:** binds the ID token to the client's authentication request when used.
- **auth_time:** timestamp of user authentication.
- **acr, amr:** authentication context/level or method, depending on profile and policy.

The RP must verify signature, issuer, audience, timestamps, nonce, and other OIDC rules. **An ID token is not an access token**; APIs/resource servers must not accept an ID token in place of an access token just because both can be JWTs.

## 6. OIDC Authorization Code Flow with PKCE

For modern web/mobile apps, the Authorization Code Flow with PKCE is a common choice. PKCE helps protect the authorization code from interception and use by another client, especially for public applications.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client / RP
    participant B as Browser
    participant OP as OpenID Provider
    participant API as Resource API
    C->>C: Generate state, nonce, code_verifier
    C->>B: Redirect authorization request + code_challenge
    B->>OP: Authorization request
    OP->>U: Sign in / MFA / consent if needed
    U-->>OP: Complete authentication
    OP-->>B: Redirect URI + authorization code + state
    B-->>C: Callback
    C->>C: Check state
    C->>OP: Token request + code_verifier
    OP->>OP: Verify PKCE and code
    OP-->>C: ID token + access token (+ refresh token if issued)
    C->>C: Verify ID token
    C->>API: Request + access token
    API->>API: Verify access token and permissions
    API-->>C: Resource response
~~~

### Key constraints

1. **Redirect URI:** must match the registered URI exactly per provider rules; never use arbitrary wildcards.
2. **state:** binds the callback to the initiated request, helping prevent CSRF and response injection.
3. **nonce:** binds the ID token to a specific login request, preventing replay/substitution in OIDC.
4. **PKCE:** the client generates a random `code_verifier` and sends `code_challenge`; the token endpoint verifies the verifier during code exchange.
5. **Issuer:** the RP accepts only configured issuers.
6. **Audience:** the ID token must be intended for the exact client.
7. **Code:** short-lived, single-use authorization code bound to the exact client/redirect URI.

Do not store `state`, `nonce`, or `code_verifier` where other applications can read them; do not place tokens in callback URLs. Use a maintained OIDC library and adhere to the issuer's configuration.

## 7. Identity mapping: iss + sub

After verifying an assertion/token, the RP must determine the corresponding internal account. This step is **identity mapping**.

In OIDC, the pair **issuer (iss) + subject (sub)** is the appropriate identifier within the issuer's scope. `sub` is usually unique only within the issuer; it should not be assumed to be globally unique.

Example:

| Issuer | Subject | Meaning |
|---|---|---|
| https://id.example.org | user-824 | A subject at the corporate IdP |
| https://login.partner.net | user-824 | A different subject at a partner IdP |

Two identical `sub` values do not mean the same person. The RP must use issuer together with subject as the linking key and store mappings explicitly.

### Why is email not the default linking key?

An email address can:

- Change when a user changes their name or an organization changes domains.
- Be reassigned to a new employee after a former employee leaves.
- Be unverified at an IdP.
- Be shared or represent a group mailbox.
- Have different normalization rules across systems.

If accounts are merged automatically solely because emails match, an attacker can exploit email reassignment or unverified claims to take over an existing account.

### Controlled account linking

When a user wants to link a new IdP to an existing account:

1. Require reauthentication of the local account at an appropriate level.
2. Initiate a federation flow to the new issuer with its own state/nonce.
3. Fully verify the assertion/token from the new IdP.
4. Clearly display the account/provider about to be linked and require intent confirmation.
5. Check that the mapping is not already linked to another account per policy.
6. Store the issuer/subject pair and audit the event.
7. Notify the user via a verified channel.

Do not allow a federation callback to automatically overwrite an existing mapping or transfer account ownership simply because an email claim matches.

## 8. Provisioning and federated account lifecycle

Federated authentication answers "has this person proven their identity to the IdP?". **Provisioning** answers "should the application create/update their account and permissions?".

These two concerns are related but distinct. A SAML assertion or ID token does not automatically mean the application should create all permissions itself. Organizations must define the authoritative data source and lifecycle update mechanism.

### Provisioning models

| Model | How it works | Control points |
|---|---|---|
| **JIT (Just-in-Time)** | Creates a local account on the user's first federated login | Create only when issuer/subject is trusted; minimal default privileges |
| **Pre-provisioning** | Accounts are created beforehand by admins or an HR system | Reconcile identity and status before permitting login |
| **SCIM provisioning** | IdP or source system sends create/update/disable events via SCIM | API authentication, authorization, idempotency, audit, and sync error handling |
| **Batch import/sync** | Periodically syncs account/group lists | Detect stale data, conflicts, and accounts removed from the source |

### Attributes and groups

An RP may receive claims such as name, email, department, group, or role. Only necessary attributes should be used; each claim needs:

- Issuing source and trust level.
- Normalization rules and data type.
- Semantics and scope (organization-wide, tenant, or application).
- Update rules and handling when the claim is missing.
- Which permissions, if any, are derived from that attribute.

Do not automatically turn every IdP group into an admin role. Group memberships may be updated with a delay or contain groups broader than the application's scope.

### Offboarding

When an employee leaves or an account is suspended:

1. HR source/IdP updates the account status.
2. The IdP blocks new authentications per policy.
3. Provisioning events or sync mechanisms notify the RP.
4. The RP disables the local account and revokes sessions and refresh tokens.
5. APIs/resource servers update permissions and cached states.
6. Audit service accounts, API keys, OAuth grants, or resources owned by that person.

SSO does not solve offboarding by itself. If an RP checks assertions only at login and keeps sessions valid for days, the account can continue accessing resources after the IdP has disabled the user.

## 9. MFA and step-up at the IdP

The IdP is typically where authentication policies are centralized. It can decide when passwords, passkeys, MFA, or step-up are needed based on application, user group, device, and risk.

Examples:

- A calendar viewer app might accept an existing IdP session.
- A payroll portal requires phishing-resistant MFA.
- An admin console requires recent reauthentication near the time of action.
- A request from a new device might trigger an additional challenge.

### RPs requesting assurance levels

OIDC can use parameters such as `acr_values`, `max_age`, and the `auth_time` claim to express authentication requirements/contexts per profile. SAML has `AuthnContext` to describe the authentication context. The RP and IdP must agree on concrete meanings; do not rely solely on string names without policy mapping.

The `amr` claim can describe authentication methods used, but the RP must understand how the IdP emits it and whether it is trustworthy in that system. A value of `mfa` does not by itself prove independent factors or phishing resistance.

### Centralized authentication increases impact if the IdP is compromised

The IdP holds authority to issue proof for many applications. If an IdP admin account or signing key is compromised, the impact can spread across multiple RPs. Therefore:

- IdP admin accounts require phishing-resistant methods and separation of duties.
- Changes to policies, issuers, redirect URIs, or certificates/JWKS require approval and auditing.
- Protect break-glass accounts and test emergency procedures.
- Monitor new client creation, unusual consent, MFA factor additions, and metadata changes.
- Maintain a signing key rotation and incident response plan.

## 10. Logout and Single Logout

Logout in federation is complex because there are multiple independent sessions:

- Session at the IdP.
- Sessions at each RP/SP.
- Access/refresh tokens held by clients.
- Sessions at API gateways or resource servers.

**Single Logout (SLO)** is a set of mechanisms for coordinating the termination of related sessions across the IdP and RPs/SPs. SLO is not always fully implemented or immediately synchronous.

### Cases to distinguish

| Action | What usually happens | Limitations |
|---|---|---|
| Logout at RP | RP destroys local session | IdP may remain logged in |
| Logout at IdP | IdP destroys its own session | Other RPs may keep active sessions if they do not receive SLO |
| OIDC RP-Initiated Logout | RP redirects to OP's logout endpoint per config | Must validate `post_logout_redirect_uri` and state |
| SAML Single Logout | Parties send logout messages per profile | Support and reliability depend on implementation |
| Refresh token revocation | Prevents issuing new access tokens with that refresh token | Already-issued self-contained access tokens may remain valid until expiry |

RPs should maintain their own session timeouts, session revocation mechanisms, and account status checks. Never assume that logging out on one screen ends every session in every application.

## 11. Federation risks and misconfigurations

| Risk | How it happens | Controls |
|---|---|---|
| Issuer spoofing | RP accepts tokens from an untrusted IdP | Issuer/entity ID allowlist, verify signature and key source |
| Audience confusion | Assertion/token intended for another application is accepted | Exact audience/recipient verification |
| Redirect URI manipulation | Authorization code is sent to an unauthorized callback | Exact redirect URI matching, state, and PKCE |
| Login CSRF / response injection | Attacker attaches a response to someone else's session | `state`, `nonce`, request correlation, and browser session binding |
| Assertion/token replay | Old response is replayed within its validity window | Short lifetimes, `InResponseTo`/`nonce`/`jti`, replay cache |
| Signature wrapping (SAML) | Parser verifies one node while the app uses another | Standard SAML library, verify exact signed element and profile |
| Broken key rotation | RP uses an old key or accepts a forged key | Metadata/JWKS trust, controlled overlap, audit |
| Email auto-linking | Accounts merged solely on matching email | Use `issuer+subject`, verification, and link confirmation |
| Claim overtrust | Roles/groups from IdP are trusted excessively | Allowlist mapping, server-side authorization |
| IdP compromise | Attacker issues valid assertions/tokens | Protect IdP admins, signing keys, phishing-resistant MFA, incident response |
| Stale RP session | IdP disables user, but RP retains session | SCIM/event sync, session revocation, appropriate timeouts |
| Misconfigured SLO | Logout fails to propagate or callback is unsafe | Test logout, verify requests, and redirect allowlist |

### Token substitution and confused deputy

An RP may receive a token issued for another client or API. If it checks only the signature while ignoring audience, type, or issuer, the RP can become a **confused deputy**: exercising its authority based on proof not intended for it.

Always verify the right token type, right issuer, right audience, right client, and right purpose. An ID token intended for an OIDC client must never be used as an access token for an API.

## 12. Signing key and metadata management

The IdP signs assertions or tokens so the RP can verify the issuing source and integrity. Signing keys are critical assets.

### Key lifecycle

1. Generate keys using algorithms and lengths approved by policy.
2. Protect private signing keys using an HSM/KMS or appropriate secure boundary.
3. Publish public keys/certificates via metadata or JWKS from a trusted source.
4. Track certificate expiration, algorithms, and compatibility.
5. Rotate keys on schedule, allowing a brief overlap window when needed.
6. Remove old keys after RPs have updated and old tokens/assertions have expired per policy.
7. Upon suspected key compromise, switch to emergency procedures, revoke trust, and evaluate issued assertions/tokens.

### JWKS and kid

In OIDC, the RP can retrieve public keys from the JWKS URI published in the trusted issuer's discovery metadata. The JWT header may contain `kid` to select one key from that set.

Never fetch a JWKS from a URL specified by the JWT itself; never let `kid` become a file path or arbitrary query. When a `kid` is not found, the RP may refresh the JWKS from the configured endpoint per policy, but must rate-limit refreshes to prevent abuse.

### SAML certificates

In SAML, metadata can publish certificates used for signature verification. Expiring or changing certificates require a controlled update process. Never automatically accept a new certificate simply because it appears in a response; verify the metadata source and approve trust changes.

## 13. Privacy and attribute minimization

Federation can transmit many user attributes. RPs should request and store only the data required for functionality.

For instance, a calendar app may only need a subject and display name; it does not necessarily need date of birth, personal phone number, sensitive groups, or a full HR profile.

Principles:

- Request minimal scopes/claims.
- Distinguish required attributes from optional ones.
- Avoid putting sensitive personal data inside JWTs if the RP does not need to read it.
- Define retention periods and usage purposes for attributes.
- Do not use email as an immutable internal identifier.
- Handle attribute updates and data deletion when a link ends per policy.

An IdP can know which applications a user accesses and when. Federation logs can therefore also be sensitive; control access, retention, and authorized usage.

## 14. Practical scenario: connecting SaaS with an enterprise IdP

**Context:** A company uses a centralized IdP for employees and wants to connect a project management SaaS service. The SaaS supports SAML SSO and SCIM provisioning. Employees may belong to Engineering, Finance, or Operations groups.

### Initial setup

1. Administrators verify domain and SaaS tenant ownership.
2. Both sides exchange metadata: entity ID, ACS URL, certificate, and required attributes.
3. The IdP issues assertions only for the registered SP.
4. The SP validates signature, issuer, audience, recipient, destination, and expiration.
5. Allowed user groups are defined in the IdP and mapped in the SaaS.
6. SCIM is configured with dedicated credentials, minimal scopes, and auditing.

### Employee sign-in

1. The employee opens the SaaS.
2. The SaaS redirects the browser to the IdP.
3. The IdP authenticates via passkey/MFA per policy.
4. The IdP issues a SAML assertion for the exact SP.
5. The SaaS validates the assertion and maps the subject to a local account.
6. The SaaS checks account status and allowed groups/roles.
7. The SaaS creates its own session.

### Employee offboarding

1. The HR system updates the employee's status.
2. The IdP disables the account and prevents new logins.
3. SCIM sends a deactivate event to the SaaS.
4. The SaaS disables the account and revokes sessions and permissions.
5. The organization audits API tokens, owned projects, webhooks, and resources managed by the employee.

If SCIM fails or is delayed, the SaaS might still keep old sessions alive. Monitor provisioning errors, perform periodic reconciliation, and enforce a maximum time SLA for offboarding to take effect.

### Design lessons

- SAML SSO authenticates users; SCIM manages provisioning. The two protocols solve different problems.
- Group/department claims require controlled mapping, never automatic admin grants.
- SaaS sessions need independent expiry/revocation.
- Changing metadata or certificates is a trust boundary change requiring approval and auditing.

## 15. Testing federation

Test in an authorized environment with test accounts and test IdPs:

| Case | Expected result |
|---|---|
| Token from an issuer not on the allowlist | RP rejects |
| ID token with wrong audience | RP rejects |
| ID token with mismatched nonce | RP rejects |
| Authorization response with wrong state | Client rejects callback |
| Redirect URI does not match registration | Authorization server rejects |
| Authorization code reused | Token endpoint rejects |
| Wrong PKCE verifier | Token endpoint rejects |
| Wrong SAML audience/recipient | SP rejects assertion |
| Expired or replayed SAML assertion | SP rejects |
| XML with experimental signature wrapping structure | Parser/verifier rejects or processes only the signed element |
| Email claim matches, but different issuer/subject | Do not auto-merge accounts |
| SCIM deactivate fails | Alert, reconciliation, and remediation workflow triggered |
| IdP disables user while RP session still exists | RP revokes within defined mechanism/time limit |
| Signing key rotated | RP verifies new key and stops trusting old key on time |
| Logout at IdP | RPs handle SLO/sessions per published policy |

## 16. Identity Provider design checklist

- [ ] Clearly define IdP, RP/SP, authorization server, and resource server.
- [ ] Maintain a list of trusted issuers/entity IDs and clients/SPs.
- [ ] Manage metadata, redirect URIs, ACS URLs, certificates, and JWKS as sensitive configuration.
- [ ] Choose SAML/OIDC based on protocol, libraries, and operational requirements.
- [ ] OIDC verifies `state`, `nonce`, PKCE, issuer, audience, redirect URI, and expiration.
- [ ] SAML verifies signature, issuer, audience, recipient, destination, expiration, and request correlation.
- [ ] ID tokens are not used in place of access tokens.
- [ ] Identity mapping uses `issuer+subject` or a protocol-stable identifier; no auto-linking solely by email.
- [ ] JIT/pre-provisioning/SCIM has clear data sources, permissions, and auditing.
- [ ] Group/role claims are mapped via allowlists and application policy.
- [ ] MFA/step-up provides appropriate assurance; RPs interpret authentication claims accurately.
- [ ] Offboarding workflows and RP session/token revocation are in place.
- [ ] Logout/SLO is tested; do not assume one logout terminates all sessions.
- [ ] Signing keys have protection, rotation, overlap, and incident handling.
- [ ] Minimize attribute collection, protect federation logs, and enforce retention limits.
- [ ] Test issuer/audience/nonce/state mismatches, replay, token substitution, and provisioning delays.

## Takeaways

An Identity Provider authenticates principals and issues proof that other applications can rely upon. Federation establishes trust between the IdP and RP/SP; SSO allows one authentication to serve multiple applications, yet each RP retains its own session, authorization, and lifecycle.

A secure implementation must verify the exact issuer, audience, signature, expiration, and protocol context; map identities using stable identifiers; manage provisioning/offboarding; protect signing keys; and coordinate logout/session revocation. **Trusting an IdP does not mean granting full authority to every claim the IdP sends.**
