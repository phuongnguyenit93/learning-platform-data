# Identity claims

**Identity claims** are structured assertions about a subject made by an issuing authority within a defined context. A claim can describe who the subject is, which tenant they are recognized in, which verified attributes they hold, or which authentication method they underwent. Examples include subject identifier, verified email, display name, tenant identifier, authentication time, and authentication context.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, federation, and account recovery. Identity claims connect these parts: after an issuer authenticates or identifies a subject, it issues claims so that clients or resource servers can interpret that assertion within an agreed trust boundary.

Core point: **a claim is an issuer's assertion, not a self-proving truth and not automatically an access permission**. A digital signature can prove that a token was not altered and was signed by a trusted key; it does not prove that every attribute in the token is always accurate, fresh, or sufficient to grant access to every resource. Applications must verify issuer, subject, audience, lifetime, context, and policy before using claims.

## 1. What is an identity claim?

A claim is a name-value pair or a typed structure attached to a subject within a trust domain. For example, an issuer may assert that a subject has a stable identifier string, a verified email, belongs to an organization, or signed in using a particular method.

Claims commonly appear in:
- OpenID Connect (OIDC) ID Tokens.
- Access tokens issued by an authorization server.
- SAML assertions.
- Internal tokens or assertions between services.
- Directory records synchronized through a provisioning protocol.
- Identity federation messages between organizations.

A claim is meaningful only when the consumer knows who issued it, for whom it was issued, in what context, under what schema, and to what extent the issuer can be trusted.

### 1.1. Examples of common claims

| Claim or attribute | Meaning | Usage notes |
| --- | --- | --- |
| **iss** | Issuer that issued the token/assertion. | Must match the trusted configured issuer exactly. |
| **sub** | Subject identifier within the issuer's scope. | Typically the primary identifier to link the subject within that issuer; not assumed globally unique. |
| **aud** | Audience permitted to receive the token. | Consumer must verify that it is in the allowed audience. |
| **exp** | Time when the token expires. | Do not accept tokens after expiry, except for small policy-defined clock tolerance. |
| **iat** | Time when the token was issued. | Useful to assess token age and detect anomalous timestamps. |
| **nbf** | Time before which the token is not valid. | Tokens before this time must not be accepted. |
| **jti** | Token identifier. | Can support auditing or replay detection if the system maintains corresponding state. |
| **email** | Email address supplied by the issuer. | Email can change or be reassigned; should not default as an identity key. |
| **email_verified** | Issuer asserts the email was verified per its policy. | Consumer needs to understand the issuer's semantics and level of trust. |
| **name** | Display name of the subject. | Descriptive attribute, not a stable identifier. |
| **preferred_username** | Preferred login or username. | Can change, collide, or be unique only within one domain. |
| **auth_time** | Time when the user was authenticated. | Used when policy requires authentication freshness. |
| **acr** | Authentication Context Class Reference. | Interpretable only per agreed profile and mapping with the issuer. |
| **amr** | Authentication Methods References. | Describes methods per issuer vocabulary; do not infer assurance without a mapping. |
| **groups / roles** | Groups or roles provided by the issuer. | Usually extension claims; check scope, tenant, source, and freshness. |

Not every token contains every claim. Some claims are standard within a profile; others are custom or vendor-specific. Consumers must determine schema and semantics by contract, rather than guessing from field names.

### 1.2. Claim, attribute, credential, and permission

Related concepts that are not synonymous:

| Concept | Role | Example |
| --- | --- | --- |
| **Identity attribute** | Data describing a subject in a source system. | Start date in an HR directory. |
| **Identity claim** | Assertion about a subject issued by an issuer for a consumer/context. | Issuer asserts subject belongs to tenant A. |
| **Credential/authenticator** | Evidence used to authenticate proof of control. | Passkey, password, client certificate. |
| **Authentication result** | Outcome of an authentication event. | Successful sign-in via WebAuthn with user verification. |
| **Authorization permission** | Right to perform an action on a resource per policy. | Permitted to read one's own record. |
| **Session** | Access state created after authentication. | Browser session with an opaque cookie. |

