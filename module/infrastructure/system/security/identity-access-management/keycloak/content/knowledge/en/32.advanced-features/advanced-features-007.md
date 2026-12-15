# Verifiable Credentials and Boundaries with Access Tokens

## 1. Objectives and Scope

In a centralized identity management platform, Keycloak manages realms, accounts, login sessions, clients, roles, and authentication flows. When a system needs to accept evidence from an external organization—such as a professional certification, membership status, or corporate representative authority—the account and token model of a single realm may not capture all requirements.

A **verifiable credential (VC)** is a way of representing cryptographically verifiable claims bound to an issuer. It helps answer: "Which organization attested to this information, and does the evidence meet acceptance criteria?" An **access token** serves a different question: "What permissions is this resource request granted in the current context?"

After this lesson, learners will be able to:

- Distinguish issuer, holder, subject, verifier, and authorization server.
- Explain why a valid credential alone is not sufficient to grant API access.
- Identify where VCs fit in an architecture using Keycloak.
- Design the transition from credential verification results to a bounded authorization policy.
- Evaluate replay, holder binding, credential status, privacy, and tenant differences.

This lesson focuses on general IAM architecture and protocols; examples do not depend on a specific programming language or application framework.

## 2. A Credential Is Evidence of Claims

Suppose a training organization issues An a credential asserting that An completed the course "Operating Identity Systems." An stores the credential in a wallet. Later, an employer asks An to prove possession of the corresponding certificate.

In this scenario:

| Role | Responsibility | Example |
|---|---|---|
| Issuer | Issues credentials and protects signing keys | Training organization |
| Holder | Holds credentials and presents proof when needed | An or the wallet used by An |
| Subject | Entity the claims are about | Learner holding the certificate |
| Verifier | Checks proof and decides whether to accept it for a purpose | Employer |
| Trust authority or trust governance mechanism | Determines which issuers are trusted for each claim type | List of accredited training organizations |

The holder and subject can be the same person, though not always. A person may hold a credential on behalf of an organization; a guardian may present evidence relating to a represented individual. The system must define this relationship according to its credential model and policy.

Credentials can describe people, organizations, devices, or assets. A valid signature protects integrity and helps authenticate the issuing source according to the key mechanism used. It does not by itself prove the information is true in the real world, that the issuer has sufficient authority, or that the requester is the subject.

An unrecognized issuer can still create a credential with a mathematically valid signature. Therefore, **cryptographic verification and trust decisions are two separate steps**.

## 3. Credentials, Presentations, and Access Tokens

### 3.1. Credential

A credential contains claims issued by an issuer along with metadata and protections needed for verification. Depending on the model and format, a credential may describe credential type, issuer, subject, validity period, status, and cryptographic proof.

A credential may be issued before the eventual verifier even exists. For example, a professional certificate issued today can be presented to multiple employers during its validity period.

### 3.2. Presentation

A presentation is the evidence supplied by a holder in a single submission. Depending on format and protocol, it may contain one or more credentials, a subset of disclosed attributes, and proof bound to the holder or current session context.

Presentations help satisfy a specific request—such as proving age 18 or older without disclosing full address and exact birth date—if the credential type and cryptographic mechanism support it.

Not every VC format supports selective disclosure. You cannot arbitrarily delete attributes from a signed credential and expect the signature to remain valid.

### 3.3. Access Token

An access token is issued by an authorization server to a client for accessing a resource server. The resource server evaluates the token alongside resource policies, typically involving issuer, audience, expiration, scopes, or permissions represented per system configuration.

An access token can be an opaque string or a JWT. Thus, "looks like a JWT" does not determine an object's purpose. A JWT-formatted credential and a JWT-formatted access token still have different data types, verification rules, and security purposes.

