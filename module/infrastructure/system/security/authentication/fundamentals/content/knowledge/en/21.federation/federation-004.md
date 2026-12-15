# Trust relationship — Trust relationships in identity federation

## 1. What is a trust relationship?

In **identity federation**, a **trust relationship** is the set of agreements, technical configurations, and operational policies that enable two security domains to exchange, verify, and consume identity information. One side typically authenticates the user and issues an identity assertion message; the other side validates that message and decides whether to admit the user into its application.

For example, an employee of Company A uses their corporate account to log into Vendor B's SaaS application. A's IdP authenticates the employee with a passkey/MFA and issues an assertion or token. B's application (the Relying Party - RP, or Service Provider - SP in SAML) verifies the issuing source, signature, audience, expiration, and agreed conditions. B then maps the identity to an internal account and enforces application authorization.

**A trust relationship is not simply two systems knowing each other's URLs.** Both sides must agree on who the issuer is, who the recipient is, which keys are trusted, which protocols and endpoints are used, what identities/claims mean, what level of authentication is accepted, as well as how to handle key changes, revocation, and incidents.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, trust relationships connect credentials, passwords, MFA, passkeys, certificates, tokens, sessions, account linking, and recovery. They establish the trust boundary between organizations and services; a misconfiguration at this boundary can cause strong authentication at the IdP to be accepted improperly at the RP.

### Learning objectives

After this lesson, learners will be able to:

- Explain the roles of IdP, RP, SP, issuer, subject, and audience.
- Distinguish trust relationships from login, SSO, OAuth authorization, and business authorization.
- Describe how two parties establish trust via metadata, signing keys, endpoints, and policies.
- Validate SAML assertions or OIDC tokens per protocol.
- Design claim mapping and account linking without relying solely on email.
- Manage the trust lifecycle: registration, key changes, endpoint changes, revocation, and offboarding.
- Recognize issuer/audience confusion, replay, mix-up, metadata poisoning, and claim abuse.

## 2. Participating parties and what they trust in each other

A federation relationship typically involves these roles:

| Role | Responsibility | What must be protected |
|---|---|---|
| Identity Provider (IdP) | Authenticates users and issues assertions/tokens | Credentials, MFA, signing keys, IdP sessions, recovery workflows |
| Relying Party (RP) | Application receiving authentication results and using them to sign in users | Issuer allowlist, client registration, redirect URIs, token validation, account mapping |
| Service Provider (SP) | Term commonly used in SAML for the application consuming assertions | Entity ID, ACS endpoint, certificates/keys, audience, and replay protection |
| User / Subject | Authenticated user or represented principal | Account control, devices, and personal information |
| Federation operator / trust framework | Manages shared rules, metadata, or trust anchors across multiple organizations | Membership workflows, issuance, auditing, changes, and incident handling |

In OIDC, the systems are usually referred to as an OpenID Provider (OP) on the issuing side and a Relying Party on the consuming side. In SAML, the common terms are Identity Provider (IdP) and Service Provider (SP).

### Trust is typically directional

The RP trusts a specific IdP to issue assertions for that RP. This does not mean the IdP automatically trusts every RP, or that other applications must trust the same issuer. On the IdP side, clients/SPs must also be registered and controlled: client ID or entity ID, redirect URI/ACS URL, signing/encryption keys when used, allowed flow types, and permitted scopes.

```mermaid
flowchart LR
    U["User"] --> I["Organization A's IdP"]
    I -->|"Assertion / ID token"| R["RP / SaaS App B"]
    R --> M["Map subject and claims"]
    M --> Z["Authorization in App B"]
    I -. "Issues only for registered clients" .-> R
    R -. "Accepts only trusted issuer and keys" .-> I
```

This is a conditional two-way relationship: the RP accepts messages from the configured issuer; the IdP issues only for registered clients. It must not be interpreted as unrestricted blanket trust.

## 3. What does a trust relationship include?

A trust relationship must be defined with both technical details and policies:

| Component | Questions to answer |
|---|---|
| Trust domain | Which organizations, tenants, environments, or namespaces participate? |
| Issuer / entity ID | What exact identifier does the issuer have? |
| RP / client identity | By which client ID or entity ID is the consuming application identified? |
| Protocol | SAML 2.0, OpenID Connect, or another protocol? |
| Endpoints | Which authorization, token, JWKS, metadata, ACS, and logout endpoints are allowed? |
| Signing keys | Which keys verify signatures; from which source are they fetched; how are they rotated and revoked? |
| Encryption keys | Are assertions/tokens encrypted; how are decryption keys managed? |
| Subject identifier | Is the user identified by `iss + sub`, `NameID`, or another identifier? |
| Claims / attributes | Which claims are issued, with what data types and semantics? |
| Authentication policy | What MFA, phishing resistance, freshness, and assurance are required? |
| Authorization mapping | Which claims can influence roles/groups; which permissions does the RP manage itself? |
| Lifecycle | Onboarding, changes, key rotation, revocation, offboarding, and incident response |

Trust should not exist only in technical documentation. Each side needs an owner, test environments, change approvers, and communication procedures when an endpoint or key is compromised.

### A sample trust contract

A trust contract might state:

- The IdP issuer is exactly `https://id.example.org/tenant-a`.
- The RP client ID is `hr-portal-prod`.
- Only the Authorization Code Flow with PKCE is accepted.
- ID tokens must have the exact issuer, an audience containing the client ID, a valid signature using a key published via the trusted JWKS, and a valid expiration.
- The `sub` claim is the stable principal identifier scoped to the issuer; email is used only as a contact attribute.
- If an operation requires phishing-resistant MFA, the RP accepts only authentication results containing `acr`/`amr` according to a mapping agreed upon by the IdP and RP.
- Group claims are mapped only to an allowlisted set of roles; arbitrary user-supplied roles are rejected.
- Both sides maintain notification procedures for key changes, endpoint changes, and trust revocation upon termination of collaboration.

The values above are illustrative examples, not a standard configuration for every organization.

## 4. Establishing trust before permitting logins

### 4.1. Verifying the partner's identity

Before configuring federation, both sides must verify the organization and the authorized individuals requesting integration. Do not treat a URL sent via email or a metadata file of unknown origin as sole proof.

For private federations, contracts, change tickets, domain ownership verification, approval from security/identity owners, and out-of-band verification of signing certificate fingerprints may be required. For public OIDC providers, the RP must explicitly configure the expected issuer and fetch discovery metadata from that exact issuer over HTTPS.

### 4.2. Registering the RP/client at the IdP

The IdP must know which applications are permitted to use its service:

- OIDC: client ID, exact redirect URIs, client type, grant/response types, PKCE, and required options.
- SAML: SP entity ID, Assertion Consumer Service (ACS) URL, bindings, signing/encryption certificates, and `NameID`/attribute requirements.
- Define logout endpoints and how logout events are correlated if supported.
- Grant only necessary scopes/claims and permissions.

Redirect URIs and ACS URLs must be strictly controlled. Broad wildcards or allowing user-chosen URLs can create a path for tokens/assertions to leak to an attacker's domain.

### 4.3. Configuring trust at the RP

The RP must know which issuer/entity IDs are accepted, which keys verify signatures, which endpoints belong to the issuer, and what policies apply. If an RP serves multiple tenants/IdPs, trust configurations must be isolated per tenant; never select an issuer based solely on an unverified request parameter.

### 4.4. Testing before enabling production

Test both success and failure paths:

- Tokens/assertions with valid issuer, signature, audience, and expiration.
- Wrong issuer, wrong audience, invalid signature, or untrusted key.
- Replayed assertions/tokens.
- Wrong redirect/ACS or responses not matching the initial request.
- Users who are locked, offboarded, or have lost permissions at the IdP.
- Missing, mistyped, or out-of-allowlist claims.
- Key rotation, unavailable endpoints, and logout.

Do not go live in production just because one login succeeded. Verify that rejection conditions also work.

## 5. Metadata, signing keys, and trust stores

### 5.1. What is metadata?

Metadata describes the information needed by both sides to configure federation communication. SAML metadata can contain entity IDs, SSO/Logout endpoints, bindings, and signing/encryption certificates. OIDC Discovery metadata describes the issuer, authorization endpoint, token endpoint, JWKS URI, and protocol capabilities of the OpenID Provider.

Metadata helps automate configuration, yet **metadata does not create trust on its own**. The RP must verify that metadata comes from an approved issuer/partner, check the exact issuer, and protect the update process.