A directory may store a job title attribute; an issuer may issue a claim about that title; an application may map the claim into policy. However, someone holding the title "Manager" does not automatically prove they are authorized to approve every request.

## 2. Issuer, subject, and audience form the claim context

The three most important elements for interpreting an assertion are who issued it, who it is about, and who it is intended for.

### 2.1. Issuer

The issuer is the system that produces the token or assertion. In OIDC, the issuer is usually an Identity Provider or OpenID Provider. In SAML, assertions are issued by an Identity Provider. In service-to-service communication, the issuer can be an authorization server or workload identity provider.

Consumers must have explicit trust configuration:
- Exact issuer identifier.
- How to obtain trusted signing keys or certificates.
- Allowed signature algorithms.
- Expected audience and token type.
- Claim schema, mapping, and policy.
- Key rotation procedures and issuer compromise handling.

Do not select an issuer based on an arbitrary URL supplied by a browser, callback, or unverified token. If an application supports multiple issuers, it must determine the expected issuer for each tenant or transaction before accepting a response.

### 2.2. Subject

The subject is the entity the claim speaks about. In OIDC, the **sub** claim is the subject identifier scoped to the issuer. An issuer and subject pair is commonly used to identify an external identity:

    external_identity_key = (issuer, subject)

Do not use subject alone if the system has multiple issuers. Two different issuers can issue the exact same sub value for two different people.

A subject is also not necessarily a human. It can represent a workload, service principal, device, or another entity depending on the profile. Consumers must know what type of principal they are handling before applying policy.

### 2.3. Audience

Audience identifies the consumer permitted to receive or use the token. An ID Token issued for an OIDC client is not an access token to send to an API. An access token intended for API A should not be accepted by API B simply because the signature is valid.

For example:
- ID Token has the client application as its audience.
- Access token has the resource server/API as its audience.
- Internal token has a specific service as its audience.

Audience validation prevents a token issued for one context from being used in another. Do not accept a token merely because the issuer is trusted and the signature is valid.

### 2.4. Issuer-subject is not an internal account

Applications typically map an external identity to an internal account via a linking table. That table must hold the issuer, subject, internal account ID, tenant, link status, verification timestamp, and approval source.

Email or username can be used to suggest candidate accounts in a controlled workflow, but accounts should not be automatically linked merely because email strings match. Account linking must prove control over the target account and trust in the issuer.

## 3. Claims in OpenID Connect

OIDC builds on OAuth 2.0 and provides an identity layer for clients. The ID Token is a JWT containing claims about the authentication event and the subject. The UserInfo Endpoint can supply additional claims based on the access token and granted permissions.

### 3.1. ID Token and Access Token serve different purposes

| Token | Primary consumer | Purpose |
| --- | --- | --- |
| **ID Token** | OIDC client/Relying Party. | Conveys assertions about authentication and subject to the client. |
| **Access Token** | Resource server/API. | Grants access to resources per scope/audience/policy. |
| **Refresh Token** | OAuth client with the authorization server. | Requests new access tokens per grant and policy. |

Do not send an ID Token to an API in place of an access token. Do not use an Access Token as UI login proof if the token/profile is not designed for that purpose. A validly signed JWT can still have the wrong type or wrong audience.

### 3.2. Standard claims and custom claims

OIDC defines standard claims such as name, given_name, family_name, preferred_username, email, email_verified, picture, locale, and several others. Issuance depends on scopes, consent, claim requests, and OP policy.

Custom claims may contain tenant, employee number, groups, or entitlements. Requirements:
- Clear namespace to avoid colliding with standard claim names.
- Documented data types and semantics.
- Size and count limits.
- Issuance rules per client, tenant, and scope.
- Versioning process when modifying schemas.
- Do not place sensitive data into tokens if consumers do not need it.