| Criterion | Verifiable credential / presentation | Access token |
|---|---|---|
| Primary purpose | Supplies evidence of claims and issuing source | Proves granted permission to access a resource |
| Central question | Who attested to what, for which subject, and is the evidence accepted? | Which API may this request call and what may it do? |
| Typical storage | Holder's wallet or credential store | Client or intermediary component per app architecture |
| Intended consumer | Verifier with an appropriate acceptance policy | Resource server configured to accept tokens |
| Lifetime | May be long, short, or have no declared end date; verifier needs its own policy | Usually short to limit the usage window |
| Transaction binding | Presentations may be bound to a challenge, intended recipient, and verification session | Tokens are bound per OAuth model and deployed token type |
| API authorization | Requires a separate authorization decision | Direct input to the resource server's decision |
| Status | May have suspension, revocation, or status checks per credential type | Depends on token lifetime, introspection, session, and deployed revocation mechanisms |

Do not use a VC in place of a refresh token. Nor infer that revoking a credential automatically invalidates every previously issued access token.

## 4. Keycloak's Place in a VC System

Keycloak typically acts as the authorization server and OpenID Provider for applications. The roles of credential issuer, wallet, and verifier are distinct capabilities that must be defined explicitly in the design.

A deployment may choose one of the following models:

1. **Separate issuer service:** Keycloak authenticates users and issues tokens for a credential-issuance API; the issuer service manages schemas, proofs, and credential lifecycles.
2. **Separate verifier:** A service receives presentations, verifies them, and returns outcomes to a login or authorization workflow integrated with Keycloak.
3. **Extension components or add-on capabilities of a distribution:** Certain capabilities may be provided by features, extensions, or integrated products with varying support levels.

Do not assume every Keycloak version ships a complete built-in issuer, verifier, and wallet suite, or shares identical interoperability across all VC profiles. Before designing a production deployment, confirm against the exact running version and components:

- Which roles are supported: issuance, presentation, verification, or only partial protocol support.
- Whether capabilities are stable, experimental, or provided via an extension.
- Which credential formats, algorithms, key types, protocols, and profiles are supported.
- Mechanisms for tenant isolation, key management, credential status, and wallet interoperability.
- Upgrade paths, multi-node operation, and vendor support boundaries.

Adding an Identity Provider in Keycloak does not automatically turn that provider into a VC issuer or verifier. Likewise, a protocol mapper adding claims to a JWT does not by itself form a complete credential issuance flow.

## 5. Issuance Flow and Presentation Flow

### 5.1. Credential Issuance

An issuance flow typically includes:

1. Holder selects an eligible credential type.
2. Issuer authenticates and checks business eligibility conditions.
3. Wallet or client supplies required proofs, including proof of key possession if the profile requires it.
4. Issuer issues the credential in the agreed format.
5. Holder stores the credential and manages subsequent usage.

OpenID for Verifiable Credential Issuance (OpenID4VCI) describes protocol mechanisms for wallets to obtain credentials from issuers. In an issuance system, an OAuth access token may be used to call a credential endpoint. That access token authorizes the issuance operation; it is not the returned credential itself.

Example relationship between artifacts:

```text
Login / authorization
        ↓
Access token for the issuance service
        ↓
Credential request + proof per profile
        ↓
Credential issued by issuer to holder
```

The issuance API must check business conditions. A logged-in account is not automatically entitled to receive a graduation certificate, professional license, or corporate representative authority.

### 5.2. Presentation and Verification

OpenID for Verifiable Presentations (OpenID4VP) handles exchanging presentation requests and responses between a verifier and a wallet. The presentation exchange protocol does not replace issuer trust policy or API authorization policy.

```mermaid
sequenceDiagram
    participant U as User and wallet
    participant V as Verifier
    participant K as Keycloak
    participant C as Application
    participant A as Business API
    C->>K: Start login or authorization flow
    K->>V: Initiate verification per policy
    V->>U: Request evidence and challenge
    U->>V: Presentation per supported protocol
    V->>V: Verify cryptography, trust, binding, status
    V-->>K: Authenticated, session-bound result
    K->>K: Map subject and evaluate permissions
    K-->>C: Complete supported token issuance flow
    C->>A: Access token intended for API
    A->>A: Verify token and resource permissions
```

