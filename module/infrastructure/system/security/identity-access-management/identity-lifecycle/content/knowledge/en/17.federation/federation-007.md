# Federation Metadata: Configuring Trust Relationships Across IAM Systems

**Federation metadata** is a structured set of information that helps parties participating in **identity federation** determine **who the partner is, where protocol endpoints are located, which public keys/certificates are used, and which communication mechanisms are supported**. With **SAML 2.0**, metadata is typically exchanged as XML containing entity identifiers, IdP/SP roles, endpoints, and public certificates. With **OpenID Connect (OIDC)**, provider configuration details are commonly published via a JSON **discovery document**, combined with a **JSON Web Key Set (JWKS)** for public keys.

In an **Identity and Access Management (IAM)** system, metadata helps applications receive authentication results from an **Identity Provider (IdP)** in a controlled manner. However, metadata **does not independently prove every user's identity**, **does not replace actual signature/message validation**, **does not automatically create accounts**, and **does not grant business permissions**. It is one part of **establishing and maintaining trust boundaries**, requiring source verification, secure updates, and change monitoring.

This lesson belongs to the **Federation** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. When managing identity lifecycles under **Joiner–Mover–Leaver (JML)**, an organization may use **IdP/SSO** for authentication, **SCIM/APIs** for account synchronization, and **RBAC/ABAC** for authorization. Federation metadata helps applications exchange login results with the right partner; updating roles, revoking users, managing service accounts, and reducing **residual access** still require dedicated lifecycle controls and auditing.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what **federation metadata** is, when it is used, and how it differs from user data.
2. Distinguish **SAML IdP/SP metadata** from **OIDC discovery documents, JWKS, and client registration**.
3. Identify critical fields: **entityID, issuer, SSO/ACS endpoints, signing/encryption keys, redirect URI, audience**, and permitted algorithms.
4. Describe how to establish initial trust rather than accepting arbitrary metadata from an unverified URL.
5. Understand **key/certificate rollover**, metadata expiration, caching, and change verification.
6. Analyze consequences when metadata is wrong, stale, hijacked, or contains attacker-controlled endpoints/keys.
7. Design operational checks, audit evidence, and response steps when changing IdPs, SPs, or applications.
8. Connect federation metadata with **SSO, MFA, SCIM, RBAC/ABAC, service accounts**, and **Joiner–Mover–Leaver** events.

## 2. What Does Metadata Establish, and What Does It Not Establish?

An SSO integration involves at least two distinct questions:

- **Trust establishment:** "Which IdP is the application partnering with, and which endpoints and keys are accepted?"
- **Login enforcement:** "Was this session's authentication message actually issued by the trusted IdP, intended for the exact application, still valid, and tied to the right transaction?"

Federation metadata supports the first question. Validating the **SAML assertion** or **OIDC ID token**, time conditions, intended recipient, and session state addresses the second question.

| Component | Data or Responsibility | Does Not Automatically Guarantee |
|---|---|---|
| **Federation metadata** | Partner identifier, endpoints, public keys, protocol mechanisms | That the user signed in validly |
| **Identity proofing** | Basis for verifying who the user is | Having accounts and permissions in every application |
| **Authentication** | User/subject proves control of an authenticator | Having permission to read all data |
| **Federation / SSO message** | Authentication result or claims delivered to app per protocol | That a local account is already provisioned |
| **SCIM / provisioning** | Create, update, deactivate users/groups if target supports | That all issued sessions/tokens are revoked |
| **RBAC / ABAC** | Policies on actions, resources, status, and context | That metadata keys/certificates were verified |
| **Audit / reconciliation** | Tracking configuration, changes, effective permissions | Automatic remediation of drift without workflows |

**Example:** An application receives an ID token whose signature matches a key in JWKS. That is **insufficient** if the app fails to check `iss`, `aud`, time conditions, nonce when applicable, and other protocol constraints. Similarly, having SAML metadata for the right partner does not entitle the app to accept arbitrary XML assertions sent to its endpoint.

## 3. Roles in Identity Federation

### 3.1. SAML: Identity Provider and Service Provider

- **Identity Provider (IdP):** Authenticates users and issues SAML assertions under a trust relationship.
- **Service Provider (SP):** Application consuming SAML Responses/Assertions and deciding whether to establish sessions.
- **IdP metadata:** Describes the IdP, public keys/certificates used for respective purposes, SSO endpoints, bindings, and supported capabilities.
- **SP metadata:** Describes the SP, entityID, Assertion Consumer Service (**ACS**) endpoints, and when required, keys/certificates for the IdP to verify request signatures or encrypt assertions.

**Both sides must configure mutual acceptance** per policy. An SP importing an IdP URL on its own does not create a secure trust relationship unless the URL and metadata are confirmed from an authoritative source.

### 3.2. OIDC: OpenID Provider and Relying Party