### 3.3. Email and username claims

Email and preferred username are useful for display or contact, but are generally not durable identifiers. Emails can change, domains can change, and mailboxes can be reassigned to another employee. The email_verified claim only says the issuer verified the email per its own process at the relevant time; consumers must understand the assurance level and timing of that process.

If email is used to look up an account, use a secure linking flow:
1. Verify the token and issuer.
2. Identify the external subject via issuer-subject.
3. Require the user to prove control over the existing internal account.
4. Check tenant and policy.
5. Create the link with auditing and notification.
6. Handle conflicts if the email is already bound to another account.

### 3.4. Authentication context claims

Claims like auth_time, acr, and amr help the client evaluate the authentication event. They do not replace ID Token verification and do not by themselves describe the full threat model.

- **auth_time** states the authentication timestamp according to the issuer.
- **acr** describes the class/context per profile.
- **amr** lists authentication methods per the issuer's vocabulary.

Clients need explicit mappings. Do not assume all OPs use the same acr values or amr names; do not rank a string by words like "high", "strong", or "mfa" without an explicit agreement.

## 4. Claims in JWTs and digital signatures

JWT is a format for representing claims. A JWT can be signed (JWS), encrypted (JWE), or both signed and encrypted. In typical authentication flows, consumers receive a JWS and verify the signature before trusting the payload.

### 4.1. What does a signature protect?

A digital signature can prove:
- The payload has not been altered since it was signed.
- The token was signed with the private key corresponding to a public key trusted by the consumer.
- The token can be verified using the configured algorithm and key.

A signature does not prove:
- The issuer entered accurate data.
- The email still belongs to the current subject.
- The role was not revoked after token issuance.
- The token was sent to the right API if the consumer does not check audience.
- The token has not been replayed.
- The subject was not linked erroneously to an internal account.

Trust begins with the consumer trusting the right issuer and key. If JWKS configuration or a trust anchor is compromised, a valid signature can authenticate a malicious assertion.

### 4.2. Basic JWT checks

Before using claims, the consumer must:
1. Select the issuer from trusted configuration.
2. Fetch keys from the verified issuer's JWKS/metadata.
3. Accept only signature algorithms permitted by policy.
4. Verify the signature with the right key; treat kid as a key identifier, not a URL or command.
5. Match the issuer exactly.
6. Check audience and authorized party when required by profile.
7. Check exp, nbf, iat, and clock tolerance.
8. Verify token type and intended usage.
9. For ID Tokens, verify nonce when required by flow and bind to the authentication transaction.
10. Check required claims, schema, tenant, and policy before use.

Do not automatically fetch keys from a URL supplied in the token header. Do not allow the client to choose an arbitrary algorithm or issuer. Do not treat decoding the payload as verifying the signature.

### 4.3. Key rotation and caching

Issuers can rotate signing keys and publish multiple keys in JWKS. Consumers must:
- Cache JWKS for an appropriate duration.
- Refresh on encountering an unknown kid in a bounded, rate-limited way.
- Do not perform unbounded fetches on every failed token.
- Allow old/new key overlap during transition periods per policy.
- Handle compromised keys via trust updates/denylists and revoking affected tokens.
- Monitor issuer metadata and trust configuration changes.

Do not continue trusting a revoked key just because it remains in a long-lived cache. For sensitive actions, consider the latest trust state.

### 4.4. Token type confusion

Some systems accept multiple kinds of JWTs: ID Tokens, access tokens, logout tokens, client assertions, or internal tokens. If a single validator accepts every token without distinguishing purpose, a token valid in one flow can be misused in another.

Separate validators or profiles by token type, issuer, audience, required claims, and algorithms. Check the typ claim when used by the profile; do not guess token type merely from having three dot-separated segments.

## 5. Claims in SAML