The diagram depicts an integration architecture, not a claim that Keycloak ships all steps out of the box. How the verifier connects to Keycloak must rely on an implemented, supported flow—such as a login integration or an explicitly designed token issuance mechanism.

Do not assume a credential can be submitted to the OAuth token endpoint in an arbitrary field to receive an access token. Token exchange, if used, also requires confirming the input token types and trust relationships actually supported by the system.

## 6. From Evidence to Access Permissions

Suppose a partner portal lets someone create purchase requests once they prove a company procurement representative role. A credential might describe:

```json
{
  "credential_kind": "OrganizationRepresentative",
  "issuer": "https://issuer.partner.example",
  "subject_ref": "pairwise-subject-reference",
  "organization_id": "ORG-042",
  "capacity": "procurement_requester",
  "valid_until": "2027-03-31T23:59:59Z"
}
```

This is illustrative business-claim data, **not a valid VC in a concrete format**. A real credential requires structure and protections according to the chosen profile.

The verifier validates the credential and presentation, then produces a business outcome such as:

```json
{
  "verification_id": "verification-8d42",
  "policy_id": "partner-procurement-v3",
  "accepted": true,
  "organization_id": "ORG-042",
  "accepted_capacity": "procurement_requester",
  "verified_at": "2026-11-30T08:30:00Z",
  "usable_until": "2026-11-30T08:35:00Z"
}
```

This object is also an internal example. It is trustworthy only when transmitted over an authenticated channel, integrity-protected, and bound to the right transaction. A value `accepted: true` sent directly by a browser is not valid evidence.

Authorization policy can decide:

- The issuer is trusted to attest representative authority for `ORG-042`.
- This capacity permits creating purchase requests only, not approving payments.
- The access token has only the procurement API audience and permission `purchase-request:create`.
- Every request must be scoped to the corresponding organization.
- Approval rights or changing bank details still require separate controls.

The decision should be a bounded mapping:

```text
Verified credential
+ issuer trusted for the claim type
+ matching holder/subject
+ current business request
+ current tenant
+ active policy
→ minimal granted permission set
```

Do not arbitrarily copy a claim such as `role: admin` from a credential into the realm role `admin`. An external issuer must not have authority to choose internal administrative role names.

## 7. Checks to Keep Separate

### 7.1. Format and Object Type

Accept only credential/presentation formats, versions, and types supported by the profile. Parsers must distinguish credentials from access tokens, ID tokens, and other JWTs.

Bound payload size, credential count, structural depth, and proof types before performing expensive operations. Prevent the verifier from fetching arbitrary sender-supplied URLs without network controls and trust policies.

### 7.2. Cryptography and Key Source

Verify signatures or proofs according to the selected format, allowed algorithms, and issuer key-resolution rules. Never trust a key merely because it is embedded in the input payload.

Key sources must be tied to the issuer via defined trust mechanisms. A decentralized identifier may be an option in some ecosystems; VCs do not inherently require a blockchain or a specific DID method.

### 7.3. Issuer Trust

Specify what each issuer is authorized to attest. A university may be trusted to issue academic degrees without having authority to grant representative rights for every business.

A trust policy should specify at least allowed credential types, business scope, applicable organizations or regions, onboarding procedures for issuers, and issuer removal procedures.

### 7.4. Time and Status

Validate time constraints per format, acceptable clock skew, and evidence freshness policy. For credentials with a status mechanism, check per profile: not revoked, not suspended, or equivalent conditions.

Not every credential has a status endpoint. Lack of a status mechanism must be treated as a property of that credential type and acceptance policy, never automatically assumed to mean "active."

When a status source is unreachable, the system must explicitly decide whether to reject, pause, or accept cached results within defined bounds. High-risk actions generally require stricter policy than viewing public content.

### 7.5. Holder Binding and Replay Protection

An issuer's signature on a credential does not necessarily prove the presenter owns the key bound to that credential. Whether holder binding exists and how it is guaranteed depends on the format and protocol.