- **OpenID Provider (OP):** IdP supporting OIDC, issuing ID tokens and related information.
- **Relying Party (RP) / OIDC client:** Application requesting sign-in and validating ID tokens.
- **Discovery metadata:** Describes `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, and protocol capabilities.
- **JWKS:** Set of public keys published for consumers to verify signatures/tokens per policy.
- **Client registration:** Client ID, redirect URI, client authentication method, and usage conditions registered with the OP. **A discovery document does not automatically register an application as a trusted client.**

### 3.3. Federation Metadata and Service Accounts

In machine-to-machine systems, metadata of an **authorization server** or trust details of a **workload identity provider** can help applications verify tokens and endpoints. Even so, this must not be treated as a human SSO flow: workloads must have **IDs, technical owners, audience/scope policies, key/credential management, and dedicated lifecycles**.

## 4. Comparing SAML Metadata and OIDC Discovery

| Criterion | **SAML 2.0 metadata** | **OIDC discovery / JWKS** |
|---|---|---|
| Format | XML | JSON for discovery; JSON for JWKS |
| Issuer identifier | IdP `entityID` | `issuer` (`iss` in ID token must match) |
| Application identifier | SP `entityID` | Registered `client_id` / audience |
| Login destination | `SingleSignOnService` with Binding | `authorization_endpoint` |
| Result destination | SP `AssertionConsumerService` | Registered `redirect_uri` for client |
| Token exchange | SAML Response/Assertion and bindings | Authorization code/token endpoint per flow |
| Public keys | `KeyDescriptor` and corresponding cert/key | `jwks_uri` pointing to JWKS; keys have `kid`, `kty`, etc. |
| Algorithms / capabilities | Depends on metadata/profile and trust config | `id_token_signing_alg_values_supported` and supported fields |
| Fetch / update | File exchange, metadata URL, aggregate, or platform config | Typically fetched via HTTPS discovery document and JWKS from trusted issuer |
| Session / logout | Supported endpoints and app config | Logout endpoints/features depending on support |
| App permission granting | Not metadata's job | Not discovery/JWKS's job |

Both require **secure trust initialization**, endpoint/key checks, change handling, and authentication message validation. Never pick a protocol solely because one side offers a metadata URL: application requirements, protocol assurances, and operability must be confirmed.

## 5. Structure of SAML IdP Metadata

SAML metadata describes an entity using `EntityDescriptor`. An IdP typically has an `IDPSSODescriptor` and may list one or more SSO endpoints, bindings, and keys used for specific tasks.

### 5.1. Illustrative XML Example

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<EntityDescriptor
    xmlns="urn:oasis:names:tc:SAML:2.0:metadata"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    entityID="https://login.example.test/saml/idp"
    validUntil="2026-12-31T23:59:59Z">

  <IDPSSODescriptor
      protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol">

    <KeyDescriptor use="signing">
      <ds:KeyInfo>
        <ds:X509Data>
          <ds:X509Certificate>
            BASE64_PUBLIC_CERTIFICATE_PLACEHOLDER
          </ds:X509Certificate>
        </ds:X509Data>
      </ds:KeyInfo>
    </KeyDescriptor>

    <NameIDFormat>
      urn:oasis:names:tc:SAML:2.0:nameid-format:persistent
    </NameIDFormat>

    <SingleSignOnService
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
        Location="https://login.example.test/saml/sso"/>
  </IDPSSODescriptor>
</EntityDescriptor>
~~~

**Structural reading example only:** The `BASE64_PUBLIC_CERTIFICATE_PLACEHOLDER` certificate is invalid and the XML contains no metadata signature; **it cannot be used as a real configuration**. In real systems, source/trust chains must be verified per design, algorithms, keys, versions, and protocol conditions.

### 5.2. Interpreting Each Component

| Field or Element | Meaning | Common Pitfall |
|---|---|---|
| `entityID` | Logical identifier of the SAML entity | Confusing with an endpoint URL, changing identifier on host change |
| `IDPSSODescriptor` | Publishes IdP SSO role/capabilities | Misreading SP metadata as IdP metadata |
| `protocolSupportEnumeration` | Advertised protocols | Accepting disallowed protocols |
| `KeyDescriptor use="signing"` | Specifies key for signing tasks | Mistakenly using an encryption key to verify signatures |
| `ds:X509Certificate` | Certificate/public key data in metadata | Treating certificate presence as proof of a trusted source |
| `SingleSignOnService` | Endpoint and binding receiving SSO requests | Sending wrong binding or unverified endpoint |
| `NameIDFormat` | Supported subject identifier formats | Arbitrarily using email instead of a stable identifier |
| `validUntil` | Validity limit of metadata when declared | Continuing to use expired data indefinitely |
| `cacheDuration` (if present) | Metadata caching hint per applied mechanism | Treating cache hints as a guarantee keys are unrevoked |

**Important:** `entityID` is an **identifier**; even though it often looks like a URI, do not assume it is an endpoint you can open to sign in. Endpoints must be read from their dedicated elements and verified against trusted configuration.

## 6. Structure of SAML SP Metadata and ACS

In SAML, the SP also has metadata so the IdP knows where the application receives SAML Responses and, when required, which key to use to verify AuthnRequests or encrypt assertions.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<EntityDescriptor
    xmlns="urn:oasis:names:tc:SAML:2.0:metadata"
    entityID="https://app.example.test/saml/sp">

  <SPSSODescriptor
      AuthnRequestsSigned="true"
      WantAssertionsSigned="true"
      protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol">

    <AssertionConsumerService
        index="0"
        isDefault="true"
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
        Location="https://app.example.test/saml/acs"/>
  </SPSSODescriptor>
</EntityDescriptor>
~~~

This is an **abbreviated structural example**, not complete production metadata. `AuthnRequestsSigned="true"` declares the SP intends to sign requests in this setup, yet the example **does not yet supply a KeyDescriptor** for the IdP to verify signatures. A real integration must satisfy bilateral key and policy requirements.

### 6.1. What the SP Must Verify Independently

When receiving a SAML Response/Assertion, the SP generally must check factors suited to the profile:

- **Issuer** matches the exact trusted IdP.
- **Signature** on the exact required element, issued by an accepted key; prevent XML signature wrapping with a safe library.
- **AudienceRestriction** targets the exact SP.
- **Recipient/Destination** and ACS match permitted endpoints.
- **Timestamps** such as `NotBefore`, `NotOnOrAfter` within reasonable clock skew.
- **InResponseTo** binds to AuthnRequest when applicable; block replay.
- **Subject / NameID** maps to the right identity/account without auto-merging people by name/email.

Simply having the right ACS URL or a certificate inside metadata **is not enough** to guarantee an assertion is valid.

## 7. OIDC Provider Configuration: Discovery Metadata

In OIDC, an application can query the configuration document published by an OP. For example, for issuer `https://idp.example.test`, a common discovery location is:

~~~text
https://idp.example.test/.well-known/openid-configuration
~~~

For issuers with path components or other cases, constructing the discovery URL must follow specifications and actual configuration, rather than arbitrary string concatenation.

### 7.1. Discovery JSON Example

~~~json
{
  "issuer": "https://idp.example.test",
  "authorization_endpoint": "https://idp.example.test/oauth2/authorize",
  "token_endpoint": "https://idp.example.test/oauth2/token",
  "jwks_uri": "https://idp.example.test/.well-known/jwks.json",
  "userinfo_endpoint": "https://idp.example.test/oidc/userinfo",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "scopes_supported": ["openid", "profile", "email"],
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt"
  ]
}
~~~

This is an **example with dummy `example.test` endpoints**, not representing a real provider. Fields must reflect real capabilities and policies; certain endpoints or features might not be provided.

### 7.2. Important Fields

| Field | Role | Design Check |
|---|---|---|
| `issuer` | OP issuer identifier | Must match the trusted issuer and `iss` in the ID token |
| `authorization_endpoint` | Endpoint initiating sign-in/authorization | HTTPS, URL within accepted configuration |
| `token_endpoint` | Exchanges authorization code for tokens, appropriate grants | Protect connection and enforce proper client authentication |
| `jwks_uri` | Location publishing public key set | Trusted source, fetch/cache/rotation policy |
| `response_types_supported` | Response types supported by OP | Pick only flows permitted by the application |
| `id_token_signing_alg_values_supported` | ID token signing algorithms advertised by OP | Accept only intersection of capabilities and security allowlist |
| `subject_types_supported` | Advertised subject identifier model | Map stable subjects per policy |
| `userinfo_endpoint` | Endpoint for fetching extra claims when used | Check token/scope and subject binding |
| `end_session_endpoint` (optional) | Logout endpoint if available | Do not infer revocation of all sessions and tokens |
| `token_endpoint_auth_methods_supported` | Supported client authentication methods | Choose registered method matching client capabilities |

**Discovery does not mean every listed method is safe for the application.** The client must configure its own **allowlist of flows/algorithms, redirect URIs, client type, and policies**. Metadata helps discover OP capabilities; **it does not permit downgrades** or bypassing application security boundaries.

### 7.3. Caution with Issuers and Multi-Tenancy

An IdP service may host multiple tenants or issuers. Merely sharing a domain name or brand **does not equate to sharing a trust boundary**. An app must define precisely which issuer is allowed, how tenants and subjects are mapped, and which partner logins carry authority.

Do not trust an ID token from a different issuer simply because its signature uses a key appearing on an endpoint of the same vendor; validating **issuer, audience, subject, nonce, and transaction** remains mandatory per protocol.

## 8. JWKS and Public Key Management

A **JSON Web Key Set (JWKS)** is a structure containing one or more **JSON Web Keys (JWKs)**. The OP publishes public keys at `jwks_uri`; applications use the appropriate key to verify ID token signatures or tokens designed for this purpose.

### 8.1. Abbreviated JWKS Example

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-2026-b",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS_PLACEHOLDER",
      "e": "AQAB"
    }
  ]
}
~~~

**Not a live key set**, as `n` is a placeholder string. In real JWKs, key fields must match valid structures and cryptographic values; only **public key** material should appear at a public JWKS endpoint. **Never publish private keys**, symmetric secrets, or admin credentials in a public JWKS.

### 8.2. Role of Each Field