A SAML assertion is an XML structure issued by an Identity Provider to a Service Provider. It may contain a subject, conditions, an authentication statement, and an attribute statement.

### 5.1. Key components

| Component | Meaning | Required checks |
| --- | --- | --- |
| **Issuer** | IdP issuing the assertion. | Must belong to the trusted issuer allowlist. |
| **Subject / NameID** | Subject identifier per format/profile. | Stable mapping and correct tenant. |
| **Conditions** | Time and audience conditions. | Check NotBefore, NotOnOrAfter, and AudienceRestriction. |
| **Recipient / Destination** | Endpoint receiving the response/assertion. | Matches configured endpoint. |
| **InResponseTo** | Links response to AuthnRequest. | Check request correlation in SP-initiated flows. |
| **AuthnStatement** | Authentication event details. | Check context and timing per policy. |
| **AttributeStatement** | Subject attributes/claims. | Check namespace, source, and mapping. |
| **Signature** | Integrity proof and issuer signing key. | Verify the exact node/element being used. |

### 5.2. XML signature wrapping and safe parsing

SAML uses XML Signature, making how elements are parsed and identified critical. A common vulnerability occurs when the library verifies one element while the application reads a different element with the same name or ID. This can lead to signature wrapping.

Use a vetted SAML library, enable proper signature and schema validation, enforce unique IDs, pinpoint the exact signed assertion, and use that exact node for authorization. Do not write custom XML signature validation or disable checks for "compatibility."

### 5.3. NameID is not always an email

NameID can be persistent, transient, email-address, or another format. Its meaning and lifecycle depend on the IdP/SP agreement. Do not assume NameID is an email or immutable across all service providers.

## 6. Claim mapping and federation boundaries

In federation, one organization issues claims under its schema, and the consumer maps them into its internal model. This is a critical trust boundary.

For example:
- IdP issues claim department = Finance.
- The application maps Finance to internal group finance-readers.
- Policy grants that group read access to a set of documents.
- Another action, such as approving a payment, still requires a separate role and approval.

### 6.1. Mappings must be explicit and versioned

Every mapping must define:
- Applicable issuer and tenant.
- Claim name, type, and allowed values.
- Data source and owner.
- Normalization/case-sensitivity rules.
- How missing, null, duplicate, or invalid values are handled.
- Mapping to internal groups/roles/entitlements.
- Version, effective date, and rollback procedure.

Do not use a rule like "any claim named admin is an admin." A partner IdP might issue a group called administrators with a different meaning. Only exact mappings from trusted issuers and tenants may participate in policy.

### 6.2. Do not let claims choose the tenant

In multi-tenant systems, tenant context must be bound to issuer, client, subject, and request. Do not trust a tenant ID sent by the browser or a custom claim without an approved mapping.

APIs must verify:
- Token audience is the API being called.
- Subject is linked to an account within the tenant.
- Membership is active.
- Resource belongs to the corresponding tenant.
- Claim/role has an appropriate source and scope.
- Action is permitted on the specific object.

A token with tenant = A does not automatically grant access to every object in tenant A; authorization still requires resource-level checks.

### 6.3. Group overage and oversized claims

A user may belong to hundreds or thousands of groups. Putting all groups into a token bloats token size, increases latency, and can exceed header/cookie limits. Some IdPs use an overage indicator or a separate endpoint to query group membership.

Consumers must:
- Understand the provider's overage indicator semantics.
- Call the supplementary endpoint with an appropriate token and audience.
- Not treat missing groups in a token as lack of membership if the provider signals overage.
- Cache membership with TTL and handle revocation.
- Limit issued groups per client/tenant and purpose.

Do not infer group membership from display names or client-supplied data.

## 7. Identity claims are not authorization decisions

Authentication answers "which principal was authenticated and how?". Authorization answers "is this principal allowed to perform this action on this specific resource?".