### 5.2. OIDC Discovery and JWKS

In OIDC, the RP typically fetches a discovery document from a URL configured based on the issuer. The document publishes endpoints and `jwks_uri`. The JWKS contains public keys that the RP can use to verify token signatures.

Principles:

- Never let a login request freely decide which issuer or discovery URL the RP trusts; this can cause SSRF or issuer injection.
- Verify that the `issuer` field in the metadata matches the configured issuer exactly.
- Fetch JWKS only from the `jwks_uri` belonging to the trusted issuer and over a TLS-verified connection.
- Use `kid` to select the right key from the fetched key set, but never treat `kid` as proof of trust.
- When encountering an unknown `kid`, allow rate-limited JWKS refreshes; never fetch arbitrary URLs from tokens.
- Do not accept all algorithms or key types; enforce a policy allowlist.

OIDC Discovery metadata is usually fetched over HTTPS from the configured issuer; do not assume every discovery document carries an independent metadata signature. Some federation frameworks have dedicated metadata signing or trust chain mechanisms, whose rules must be followed.

### 5.3. SAML metadata and signing certificates

SAML metadata can be distributed via an HTTPS URL, verified file exchange, or a federation metadata aggregator. If metadata is signed, the RP must verify the signature using a pre-established trust anchor. Trust bootstrapping cannot be solved by trusting a key simply because the metadata itself contains that key.

Certificates used to verify assertion signatures typically contain a public key. The private signing key must be kept secret and protected by the IdP; certificates/public keys must be updated through a controlled process.

### 5.4. Key rotation

When an IdP rotates its signing key:

1. Communicate the change schedule and fingerprint/metadata over an agreed channel.
2. Publish the new key before use if the protocol/infrastructure supports an overlap window.
3. The RP updates JWKS or SAML metadata from the trusted source.
4. During the transition window, the RP accepts only the approved old/new key set.
5. After migration finishes, remove the old key on schedule; if the old key is compromised, execute emergency handling and revoke immediately per incident plan.

Do not pin an expiring certificate indefinitely. Likewise, do not automatically trust any new certificate appearing in metadata if the metadata source or change has not been verified.

## 6. Verifying trust in OpenID Connect

OIDC adds an identity authentication layer over OAuth 2.0. In the Authorization Code Flow, the RP sends the user to the OP/IdP, receives an authorization code at the registered redirect URI, and exchanges the code for tokens at the token endpoint.

### 6.1. Values to validate in an ID token

An RP must check at least the conditions suited to OIDC and its deployment profile:

- Valid signature using a key from the trusted issuer; algorithm is in the allowlist.
- `iss` matches the configured issuer exactly.
- `aud` contains the RP's client ID; check `azp` when applicable per OIDC rules.
- `exp` has not expired; check `iat`, `nbf` if present, and clock skew per policy.
- `nonce` matches the value generated by the RP and bound to the authentication request if sent.
- `state` is verified at the callback to prevent CSRF and bind the response to the browser session.
- Authorization code is exchanged for the right client/redirect URI; use PKCE with the matching verifier.
- If fresh authentication or specific assurance is required, verify `auth_time`, `acr`, `amr` per agreed mapping.

Decoded JWT payloads must never be treated as trustworthy data prior to verifying signatures and claims. ID tokens are for the RP client; APIs/resource servers must verify access tokens issued specifically for that API, never accepting ID tokens in place of access tokens.

### 6.2. State, nonce, and PKCE serve distinct roles

| Mechanism | Primary purpose |
|---|---|
| `state` | Binds the callback to the login request and browser session, mitigating CSRF/login CSRF |
| `nonce` | Binds the ID token to the authentication request, mitigating token substitution/replay in OIDC |
| PKCE | Binds the authorization code to the client instance that generated the code verifier, mitigating code interception |
| `iss` and `aud` | Identify who issued the token and who the token is intended for |

No single mechanism fully replaces the others. The client must properly generate, store, and verify random values, bind them to the right browser session, and consume them only once.

### 6.3. Issuer and mix-up

In applications supporting multiple IdPs, an attacker may try to confuse the RP about which issuer returned a response or inject an authorization response from one IdP into a flow initiated for another IdP. The RP must bind the issuer to the transaction, apply issuer identification/response validation per applicable profile, verify `iss` in the ID token, and never pick an issuer solely from an untrusted callback parameter.