- `kty`: Key type, such as RSA or EC per configuration.
- `kid`: Identifier helping select candidate keys; **does not prove trust by itself**.
- `use`: Intended usage, such as `sig` for signatures when declared.
- `alg`: Associated algorithm if declared; **does not replace client allowlists**.
- Public key parameters such as `n`/`e` for RSA used in signature verification.

**Proper verification:** The app fetches keys exclusively from the **JWKS of the trusted OP**, selects the candidate key, checks algorithm/signature, checks required claims, and only then accepts the result. Never take an arbitrary `jku` or key URL supplied inside an untrusted token and auto-fetch it for verification.

### 8.3. Metadata Is Not a Place for Private Keys

- **Signing private key** belongs to the issuer and must be protected under key management procedures.
- **Signing public key/certificate** may appear in metadata or JWKS for partners to verify.
- **TLS certificate** secures HTTPS transport, carrying a different lifecycle and verification model from SAML/JWT signing keys.
- **Encryption key** serves a different purpose from signing keys; roles and usage directions must be kept distinct.

A valid HTTPS endpoint **is insufficient to prove that entity is an IdP the application is authorized to trust**. HTTPS secures the transport connection to the accessed endpoint; **federation identity and keys still require verification against approved trust configuration**.

## 9. Where Is Federation Metadata Used in the Login Flow?

Metadata is normally loaded/configured **before users sign in** and refreshed during operations. When a login session occurs, the app applies trusted metadata to issue requests and validate results.

~~~mermaid
sequenceDiagram
    autonumber
    actor Admin as IAM / integration admin
    participant RP as Application RP / SP
    participant OP as IdP / OP
    actor User as User

    Admin->>RP: Approve partner, issuer/entityID, and policy
    RP->>OP: Fetch metadata / discovery / JWKS via allowed channel
    OP-->>RP: Endpoints, public keys, protocol capabilities
    RP->>RP: Authenticate source, bind trust, and configure
    User->>RP: Request access
    RP->>OP: Authentication request per protocol
    OP->>User: Authenticate/MFA as needed
    User-->>OP: Complete required method
    OP-->>RP: Federation result
    RP->>RP: Check signature, issuer, audience,\nrequest correlation, and time
    RP->>RP: Map identity and check status
    RP-->>User: App session if valid
~~~

**Diagram limitation:** Actual exchanges may travel through browsers, redirects, POST bindings, token endpoints, or front channels; the diagram groups steps to highlight the relationship between **pre-session metadata** and **in-session message checks**.

### Metadata Does Not Automatically Decide Business Access

An app may successfully authenticate a user via OIDC/SAML yet still must:

1. Identify the exact identity/account per approved mappings.
2. Check whether an application account exists or valid provisioning is needed.
3. Compute and enforce **RBAC/ABAC** based on roles, projects, JML state, environment, and resources.
4. Block ungrounded access, even when the SSO session or ID token remains cryptographically valid.

## 10. Trust Bootstrap

Perhaps the riskiest step is **deciding which metadata to trust**. If an attacker replaces a metadata URL with their own endpoints and keys, the application can be directed to a rogue issuer, even though signature verification against **that rogue key** returns "valid."

### 10.1. Onboarding a Federation Partner

1. **Identify partner:** Confirm organization, tenant, SP/IdP, and integration purpose via an authoritative business source.
2. **Approve trust boundary:** Specify `entityID` or `issuer`, permitted endpoints, and assurance policies.
3. **Receive metadata via verified source:** URL/file/aggregate cross-checked independently against approved details, not solely self-asserted email.
4. **Verify integrity and provenance:** Check metadata signatures when using signed metadata, trust chains, and metadata signing keys/certificates per design; for discovery, verify connections and matching issuer/endpoints per established relationship.
5. **Select protocols and algorithms:** Enable only policy-compliant bindings, flows, signing/encryption methods, algorithms, and redirects/ACS.
6. **Register client/SP:** Define exact client ID, redirect URI, ACS, audience, AuthnRequest signing if applicable, and result validation rules.
7. **Run integration tests:** Successful auth, rejection of wrong-issuer/audience/key tokens/assertions, expiry checks, and scoped logout.
8. **Store configuration and owner:** Record partner, metadata source, version, accepted keys/certificates, approver, and update plan.

**Note:** Signed SAML metadata is meaningful only if the signature is checked with a **pre-trusted metadata signing key**. Never use a certificate embedded inside an untrusted document as the sole proof to trust that signature; that is a **self-signed source validation** flaw.

### 10.2. Public Metadata Does Not Mean Auto-Trust

An endpoint like `https://.../.well-known/openid-configuration` may be publicly readable for configuration discovery. Successfully fetching it does not permit an application to automatically trust every returned issuer. In dynamic federation models, explicit trust-establishment policies and mechanisms are required; **never turn user-supplied input into an uncontrolled metadata or JWKS fetch URL**.

## 11. Security Controls When Fetching and Parsing Metadata