Claims can be an input to authorization, but policies must combine:
- Subject and actor.
- Issuer and claim trust level.
- Tenant, organization, and resource ownership.
- Action and scope.
- Active membership/role.
- Authentication assurance and freshness.
- Request context.
- Approvals or business constraints.

For example, the claim department = Finance does not automatically grant permission to read all financial data. A policy may require the user to belong to the right tenant, hold an active finance-reader role, have the resource within their assigned scope, and have a session meeting required assurance.

### 7.1. Scope is not synonymous with role

OAuth scopes typically describe permissions granted to a client for an API/resource, such as reading records or writing data. Scopes do not necessarily describe a human's job title or role. A client with a read scope must still check user/subject and object-level authorization when the API acts on behalf of a user.

### 7.2. Claims do not replace current state checks

An access token may contain an admin role at issuance time. Later, the user loses the role, leaves the tenant, or has their account suspended. If the resource server checks only signature and expiry, the stale claim may continue to be accepted.

Ways to reduce stale authorization:
- Appropriate access token lifetimes.
- Introspection or state lookup for sensitive actions.
- Account/session version or authorization epoch.
- Event-driven cache invalidation.
- Checking membership/resource ownership close to time of use.
- Revoking grants/sessions upon lifecycle changes.

Not every API needs to query the directory on every request; consistency requirements must match the decision's consequences and revocation capabilities.

## 8. Freshness and provenance of claims

A claim may be accurate at issuance time but become wrong afterward. Emails change, employees leave the organization, roles are revoked, tenant memberships expire, or devices are flagged non-compliant.

Each important claim should have defined semantics regarding:
- Issuing source and provenance.
- When the underlying data was updated.
- When the token/assertion was issued.
- Lifetime and caching policy.
- Which events invalidate the claim.
- How consumers obtain fresh data.

### 8.1. Token lifetime is not attribute freshness

A token issued one minute ago can still contain group memberships synced from a directory yesterday. iat indicates when the token was created, not necessarily when the source data was updated.

If freshness is needed for an attribute, require a dedicated claim or query the authoritative source. Do not infer that data was freshly verified solely from a new token.

### 8.2. Authentication freshness and claim freshness

auth_time relates to when the user authenticated; it does not mean every profile attribute was just checked. Someone can authenticate with a passkey right now while the department claim in the directory remains outdated.

Policy must define required freshness per purpose:
- Fresh authentication for recovery changes.
- Fresh membership for granting admin privileges.
- Fresh employment status for employee resources.
- Fresh certificate status for workload authentication.
- Fresh device posture for exporting sensitive data.

## 9. Pairwise subjects and privacy protection

OIDC supports pairwise subject identifiers so the same person can have different sub values across different clients/sectors. This makes it harder for RPs to easily correlate a person's activity across services.

### 9.1. Why are pairwise subjects needed?

If every application receives the same global subject identifier, parties can cross-reference data and build cross-service usage profiles. Pairwise subjects reduce this direct linkability.

Organizations need to:
- Understand the OP's sector identifiers and pairwise sub generation rules.
- Keep internal mappings within controlled scope and legitimate purposes.
- Not assume sub values across two clients will match.
- Have account linking/consent procedures when identity sharing is required.
- Consider impacts when changing sector identifiers or migrating clients.

### 9.2. Data minimization

Issue only the claims a client needs. Avoid including:
- Unnecessary personal identification numbers.
- Birthdates or exact addresses when there is no purpose.
- Internal groups/roles for clients that do not need to know them.
- Health, financial, or sensitive attributes.
- Detailed device information capable of fingerprinting the user.

Claims in JWTs can end up in logs, browser tooling, proxies, or telemetry. Do not treat tokens as full personal dossiers.

### 9.3. Consent and purpose limitation

User consent can be part of sharing claims, and consent screens must clearly describe the client, publisher, data, and permissions. For organizational data or processing based on other policies, individual consent is not always the sole basis. Consumers must follow applicable agreements, laws, and policies.