```mermaid
sequenceDiagram
    participant U as Browser
    participant R as Relying Party
    participant I as OIDC Provider
    U->>R: Start login
    R->>R: Generate state, nonce, PKCE verifier
    R->>U: Redirect to selected issuer
    U->>I: Authorization request
    I-->>U: Redirect to registered URI + code + state
    U->>R: Callback
    R->>R: Verify state and transaction
    R->>I: Token request + code verifier
    I-->>R: ID token / access token
    R->>R: Verify signature, iss, aud, exp, nonce
    R->>R: Map subject and create local session
```

## 7. Verifying trust in SAML 2.0

In SAML Web Browser SSO, the IdP issues a SAML Response containing an Assertion for the SP. The assertion may carry subject, conditions, authentication statement, and attributes. The SP must verify the signature and all relevant constraints before creating a local session.

Commonly required checks:

- Issuer of the Response/Assertion matches the configured IdP.
- Signature is verified with a trusted signing key from verified metadata.
- Only allowed signature and digest algorithms are accepted.
- `AudienceRestriction` includes the expected SP entity ID.
- `Destination` and `Recipient` match the expected endpoint/ACS per profile.
- `InResponseTo` matches a pending `AuthnRequest` in SP-initiated flows.
- `NotBefore` and `NotOnOrAfter` are valid, with bounded clock skew.
- `SubjectConfirmationData` has matching recipient, validity window, and request correlation.
- Assertion ID/Response ID is stored in a replay cache for its validity window to prevent reuse.
- Reject unsigned or partially signed assertions if policy requires specific assertion/response signing.

### XML Signature Wrapping

XML Signature Wrapping (XSW) is an attack class exploiting how applications parse XML and determine which node was signed. An application might verify a signature on one node while subsequently reading a different Assertion that is unsigned or outside the verified node.

To mitigate risk:

- Use a maintained SAML/XML security library recommended by your framework.
- Verify the signature on the exact Assertion/Response that application logic will consume.
- Do not write custom XML signature validation or arbitrary XPath lookups.
- Protect parsers from XXE and dangerous XML configurations.
- Reject malformed structures, duplicate IDs, or unsupported multiple assertions.
- Enforce audience, recipient, destination, request ID, and replay cache checks.

Never merely check that "a valid signature exists somewhere in the XML" and then trust the entire document.

## 8. Subject identity and claim mapping

After verifying the token/assertion, the RP must map the external subject to an internal account. This is a critical step of the trust relationship: authenticating against the right issuer can still log into the wrong account if mapping is flawed.

### Use stable identifiers

In OIDC, the `iss` + `sub` pair is the principal identifier within the issuer's scope. The same `sub` across two different issuers does not necessarily mean the same person. In SAML, the SP can rely on `NameID` with an agreed format and scope, or a managed persistent identifier.

Do not use email as the sole identifier key because:

- Email can change.
- Email can be reassigned to someone else.
- Two IdPs may issue the same email.
- An email claim may be unverified or carry varying verification assurance.
- Control of an email address does not necessarily mean rightful ownership of an old internal account.

### Claim mapping must use an allowlist

Suppose an IdP issues:

| Claim | Example value | How the RP should use it |
|---|---|---|
| `iss` | `https://id.example.org` | Verify exact trusted issuer |
| `sub` | `00u8x...` | Subject identifier within that issuer |
| `email` | `mai@example.org` | Contact attribute; do not default to account key |
| `email_verified` | `true` | Meaningful only per IdP policy and trust level |
| `groups` | `["hr-readers"]` | Map through an allowlisted group/role list |
| `acr` / `amr` | Value per IdP profile | Use if clear mapping exists for assurance/methods |
| `auth_time` | Timestamp | Verify freshness when required by operations |

The RP should:

- Accept only claims defined in the contract.
- Validate data types, lengths, and value counts.
- Never allow arbitrary claims to overwrite internal roles.
- Scope group-to-role mappings and respect tenant boundaries.
- Never elevate privileges from unsourced or unsigned claims.
- Handle missing claims, renamed claims, or IdP semantic changes cleanly.

### Account linking