| Risk | Scenario | Control |
|---|---|---|
| **Metadata source substitution** | Attacker points app to a rogue IdP | Pin approved source/issuer/entityID; change management |
| **SSRF** | Backend fetches user-supplied metadata URL pointing to internal network | Source allowlist, block improper internal IPs/endpoints, control redirects |
| **XML parser attacks** | SAML XML contains external entities or DoS payloads | Safe parser, disable unnecessary XXE/DTDs, bound size/depth |
| **Bad metadata signature** | Document tampered in transit or untrusted source | Verify signature against configured trust anchor when applicable |
| **Weak/downgraded algorithms** | Metadata or token proposes disallowed algorithm | Policy algorithm allowlist; never trust `alg` blindly |
| **Key confusion** | Mixing up signing, encryption, or TLS keys | Distinguish key roles and usage |
| **Stale cache** | Partner rotated keys; app retains old metadata | Monitored refresh, TTL/validity checks, pre-expiry alerts |
| **Tenant/issuer confusion** | Token from another tenant on same domain accepted | Exact issuer checks, audience, subject, tenant policy |
| **Endpoint injection** | Redirect/ACS altered to unexpected host | Exact registration, diffing, and endpoint change approval |
| **Oversized/complex metadata** | XML/JWKS has excessive keys or malformed elements | Limit payload size, key count, processing time, and structure |
| **Sensitive config leakage** | Private keys/client secrets in shared documents | Publish public keys only; keep secrets in secret manager |
| **Auto-trusting token keys** | Token carries rogue JWKS URL | Never fetch key URLs from untrusted input |

**Fetching over HTTPS is necessary for many deployments, yet does not replace checking partner identity and policies.** For metadata distributed via files or aggregates, verify source and integrity via appropriate mechanisms.

### 11.1. Notable XML Processing Flaws

Since SAML uses XML, parsers must be configured to prevent **XML External Entity (XXE)** attacks, entity expansion, and untrusted document risks. SAML verification libraries must also prevent **XML signature wrapping** when verifying Response/Assertion signatures.

**Never locate one XML element with a valid signature and trust content from another element.** Ensure data used for identity decisions is the exact content protected by the signature per profile.

## 12. Rotating Keys and Certificates: Key/Certificate Rollover

IdPs and SPs must rotate keys due to expiration, algorithm changes, infrastructure upgrades, or suspected private key compromise. If the issuer switches keys before consumers update trust, sign-ins break. If an application continues trusting a revoked key too long, security risks arise.

### 12.1. Planned Rollover

Illustrative workflow when an **IdP rotates its signing key**:

1. **Prepare:** Identify owners on both sides, dependent RPs/SPs, change schedule, and rollback plan.
2. **Pre-publish:** Where protocol/platform supports, publish the new public key alongside the old key in metadata/JWKS so consumers update beforehand.
3. **Reconcile:** Verify RPs/SPs have loaded and trusted the new key—do not just inspect metadata on the IdP side.
4. **Cut over signing:** IdP begins minting assertions/tokens with the new key at the agreed time.
5. **Observe:** Monitor signature errors, issuer, audience, error codes, and login outcomes.
6. **Remove old key:** Once no valid reliance remains per token lifetimes, metadata caches, and policies, remove the old key from trusted stores.
7. **Retain evidence:** Log change ID, approver, timestamps, metadata versions, test outcomes, and incidents.

~~~mermaid
flowchart LR
    A["Only Key A<br/>currently trusted"] --> B["Publish Key A + B<br/>and prepare cache"]
    B --> C["RPs/SPs fetch Key B<br/>and verify"]
    C --> D["IdP signs with Key B<br/>on schedule"]
    D --> E["Monitor tokens/assertions<br/>and access"]
    E --> F["Remove Key A<br/>when eligible"]
~~~

**Do not apply a fixed universal interval everywhere:** account for token lifetimes, metadata caches, SAML/OIDC traits, service requirements, and security risk.

### 12.2. Emergency Key Rotation Due to Suspected Compromise

If a signing key is compromised, the standard "wait for all old tokens to expire" plan may be inappropriate. Follow **incident response**, assess impact, remove the compromised key at consuming parties, and apply supported revocation/access-blocking mechanisms.

Distinguish clearly:

- **Rotating signing key:** Impacts token/assertion signature validation.
- **Rotating TLS certificate:** Impacts HTTPS and endpoint verification, not necessarily federation signing keys.
- **Rotating assertion encryption key:** Impacts payload decryption.
- **Rotating client secret:** Impacts client authentication, not equivalent to rotating JWKS signing keys.

### 12.3. JWKS Cache and `kid`

A new ID token may carry a `kid` header for Key B. If the RP caches a JWKS holding only Key A, the RP cannot verify the token. Design sensible refresh/rollover logic; upon encountering an unknown key, attempt refresh strictly from the **trusted JWKS** within rate/cache bounds—never open a URL supplied inside the token.

**`kid` does not authenticate a key.** It is a hint for selecting a candidate; final verification still depends on the trusted JWKS source, allowed algorithms, and valid signature.

## 13. Expiration and Caching: How Dangerous Is Stale Data?

Metadata may be reloaded on a schedule, per published validity, or via administrative action. Depending on product and distribution:

- SAML metadata may include **`validUntil`** and **`cacheDuration`**; apply semantics properly per standard and policy. Expired metadata must be detected and handled, never trusted indefinitely.
- OIDC discovery/JWKS are typically fetched via HTTP(S) and may carry caching headers. Apps must honor policies and control refresh properly to avoid keeping old keys too long.
- In-memory or static metadata configs may persist after the source changed. Synchronization and post-change verification processes are required.
- If a metadata source is temporarily unavailable, fallback behavior must balance **availability** against **the risk of using stale config**; there is no rule to "keep trusting all keys forever."
- For security incident changes, **immediate key invalidation** may be needed, bypassing ordinary caches via proper controls.

A tracking table may include:

| Control Field | Meaning |
|---|---|
| `partnerId` / tenant | Partner and trust boundary |
| `sourceUri` / source type | Configured location where metadata is received |
| `entityID` / `issuer` | Identifier that must match |
| `lastVerifiedAt` | Most recent verification of source and contents |
| `lastRefreshedAt` | Most recent runtime refresh |
| `validUntil` / cache policy | Refresh deadline where applicable |
| `activeSigningKeyIds` | Public keys still accepted |
| `changeReference` | Approval for changes |
| `owner` | Person/team accountable for monitoring |

## 14. Common Incidents Caused by Wrong or Out-of-Sync Metadata

| Symptom | Possible Cause | What to Check |
|---|---|---|
| All SAML logins fail after IdP swaps cert | SP has not ingested new signing key | Metadata, KeyDescriptor, rollover schedule, and signatures |
| `Invalid issuer` | Actual issuer/entityID differs from config | Cross-check exact issuer, tenant, and source |
| `Audience mismatch` | Token/assertion intended for another app | Client ID / SP entityID and issuer configuration |
| `Invalid signature` | Old key, unsupported algorithm, or altered token | Trusted key source, rotation, actual signature |
| `Unknown kid` | JWKS cache lacks new signing key | Refresh from trusted `jwks_uri`, cache policy |
| SAML Response arrives at wrong endpoint | ACS/Binding mismatch | SP metadata and IdP configuration |
| OIDC redirect reports error | Redirect URI differs from registration | Client registration, callback, and reverse proxy |
| IdP login works yet app says user missing | SCIM/JIT provisioning or mapping error | Target account, `(iss, sub)` or NameID, and status |
| Login succeeds yet permission denied | RBAC/ABAC, groups, or attributes un-updated | Separate authorization, entitlements, and JML |
| Only one tenant fails | Tenant-specific metadata/issuer incorrect | Never default-trust all tenants on same host |
| TLS cert changed yet token error persists | TLS key and token signing key differ | Separate the two key lifecycles |
| Leaver user still calls APIs | Session/token or credentials unrevoked | Deprovisioning and effective access verification |

**Never resolve errors by disabling signature, issuer, or audience checks, or allowing arbitrary algorithms.** Doing so may superficially restore sign-in while shattering trust boundaries. Trace root causes across config, keys, endpoints, time, and session data.

## 15. Federation Metadata in the Joiner–Mover–Leaver Lifecycle

### 15.1. Joiner: Metadata Enables SSO, Not Automatic Account Provisioning

For instance, new employee Lan passes identity proofing, HR approves onboarding, and IAM creates an IdP account. The CRM app already has a federation relationship with the IdP via metadata. When Lan signs in, CRM validates the OIDC/SAML result from the exact issuer/entityID.

However, for Lan to use CRM, the system still requires:

1. CRM account created/linked via **SCIM/API** or permitted JIT provisioning.
2. Role permissions aligned with department, data scope, and policy.
3. Authentication outcome meeting MFA/conditional access requirements.
4. Joiner status and effective date permitting access.

**Having valid metadata does not mean Lan already holds a CRM account or valid roles.**

### 15.2. Mover: SSO Identifier May Stay the Same, Permissions Must Change

Lan transfers from Sales to Finance. IdP issuer, SAML/OIDC metadata, and subject ID generally **do not need to change** simply because a user switches departments. Yet app permissions must be recalculated per RBAC/ABAC, revoking ungrounded Sales rights and applying authentication/step-up rules suited to the new role.

Old tokens or sessions may carry pre-change role claims; token lifetimes, app caches, and permission update mechanisms must be evaluated.

### 15.3. Leaver: Metadata Continues Working for the Organization; Departing User's Account Must Be Revoked

When a contractor's agreement expires, never "delete IdP metadata" to revoke one user: doing so can break SSO for **the entire partner or many other users**.

Instead, the Leaver workflow must:

- Identify exact identity, engagement, applications, and target accounts.
- Disable/revoke access across IdP, SCIM/API, roles, and direct grants.
- Handle local sessions, refresh/access tokens, personal tokens, and API keys per system capability.
- Verify effective access has ceased at targets, record evidence, and track partial failures.

If an **entire partner's** federation relationship terminates, that is a separate trust governance event: inventory apps, revoke related user rights, and handle keys, endpoints, and contracts per approved process; do not conflate this with an individual Leaver.

### 15.4. Rejoiners and Changing IdPs