## 10. Protecting claims in tokens and logs

Claims often contain high-value data. They must be protected in transit, at rest, and during processing.

- Use TLS for token, userinfo, federation, and API endpoints.
- Send tokens only to the intended audience.
- Avoid placing tokens in URL query strings.
- Do not log raw ID Tokens, access tokens, refresh tokens, or SAML assertions.
- Do not store tokens in easily readable client-side locations when architecture offers safer options.
- Limit claim payloads and avoid secrets in custom claims.
- Encrypt tokens if payloads contain data requiring confidentiality and the profile supports it.
- Protect signing keys in HSM/KMS or appropriate secret management.
- Restrict and audit access to JWKS/signing configuration.
- Mask or strip personal data in telemetry.

JWS protects integrity, yet payloads are generally readable by anyone holding the token. Do not put passwords, private keys, recovery codes, or confidential secrets into signed-but-unencrypted JWTs.

## 11. Threat model: abusing identity claims

| Threat | How it happens | Impact | Controls |
| --- | --- | --- | --- |
| **Issuer confusion** | Accepting tokens from an unconfigured issuer. | Attacker issues forged claims. | Issuer allowlist and exact match. |
| **Audience confusion** | API accepts an ID Token or access token meant for another service. | Valid token used in wrong context. | Audience and token type validation. |
| **Subject collision** | Using sub without issuer. | Mislinking two people/identities. | Key external identity by issuer-subject. |
| **Claim injection** | Trusting headers/body/client fields instead of verified claims. | Attacker self-asserts role, tenant, or verified email. | Read claims only from validated assertions; server-side mapping. |
| **Privilege escalation** | Mapping groups/roles from an incorrect or overly broad issuer. | Unintended admin privileges granted. | Issuer/tenant-scoped mapping, least privilege, and approval. |
| **Stale claim** | Token contains a revoked membership/role. | Old permissions remain effective. | TTL, introspection/state check, event invalidation. |
| **Token replay** | Token copied and reused within validity window. | Unauthorized access via bearer token. | Short lifetime, sender constraint, replay controls, and revocation. |
| **Token type confusion** | Using ID Token as access token or vice versa. | Bypasses consumer/audience checks. | Separate validators/profiles and token type checks. |
| **SAML signature wrapping** | Application reads a different node than the signed node. | Unverified assertion used to grant access. | Trusted SAML library, schema/ID checks, and signed-node binding. |
| **Tenant confusion** | Tenant claim not bound to resource. | Cross-tenant access. | Tenant-scoped authorization and object-level checks. |
| **Privacy leakage** | Issuing or logging excessive claims. | Exposure of personal data and activity correlation. | Data minimization, pairwise subjects, retention, and access control. |

## 12. Practical scenario: stale role claim after employee transfers departments

**Context:** Employee Lan transfers from Finance to Operations. The HR directory has updated her department and the IAM system has removed Lan from the finance-approvers group. However, Lan's access token remains valid for another 45 minutes and still contains the finance-approver role claim. During that window, Lan calls the API to approve a transaction.

**Analysis:**

1. The token may have a valid signature and not yet be expired.
2. The role claim reflects state at the time the token was issued.
3. Removing membership in the directory does not alter payloads of already-issued tokens.
4. If the API checks only signature, audience, and expiry, the stale role may be accepted.
5. Successful authentication does not prove approval authority remains valid at request time.

**Redesign:**

- Use short token lifetimes commensurate with risk.
- Emit membership/role change events to update authorization caches or session versions.
- For approval transactions, check current membership and entitlement from an authoritative source or introspection/state service.
- Bind permission to the specific tenant, account, action, and resource.
- Revoke sessions/grants if the change is part of an incident or policy requirement.
- Audit the decision, claim source/version, and verified membership state.

**Exercise:** If Lan just reauthenticated with a passkey after transferring departments, does the stale role claim in her access token become fresh? No. A fresh auth_time only reflects a fresh authentication event; it does not refresh role data. Authorization must fetch fresh membership or a newly issued token from updated sources.