If a user already has a local account and wants to link an IdP, the RP must require the user to authenticate both the current account and the IdP account in an explicit linking flow. Never auto-merge solely because both sides return the same email. Record the issuer, subject, timestamp, and acting user, and support unlinking per policy; for sensitive accounts, require step-up.

## 9. Authentication, provisioning, and authorization are three distinct things

Federation helps authenticate users, but does not automatically solve the entire account lifecycle or application permissions.

| Activity | Question | Common mechanisms |
|---|---|---|
| Authentication | Who is the subject and how did they prove identity? | SAML, OIDC, passkey at IdP |
| Provisioning | Which accounts/groups/attributes need to be created, updated, or disabled? | SCIM, HR feed, lifecycle workflows |
| Authorization | What is the subject allowed to do on which resources? | RBAC, ABAC, policy engine, ACL |

### Just-in-time provisioning

An RP can create a local account the first time a user signs in via federation. JIT provisioning must validate issuer/subject, tenant, required attributes, and default privilege policies. Do not grant admin roles simply because a user has an arbitrary group claim.

### SCIM and offboarding

SCIM can synchronize users/groups and lifecycle states between an IdP and an application. SCIM is not a login protocol; a provisioned user does not mean that user just authenticated. Conversely, a successful federated login does not guarantee the local account is still allowed if provisioning has disabled the user.

When an employee leaves or a partner terminates a contract, revoke access at the IdP, sync status to the RP, invalidate sessions/tokens, and handle remaining accounts/claims. Do not rely solely on the user being unable to sign in to the IdP in the future to revoke active local sessions.

## 10. Trust relationships and assurance levels

An RP often relies on an IdP to authenticate users, yet must know how the IdP authenticated them and what assurance level was guaranteed. Claims like `acr`, `amr`, `auth_time` in OIDC or `Authentication Context` in SAML can carry this information depending on profile and implementation.

Items to agree upon:

- Which methods does the IdP consider MFA?
- Is phishing resistance required?
- Is user verification with passkeys required?
- What is the maximum allowed authentication age?
- Are managed devices or certificates required?
- Which claims represent assurance levels and who owns the mapping?

Never infer `acr=high` or `amr=["mfa"]` as equivalent to a specific AAL standard without a mutually confirmed mapping. Claims are trustworthy only after the token/assertion is verified and the issuer is trusted for that purpose.

### Step-up through the IdP

When a user already has a local session but wants to perform a sensitive action, the RP can ask the IdP to perform a fresh authentication or higher assurance level if supported by the protocol and IdP. The RP must verify the new result, timestamp, request correlation, and claims per policy; never simply trust that the user returned from the IdP.

Local authorization is still enforced after step-up. Strong authentication does not by itself grant permission to modify data or access another tenant.

## 11. Attacks against trust relationships

| Attack/flaw | How it happens | Controls |
|---|---|---|
| Issuer confusion | RP accepts a token from a disallowed issuer | Issuer allowlist, exact `iss` match, isolated tenant configs |
| Audience confusion | Token meant for another client/API is accepted | Verify `aud`, `azp`, or `AudienceRestriction` |
| Token/assertion replay | Valid assertion is replayed | Nonce, request correlation, `exp`/conditions, replay cache, one-time codes |
| Login CSRF / account mix-up | Callback is bound to another browser session or transaction | `state`, `nonce`, PKCE, issuer binding, session correlation |
| Redirect URI abuse | Code/token is sent to an attacker-controlled URI | Exact redirect URI, no broad wildcards |
| SAML XML Signature Wrapping | App consumes a different Assertion than the signature-verified node | Standard library, verify exact node, hardened parser |
| Metadata poisoning | Attacker alters issuer endpoints or signing keys in metadata | Trusted metadata source, signature/verified channel, change approval |
| Signing key compromise | Attacker signs forged tokens/assertions | Key protection, rotation, revocation, incident response |
| Account linking by email | Two accounts are merged solely on matching email | Link with proof of control over both accounts and stable subject |
| Claim/role injection | Claim outside allowlist is mapped to high privileges | Schema validation, allowlist mapping, RP-side authorization |
| Confused deputy | RP uses one party's token or privilege for another resource/target | Audience/scope, subject binding, tenant checks, authorization |
| Stale session after offboarding | User is locked at IdP, yet local sessions/tokens still work | SCIM/lifecycle, back-channel revocation, session TTL, and local state |