When an individual rejoins or a partner migrates to a new IdP, do not auto-merge two subjects solely from matching email. In OIDC, subjects are typically mapped by the **`(issuer, sub)` pair**; changing issuer may demand a **verified account linking/migration** workflow. In SAML, pay attention to NameID identifiers and corresponding mapping policies.

Changing issuer/entityID may also affect **trust configuration**, not merely swapping one URL in metadata.

## 16. Connecting MFA, RBAC/ABAC, and Identity Data in Assertions

### 16.1. Metadata Does Not Guarantee MFA

Metadata may state protocol capabilities, yet does not imply **every login** executed strong MFA. In some integrations, assertions/tokens carry method or assurance level claims (e.g., `acr`, `amr` in OIDC) if supported by the IdP, but the RP must **understand exact semantics, trust levels, and agreed policies**.

Never mark "MFA satisfied" solely because a user arrived from a trusted IdP. If a sensitive app demands step-up, validate actual authentication outcomes and appropriate freshness.

### 16.2. Claims/Attributes Do Not Automatically Build Authorization Policies

Suppose a SAML assertion or OIDC token carries `department=Finance`. The app must determine:

- Is the attribute source authoritative and trustworthy enough for this decision?
- Is the attribute value still fresh and tied to the right engagement?
- Were RBAC roles granted via an approved workflow or merely inferred from a claim?
- Does ABAC evaluate resource, action, site/project, and expiration?
- Is there a risk of trusting a self-asserted external email or group to grant overly broad internal rights?

**Metadata identifies the partner**, whereas **attribute mapping and authorization policies** must be designed separately, have owners, and be reconciled upon role changes.

### 16.3. Minimizing Sharing of Sensitive Attributes

Federation avoids sending user passwords to applications; however, do not respond by sending full HR records, national ID numbers, or biometrics inside assertions/tokens. Transmit only **necessary, permitted, and time-appropriate claims**, under logging and privacy controls.

## 17. Governing Federation with Contractors and Partners

A partner provides accounts for external specialists and wants them to sign into a project portal. The design needs at least two layers of accountability:

**Federation (trust) layer:**

- Which partner/tenant/issuer/entityID is trusted?
- Where does metadata originate, and how is it verified?
- Which keys/algorithms/endpoints are accepted?
- To what standard is the partner accountable for authenticating and protecting accounts?
- How are key changes, issuer changes, outages, and incidents communicated?

**Lifecycle & access (IAM) layer:**

- Who is the exact contractor, and which internal sponsor is accountable?
- Until what date is the contract/project valid?
- Which accounts/entitlements in the receiving system are permitted?
- Who reviews when the contractor changes duties or leaves the project?
- When the partner IdP is unresponsive, can the receiving system **block access directly at the app** per policy?

A valid login assertion from a partner IdP **must never automatically grant access to all resources**. The receiving organization needs an access and expiration control layer independent of the partner's login status.

## 18. Practical Exercise: Rotating the IdP Signing Key

**Context:** A company uses one IdP for multiple SAML and OIDC apps. The IAM team prepares to rotate the signing key on the IdP. After cutover, some OIDC apps report `unknown kid`, one SAML SP reports `signature validation failed`, while other apps continue signing in normally.

### 18.1. Analysis

- OIDC apps may be caching **stale JWKS** or receiving tokens with a new `kid` before fetching the new key.
- The SAML SP may not have loaded metadata containing the **new signing certificate**.
- One cannot conclude the IdP is broken simply because certain apps fail; each app has different caching/trust configs.
- Never fix this by disabling signatures or ignoring `kid`/issuer/audience.
- Check key publication, signing cutover timing, metadata/JWKS refresh status, and approved rollback options.

### 18.2. Remediation Path

1. Verify the key change was approved and the new key belongs to the trusted IdP.
2. Inspect SAML metadata/JWKS at official sources and cache status at each application.
3. Review trusted keys and allowed algorithms; never ingest keys from unverified sources.
4. Update apps missing the new key per procedure; re-verify signatures and live transactions.
5. Monitor errors and service impact; handle apps lacking multi-key overlap support with dedicated transition plans.
6. Remove the old key only after satisfying valid token/assertion lifetime, cache, and policy requirements.
7. Record evidence: what changed, which partner, timestamps, before/after keys, test results, and approver.

### 18.3. Completion Criteria

- In-scope apps validate results issued by the new key.
- No app silently bypasses issuer/audience/signature checks.
- Failing targets are resolved or tracked as exceptions with owners and deadlines.
- Old key retirement and post-change verification follow policy.

## 19. Scenario: Changing Issuer URL and Account Mapping

**Context:** An IdP migrates from `https://idp-old.example.test` to `https://idp-new.example.test`. Usernames/emails stay identical, yet `issuer` inside ID tokens changes. The app team proposes merely updating `jwks_uri` and continuing to map users by email.

**Why is this insufficient?**

- `issuer` is part of the **trust boundary**. Changing issuer requires the app to confirm the new entity identity and linking policies.
- The `(iss, sub)` pair identifies subjects in OIDC; matching email does not guarantee identical identity.
- Switching `jwks_uri` without checking issuer/endpoints can cause wrong keys and wrong tenants to be used.
- Users may hold existing accounts, roles, and sessions. Migration reconciliation is needed to avoid duplicates or granting rights to the wrong person.