## 13. Checklist for designing and using identity claims

- [ ] Verify issuer, subject, audience, and token/assertion type before using claims.
- [ ] Use the issuer-subject pair for external identities; do not use email as an immutable key.
- [ ] Distinguish identity attribute, claim, credential, authentication result, and permission.
- [ ] Separate ID Token, access token, refresh token, and assertions by consumer/purpose.
- [ ] Verify signatures with keys from a trusted issuer and allowlisted algorithms.
- [ ] Check issuer, audience, expiry, not-before, issued-at, and token type.
- [ ] For OIDC, verify nonce and authentication context per flow/policy.
- [ ] For SAML, verify signature, conditions, audience, recipient, destination, and request correlation.
- [ ] Use vetted federation/JWT libraries; avoid writing custom parsers/validators.
- [ ] Version claim schemas and mappings; handle null, duplicate, overage, and unknown values.
- [ ] Bind group/role mappings to issuer, tenant, client, and authoritative sources.
- [ ] Do not let claims select the tenant or grant permissions across all resources.
- [ ] Enforce separate authorization by subject, actor, tenant, action, and object.
- [ ] Evaluate freshness of underlying source data; a recent token iat does not mean fresh attributes.
- [ ] Handle stale roles/memberships via TTL, introspection, versioning, or event invalidation.
- [ ] Use pairwise subjects when appropriate and enforce controlled linking workflows.
- [ ] Issue only necessary claims; avoid sensitive data and oversized token payloads.
- [ ] Do not log raw tokens/assertions or secrets.
- [ ] Protect signing keys, JWKS configuration, and trust metadata.
- [ ] Test issuer confusion, audience confusion, claim injection, replay, stale claims, and tenant boundaries.

## 14. Self-check questions

**1. What is an identity claim?**  
A structured assertion issued by an issuer about a subject in a defined context, such as subject ID, verified email, tenant, or authentication context.

**2. What does a valid JWT signature prove?**  
It proves the payload has not been altered and was signed with the key matching what the consumer trusts. It does not prove claims are always accurate, fresh, or sufficient to grant permissions.

**3. Why must issuer and audience be checked?**  
Issuer identifies the source of the assertion; audience identifies the consumer permitted to use the token. Skipping either can allow tokens from another source or purpose to be accepted.

**4. Can email be used as a stable account identifier?**  
It should not be by default. Emails can change or be reassigned; use issuer-subject or a stable internal account ID and linking with proof of control.

**5. How do ID Token and Access Token differ?**  
ID Token conveys identity/authentication claims to an OIDC client; Access Token grants resource access to an API per audience/scope/policy.

**6. Does a role claim in a token remain effective after a user loses the role?**  
It may continue to be accepted until the token expires if the resource server does not check current state. Appropriate TTL, introspection, versioning, or invalidation is needed.

**7. Does auth_time prove a department attribute was just updated?**  
No. auth_time only states the authentication timestamp; freshness of a department attribute requires a separate source or timestamp.

**8. Why is an issuer-subject pair needed?**  
Because the same sub value can appear across different issuers; combining both uniquely identifies the external identity within its trust domain.

**9. Is scope synonymous with a user's role?**  
No. Scope typically describes permissions granted to a client on an API/resource; role is a separate authorization attribute requiring clear mapping and policy.

**10. Why minimize the number of claims?**  
To limit personal data exposure, oversized tokens, cross-service activity correlation, and consumers receiving unnecessary data.

**Key takeaway:** Identity claims are assertions issued by an issuer about a subject for a specific audience. Verify source, signature, audience, lifetime, and semantics; map claims in a controlled way by issuer/tenant; assess freshness; protect privacy; and always perform separate authorization on resources and actions. A claim trusted in one flow does not automatically become a universal permission everywhere.