When the profile supports holder proof, the verifier must check the matching bound key, challenge or nonce, intended recipient, and session context. Challenges must be unpredictable, short-lived, consumed per protocol rules, and never reused across transactions.

A screenshot of a credential or a previously valid presentation must not be re-accepted merely because the issuer's signature remains valid. Conversely, a single credential can be validly presented multiple times if each submission generates a fresh presentation under proper replay protections.

### 7.6. Subject and Local Account

When linking to a Keycloak account is required, use explicit identifier rules. Never auto-merge accounts solely because two systems supply the same email address, display name, or phone number.

A subject identifier is meaningful only within its namespace. Account for issuer, identifier scope, linking evidence, and conflict handling. For representative workflows, also verify the holder is authorized to act for the relevant subject or organization.

## 8. Selective Disclosure and Privacy

The goal is usually to prove eligibility rather than collect an entire personal dossier. For example:

| Application need | Data to request | Data usually unnecessary |
|---|---|---|
| Allow enrollment in an advanced course | Proof of passing prerequisite certificate | Full academic transcript and home address |
| Confirm procurement representative | Organization and accepted capacity | Full HR personnel file |
| Restrict content by age | Proof of meeting age threshold if supported by profile | Exact date of birth |

SD-JWT is a mechanism related to selective disclosure for JWT-based data; specific credential profiles govern how it is used. Other VC models may use different mechanisms. Do not collapse all these techniques into a single format.

Selective disclosure does not automatically guarantee unlinkability across multiple uses. A stable identifier, key, signature, status metadata, or rare attribute combination can still allow parties to correlate a user across transactions. Unlinkability depends on cryptographic design, format, protocol, and operational behavior alike.

In Keycloak deployments and integrated services:

- Map into tokens only attributes the API genuinely needs.
- Avoid storing entire credentials in user attributes or session notes without clear justification.
- Never log presentations, tokens, full personal data, or private keys.
- Bound retention time for verification results and identifying data.
- Evaluate whether status lookups disclose when and where a credential is used to the issuer or third services.

The more personal data a token carries, the more every component receiving or logging that token becomes a data-processing point requiring governance.

## 9. Permission Lifecycle and Evidence Freshness

A credential may remain valid for months, while API access permissions change by the minute or per transaction. That is why a single verification should not become a permanent role without a maintenance policy.

Example:

```text
08:30  Presentation accepted
08:31  Access token issued, expires in 5 minutes
08:32  Credential suspended
08:33  API receives still-unexpired access token
```

At the last step, the API may still accept the token if it validates tokens locally without fresh signals. Credential suspension does not propagate backward into already-issued tokens.

Architecture must choose appropriate mechanisms:

- Short-lived tokens to cap how long stale permissions remain usable.
- Re-verification when issuing or refreshing sensitive permissions.
- Transaction-time permission status checks for operations needing high freshness.
- Session or permission revocation mechanisms deployed and tested on trustworthy change events.
- Bounding lifetime of verifier results and storing provenance for derived attributes.

A refresh token merely permits requesting new tokens under server policy. If refresh workflows do not re-check credential conditions when needed, derived permissions can persist longer than intended.

When mapping into groups or roles in Keycloak, provide a procedure to remove or update permissions. A role added during an earlier login can linger after credential expiration without a corresponding lifecycle mechanism.

## 10. Tenant Boundaries and Key Governance

A multi-tenant platform must define trust boundaries per tenant. An issuer accepted by tenant A is not automatically trusted by tenant B.

Components that must be bound to the tenant or corresponding policy scope:

- List of trusted issuers and claim types.
- Presentation requests, callbacks, and transaction state.
- Signing keys, key sources, status records, and verification caches.
- Mappings for subjects, organizations, roles, groups, and API audiences.
- Audit logs and administrative permissions for verifier configuration.