**Better design:** Approved trust change process, verifying new metadata and keys; building a verified subject ID mapping, handling old sessions/tokens, testing roles and target systems, retaining evidence, and maintaining rollback plans. Never auto-trust a new issuer solely because it shares an enterprise display name.

## 20. Auditing and Monitoring Federation Metadata

A federation governance record should answer:

1. Which organizations, tenants, and apps trust the partner?
2. Which `entityID` or `issuer` is accepted; where is metadata sourced?
3. Who approved initial setup and subsequent key/endpoint changes?
4. Which signing keys/certificates/algorithms are currently accepted? Are old keys pending removal?
5. When was metadata fetched, verified, and applied to runtime?
6. Is there drift between source metadata and runtime configuration?
7. Are there signature, issuer, audience, redirect/ACS, or JWKS cache errors?
8. If a partner stops operating or ends a contract, do any accounts/sessions/rights remain?

### Operational Metrics

| Metric | Meaning | Watch Out For |
|---|---|---|
| **Metadata freshness** | Recency of verified configuration | Do not rely solely on successful fetch attempts |
| **Metadata validation failure** | Count of failed signature/source/issuer checks | Distinguish network/config errors from attack indicators |
| **Key rollover readiness** | Share of RPs/SPs ready to accept new keys | Config readback and auth testing matter |
| **Unknown kid/signature failures** | Key selection/verification incidents | Never weaken policies to "fix" |
| **Endpoint drift** | Runtime endpoints diverge from approved source | May stem from proxy, vendor, or misconfig changes |
| **Federation login success** | Successful sign-ins per partner/app | Not equivalent to app authorization |
| **Provisioning mismatch** | Authentication succeeds while target lacks account/role | Relates to SCIM/JIT and mapping |
| **Residual access after trust change** | Rights/sessions/accounts remaining after IdP change or end of relationship | Requires app reconciliation and JML |
| **Unowned federation connection** | Connections lacking an accountable owner | Risks stale metadata and expired certs |

Protect logs and reports: **never record private keys, client secrets, raw access tokens, passwords, or excessive personal data**. Record configuration change trails and verification outcomes with appropriate access controls.

## 21. Federation Metadata Design and Operations Checklist

- [ ] **Trust boundary:** Have partner, tenant, app, owner, and integration purpose been confirmed?
- [ ] **Identifier:** Is `entityID` (SAML) or `issuer` (OIDC) configured accurately rather than inferred from similar domains?
- [ ] **Source:** Are metadata URL/file and delivery channel independently verified and approved?
- [ ] **Integrity:** Is signed metadata (if applicable) verified with a pre-trusted key, without self-validating source?
- [ ] **Endpoints:** Are SSO/ACS and authorization/token/redirect endpoints registered accurately and bounded?
- [ ] **Keys:** Are signing/encryption/TLS keys separated; are private keys and secrets excluded from publication?
- [ ] **Algorithms:** Is there a policy allowlist, avoiding arbitrary `alg` trust and downgrades?
- [ ] **Protocol:** Are SAML assertions or OIDC ID tokens checked for signature, issuer/audience, time, and transaction correlation?
- [ ] **JWKS:** Are keys fetched exclusively from trusted OP, controlling `kid`, caching, refresh, and rollover?
- [ ] **Parsers:** Are XML/JSON parsed safely with size bounds and no XXE/SSRF?
- [ ] **Expiration:** Are there plans for `validUntil`, caching, key rollover, and emergencies?
- [ ] **Client/SP:** Are registration, audience, and callbacks configured separately; does discovery avoid auto-enabling new clients?
- [ ] **Subject mapping:** Are stable identifiers used rather than linking solely by email, especially across issuer changes?
- [ ] **MFA:** Are auth levels and step-up verified per policy rather than inferred from metadata?
- [ ] **Permissions:** Are RBAC/ABAC, SCIM/APIs, and sessions/tokens governed independently from trust metadata?
- [ ] **JML:** Do Joiners get right accounts; do Movers lose legacy rights; are Leavers blocked on necessary paths?
- [ ] **Partners/contractors:** Are sponsors, expirations, receiving-system permission checks, and partner-offboarding plans defined?
- [ ] **Service accounts:** Do federation/workload trusts have owners, audience/scope, and separate credential lifecycles?
- [ ] **Readback & audit:** Has live runtime been verified, logging source, versions, changes, errors, and owners?
- [ ] **Post-check:** Are alerts active for expiring certs, metadata drift, login failures, and residual access?

**Key takeaway:** **Federation metadata is a description of a trust relationship, not an access permit**. SAML metadata and OIDC discovery/JWKS help identify exact partners, endpoints, and public keys so systems can validate authentication outcomes. A secure IAM architecture must **verify metadata sources, bind issuer/entityID, validate signatures/tokens, manage rollovers, and monitor changes**, while operating **IdP/SSO, SCIM, RBAC/ABAC, service accounts, and Joiner–Mover–Leaver** to revoke the right permissions and eliminate residual access.