### Confused deputy in federation

An application might receive a valid token from an IdP yet use it for a different API or tenant without checking audience/scope. The application then becomes a "deputy" misusing its authority. A valid signature alone is insufficient; the token must be issued for the right recipient and used in the right context.

## 12. Logout and revoking trust

Logout in federation has multiple layers:

- Local logout at the RP: destroys the application's session.
- Logout at the IdP: destroys the central login session.
- Federated logout: IdP and RP coordinate session termination notifications via protocol-supported mechanisms.
- Token revocation: revoking refresh tokens/access tokens according to system capabilities.

Never assume logging out in one place immediately cancels all sessions/tokens across every application. Understand OIDC Front-Channel/Back-Channel Logout or SAML Single Logout capabilities, configure session association, and handle unavailable logout endpoints.

### Revoking a trust relationship

When a partner terminates or is compromised:

1. Disable client registration/IdP trust per procedure.
2. Stop accepting the compromised issuer/entity ID or key.
3. Revoke/flag associated compromised tokens, sessions, and account mappings.
4. Revoke internal permissions and credentials granted based on federation.
5. Handle provisioned users/groups and linked local accounts.
6. Retain audit logs, preserve evidence, and notify relevant owners.
7. Re-enable trust only after verifying root cause, new keys, and new endpoints.

If a signing key is leaked, merely clearing the JWKS cache or waiting for tokens to expire may not suffice. Scope all issued tokens/assertions and apply appropriate emergency measures.

## 13. Java example modeling trust policy

The Java snippet below illustrates how an RP checks issuer, audience, and timestamps after an OIDC library has verified the token signature. This is a **policy model**, not a replacement for an OIDC/JWT library:

```java
import java.time.Instant;
import java.util.Set;

record VerifiedIdentityToken(
    String issuer,
    Set<String> audiences,
    String subject,
    Instant expiresAt,
    Instant issuedAt
) {}

record FederationTrust(
    String expectedIssuer,
    String relyingPartyClientId,
    Set<String> allowedSubjects
) {}

final class FederationTrustPolicy {

    boolean accepts(VerifiedIdentityToken token,
                    FederationTrust trust,
                    Instant now) {
        if (token == null || trust == null || now == null
                || trust.expectedIssuer() == null
                || trust.relyingPartyClientId() == null
                || trust.allowedSubjects() == null) return false;
        if (token.issuer() == null
                || !token.issuer().equals(trust.expectedIssuer())) {
            return false;
        }
        if (token.audiences() == null
                || !token.audiences().contains(trust.relyingPartyClientId())) {
            return false;
        }
        if (token.subject() == null || token.subject().isBlank()) {
            return false;
        }
        if (token.expiresAt() == null || !now.isBefore(token.expiresAt())) {
            return false;
        }
        if (token.issuedAt() == null || token.issuedAt().isAfter(now)) {
            return false;
        }
        return trust.allowedSubjects().isEmpty()
                || trust.allowedSubjects().contains(token.subject());
    }
}
```

Limitations of the example:

- `VerifiedIdentityToken` must be constructed from the output of a library that verified the signature, algorithm, `kid`, `iss`, `aud`, `exp`, `nonce`, and mandatory OIDC claims; never instantiate it directly from an unverified payload.
- Check `azp`, `auth_time`, `acr`, `amr`, `nbf`, clock skew, and request correlation when required by profile/policy.
- In OIDC, `sub` can differ across clients when pairwise subjects are used; do not treat a subject allowlist as the sole user mapping mechanism.
- Account status and tenant must be checked at the RP after federation.
- Authorization on resources is performed separately; a valid token does not automatically grant business permissions.

## 14. Trust relationship operational workflow

A lifecycle workflow can consist of:

1. **Request:** organization/application team requests federation, stating purpose, data, user population, and owner.
2. **Verify partner:** verify the organization, domain, authorized personnel, and applicable trust framework.
3. **Design:** choose SAML/OIDC, define issuer/entity ID, client/SP, endpoints, keys, claims, assurance, and logout.
4. **Register:** create client/SP registration at the IdP and trust configuration at the RP; restrict redirect/ACS and scopes.
5. **Validate:** test signature, issuer, audience, state/nonce, replay, claim mapping, account linking, and error handling.
6. **Approve:** security/identity owner approves before production.
7. **Operate:** monitor logins, key usage, metadata changes, claim changes, provisioning, and anomalous errors.
8. **Rotate:** update keys/metadata/endpoints using a process with overlap and verification.
9. **Revoke/offboard:** stop trust, terminate sessions/tokens, revoke permissions, and handle account lifecycle.
10. **Review:** periodically confirm owner, purpose, scopes, claims, and user population remain appropriate.

### Signals to monitor

- Changes to issuer, audience, client ID, or ACS/redirect URI.
- New keys in JWKS or unusual unrecognized `kid` values.
- Spikes in failed logins, assertion replays, or signature failures.
- Sudden changes in group/role claims or values outside the allowlist.
- Offboarded users creating new sessions or tokens still being used.
- Metadata endpoints returning unusual hosts/redirects.
- A subject signing into a tenant outside its mapping.

Logs should contain correlation ID, issuer, client ID, mapped internal subject, validation outcome, and rejection reason at an appropriate level. Never log full tokens, assertions, authorization codes, private keys, or session cookies.

## 15. Real-world scenarios

### Scenario A — Trusting the wrong issuer

An RP supports two IdPs. The callback handler picks the issuer from a browser-supplied query parameter and verifies the token using the corresponding JWKS URL. An attacker alters the query parameter so the RP uses an issuer outside the approved list.

**Lesson:** issuer must be bound to the trust configuration and server-side transaction; never let requests choose the trusted key source dynamically.

### Scenario B — Valid token, wrong audience

An access token issued for `inventory-api` has a valid signature. `payroll-api` checks only signature and expiration and therefore accepts the token.

**Lesson:** APIs must verify their own audience and scopes. A valid signature only proves the token was issued by the issuer, not that the token is meant for the current API.

### Scenario C — Merging accounts by email

An employee already has a local account with their corporate email. An external IdP returns the same email but a different subject. The RP automatically merges the two accounts and grants legacy permissions to the new identity.

**Lesson:** account linking must prove control over both accounts and use a stable subject scoped to the issuer.

### Scenario D — Offboarded IdP with active local sessions

A partner ends collaboration. The RP disables new logins from that IdP but forgets to revoke existing local sessions and issued refresh tokens.

**Lesson:** offboarding trust must cover sessions, tokens, account mappings, provisioning, and previously granted permissions.

## 16. Trust relationship design checklist

- [ ] Each federation relationship has a clear owner and purpose.
- [ ] Verify partners and issuers through a trusted channel before configuring.
- [ ] Register RP/client and IdP/SP accurately; allowlist redirect URIs/ACS.
- [ ] Fetch trust store/JWKS/metadata only from configured, verified sources.
- [ ] Have processes for key rotation, overlap, revocation, and key compromise handling.
- [ ] Verify signature, issuer, audience, expiration, and request correlation.
- [ ] OIDC enforces `state`, `nonce`, PKCE, and flow-specific claim checks.
- [ ] SAML verifies exact-assertion signature, audience, recipient, destination, `InResponseTo`, and replay.
- [ ] Never use ID tokens in place of access tokens for APIs.
- [ ] Subject mapping uses `issuer + subject` or a persistent identifier; no merging solely by email.
- [ ] Claim mapping enforces schemas, allowlists, and tenant/role boundaries.
- [ ] Distinguish authentication, provisioning, and authorization.
- [ ] Assurance claims have a mutually agreed mapping.
- [ ] Logout, token revocation, offboarding, and session cleanup are tested.
- [ ] Auditing, metadata/key/claim monitoring, and incident response are in place.

## 17. Summary

A trust relationship is the foundation enabling organizations and applications to accept authentication results issued by another identity domain. This relationship must clearly define **who issues, who consumes, which keys are trusted, who tokens/assertions are intended for, how subjects map, and which policies apply**.

SAML and OIDC provide protocols for exchanging information, but do not automatically enforce every trust policy. The RP must verify signatures, issuers, audiences, expirations, replay, and claims; then map identities and check authorization separately. Trust relationships must also be managed end-to-end from registration, operations, and key rotation through offboarding. When these boundaries are clearly designed, federation allows sharing identities across systems while keeping trusted sources and access permissions under control.