If multiple tenants share one realm, integrated applications and services still need clear isolation mechanisms. If using multiple realms, still inspect every service outside Keycloak; realm separation alone does not ensure verifier caches or databases are properly isolated.

Never apply the same acceptance policy across all evidence types simply to ease configuration. A credential for classroom access and a credential for approving financial transactions carry different trust requirements.

For issuers, credential signing key management has its own lifecycle. Rotating Keycloak's token signing keys does not rotate an independent issuer's credential keys. Long-lived credentials also need strategies for verifying against older keys, handling key compromise, and retaining data required by the active profile.

## 11. Operating a Verifier in High Availability

A verifier sits on the login or authorization path, so failures directly impact users.

A multi-node design must share or synchronize transaction state adequately to guarantee:

- Nonces and transactions cannot be replayed when requests land on another node.
- Verification results complete only for the right session and right client.
- Retries do not trigger multiple business-invalid permission grants.
- Status caches and trust policies have explicit age limits, versions, and scopes.
- Updates for suspect issuers or emergency policy changes take effect within expected timeframes.

Monitoring should reflect business outcomes and failure reasons: untrusted issuer, wrong credential type, invalid holder proof, expired nonce, unreachable status, or downstream dependency errors.

Logs may record transaction IDs, tenant, policy version, timestamps, and sanitized result codes. Retain issuer or subject identifiers only when necessary and allowed by data rules.

Without administrative permission for verifier configuration, nobody should be able to add new issuers, change mappings to admin roles, or disable status checks. Such changes must be treated as critical authorization policy changes.

## 12. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| API accepts any JWT signed by a familiar issuer | Confuses credentials or other tokens with access tokens | Enforce distinct rules by object type, issuer, audience, and purpose |
| Valid signature grants roles immediately | Bypasses trust scope and business policy | Separate evidence verification from authorization decisions |
| Using email in VC to auto-link accounts | Account takeover or wrong merge | Design verified account linking with conflict handling |
| Skipping holder binding when profile requires it | Others can reuse copied credentials | Verify holder proof and transaction binding |
| Assuming revoked credential invalidates old tokens | Stale permissions continue working | Define explicit validity windows and permission refresh mechanisms |
| Storing full credential inside access token | Data exposure and token bloat | Issue only claims required by the API |
| Letting external issuer choose realm role names | Unintended privilege escalation | Use governed mapping tables scoped by tenant |
| Treating support for one protocol as support for all wallets | Interoperability failures in production | Agree on profiles and test with real wallets and formats |
| Turning temporary evidence into permanent groups | Permissions outlive initial conditions | Track expiration, provenance, and permission revocation workflows |

## 13. Design Exercise

An enterprise support portal uses Keycloak for login. Users hold credentials certifying them as support staff of a distributor. The portal lets them view organization tickets, while only team leads may approve refunds.

Design a solution addressing these requirements:

1. Who is trusted to attest the employee-organization relationship? Should that issuer also attest refund-approval authority?
2. Which attributes must the credential disclose to view tickets?
3. How is the presentation bound to the login session and the holder?
4. How do you link the subject to a Keycloak account without using email as sole evidence?
5. What audience, permissions, and organization scope should the access token carry?
6. If an employee resigns right after verification, how long can old permissions survive?
7. When the status service is down, should ticket viewing and refund approval share the same policy?
8. What logs suffice to investigate a permission grant without storing the entire credential?

A sound approach derives ticket-viewing rights only from an accredited issuer, binds those rights to the organization, uses short lifetimes, and re-verifies per policy. Refund authority requires a separate source of authority and separate controls—never extrapolate it from general employee status.

## 14. Principles to Remember

A VC carries verifiable claims. A presentation delivers evidence into a transaction. An access token expresses granted permissions for resource access. These artifacts may appear together in a single flow, yet their roles are never interchangeable.

In a Keycloak-based architecture, explicitly define which component issues credentials, which verifies them, which policy turns evidence into permissions, and which enforces permissions at the API. Maintain least privilege, tenant boundaries, evidence freshness, and privacy across that entire chain.