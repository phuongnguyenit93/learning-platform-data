# Trust Relationships in Federation: Establishing and Governing Trust Across Identity Domains

An employee can use a corporate account to sign in to multiple SaaS applications without creating and managing separate passwords for each application. A partner can also sign in to a collaboration portal using an identity managed by the partner organization itself. This works thanks to **federation (identity federation)**: an application or identity domain accepts authentication information provided by a **trusted issuer**, after validating according to protocol and policy.

The foundation of federation is the **trust relationship**. This is not a vague statement that "two systems trust each other," but **a bounded technical and governance agreement**: who is permitted to issue information, for whom it is issued, what kind of information, which keys/metadata verify it, time limits, and what conditions render the information no longer acceptable.

This lesson belongs to the **Federation** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module examines identity lifecycle management under **Joiner–Mover–Leaver (JML)**: from verification, account creation, and access provisioning to review and revocation upon role changes or relationship termination. This lesson connects trust relationships with **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

After this lesson, learners can:

- Explain trust relationships in federation and distinguish **trusting an authentication source** from **authorizing resource access**.
- Identify IdP/SP roles in SAML and OpenID Provider/Relying Party roles in OpenID Connect.
- List parameters that must be verified to establish trust in **SAML 2.0** and **OIDC**.
- Analyze risks when trusting wrong issuers, audiences, signatures, endpoints, subject mappings, or attributes.
- Design workflows to create, modify, review, rotate keys, and terminate trust aligned with the JML lifecycle.
- Build audit evidence and verify effective access after trust revocation or Leaver events.

## 1. What Is a Trust Relationship?

In federation, one party trusts another **within a configured scope**, such as trusting that an enterprise IdP can authenticate employees and issue an assertion or ID token that an application is permitted to verify.

A trust relationship must typically answer clearly:

1. **Who is the trustor?** E.g., the SaaS application.
2. **Who is the trusted party?** E.g., the enterprise IdP.
3. **What proof is accepted?** A signed SAML assertion or a valid OIDC ID token.
4. **Who is the proof intended for?** Audience, client ID, entity ID, and endpoints must be properly bound.
5. **Which keys and metadata are valid?** List of public keys, signing certificates, allowed algorithms, and trusted configuration sources.
6. **Which identity is mapped?** Which issuer combined with subject identifier accurately represents the internal account?
7. **What is permitted after authentication?** Provisioning conditions, roles, attributes, account status, and access policies at the application.
8. **When does trust end?** Contract changes, compromise detection, tenant closure, key rotation, or integration termination.

**A trust relationship does not mean every claim from the issuer suffices to grant all permissions.** An application may accept that the user authenticated at the IdP yet still deny access if the person lacks a valid account, is not in an allowed group, is a Leaver, or fails security requirements.

### 1.1. Trust Is Bounded and Not Automatically Transitive

Suppose application A trusts IdP B; IdP B in turn uses authentication from IdP C. One cannot automatically assume A directly trusts every assertion from C. A must verify **proof provided by its configured issuer** and understand claims regarding source, authentication method, or assurance level per the agreed contract.

In multi-tiered or brokered models, an intermediary system may be responsible for issuing new tokens and mapping identities. Clear responsibility boundaries are needed; **trust does not propagate infinitely across a chain of systems**.

## 2. How Does Federation Differ from SSO, Provisioning, and Authorization?

These concepts are related but do not replace one another:

| Concept | Primary Purpose | Typical Question |
| --- | --- | --- |
| **Federation** | Accept authentication information or identity attributes from another trusted domain. | Which IdPs can the application trust, and under what conditions? |
| **SSO – Single Sign-On** | Allow users to access multiple applications without re-authenticating at each application, per session design. | Does the user have to enter separate credentials for each app? |
| **Authentication** | Verify control over a claimed identity. | Who was authenticated, and by what method? |
| **Provisioning / SCIM** | Create, link, update, and deactivate accounts and groups. | Does the account at the target app exist and have the right status? |
| **Authorization – RBAC/ABAC** | Decide allowed actions and resources. | Which data can this identity view or modify? |
| **Identity lifecycle – JML** | Govern joiner, role-change, and departure events. | When the work relationship changes, how must accounts and permissions change? |

For example, an app using SAML SSO may trust an IdP yet **not automatically receive employee termination events** if it only re-checks when the user accesses it. SCIM or a dedicated deprovision API can help the app receive account changes before the next login. Conversely, SCIM creating an account does not establish SAML/OIDC trust or prove the user has authenticated.

## 3. Parties Involved in a Trust Relationship

### 3.1. In SAML 2.0

- **Identity Provider (IdP):** authenticates subjects and issues SAML assertions about authentication events/attributes.
- **Service Provider (SP):** application requiring login that receives and validates SAML responses/assertions.
- **SAML metadata:** describes entity ID, endpoints, keys/certificates, and protocol capabilities so parties can configure trust.
- **Assertion Consumer Service (ACS):** SP endpoint receiving SAML responses.

An SP must know clearly **which IdP is accepted**, whether the response is meant for the exact SP and ACS, whether the signature is valid, and whether time limits and request bindings match.

### 3.2. In OpenID Connect (OIDC)

- **OpenID Provider (OP):** system that authenticates and issues ID tokens; usually an IdP.
- **Relying Party (RP):** application consuming OIDC authentication information.
- **Issuer:** unique identifier for the OP in the federation context; the RP must configure allowed issuers.
- **Discovery document and JWKS:** metadata and public key set used for configuration and signature verification, **trusted only after the issuer source has been configured/evaluated**.
- **Client ID, redirect URI, and audience:** bind a login session to the exact receiving application.

OIDC is built on OAuth 2.0 but aims to authenticate user identity. **An ID token used for authentication at an RP must not be treated as an access token to call APIs**; APIs must validate access tokens per the resource server's requirements, issuer, audience, scope, and dedicated policies.

### 3.3. Relationship Owners Outside the Protocol

Beyond IdP/SP or OP/RP, the enterprise needs a **technical owner**, a **business owner**, a partner management unit, and parties responsible for contracts/security. An integration that still runs at the protocol level but **no longer has a valid owner** is a trust relationship requiring review, not default continuation.

## 4. A Federated SSO Login Flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant RP as SaaS / RP or SP
    participant IDP as IdP / OP
    participant IAM as IAM / policy / directory
    U->>RP: Request application access
    RP->>IDP: Request login per configured trust
    IDP->>IAM: Check identity, status, MFA, and policy
    IAM-->>IDP: Authentication/policy result
    IDP-->>RP: SAML response or OIDC flow/result
    RP->>RP: Check issuer, signature, audience, expiration, and request binding
    RP->>RP: Map account, check entitlements and app permissions
    RP-->>U: Create application session or deny
~~~

The diagram depicts general logic, **not every actual HTTP message**. In OIDC Authorization Code Flow, the RP receives an authorization code via the browser and exchanges the code at the token endpoint, typically using PKCE; the ID token is not necessarily sent directly from the OP to the RP over the same browser path as a SAML response.

**Decision point:** at the verification step, the application should not merely ask "is the signature valid?" but must also check that **the token was issued by the exact trusted issuer, intended for the exact application, unexpired, and bound to a valid login request**.

## 5. Establishing Trust in SAML: What Must Be Checked?

### 5.1. Core Parameters

| Parameter | Role in Trust | Common Pitfalls |
| --- | --- | --- |
| **IdP Entity ID / Issuer** | Identifies the exact issuing IdP. | Accepting assertions from another issuer due to shared domains or overly broad config. |
| **SP Entity ID / Audience** | Binds the assertion to a specific SP. | Assertion issued for App A accepted by App B. |
| **ACS URL / Recipient / Destination** | Verifies the response delivery target. | Loose endpoint configuration or allowing unapproved redirects. |
| **IdP signing certificate/key** | Verifies signatures against the trusted key set. | Skipping signature verification or accepting keys from uncontrolled sources. |
| **Signature requirements** | Specifies which parts of response/assertion must be signed. | Checking signature on a part different from the element consumed, leading to signature wrapping risks. |
| **Conditions / NotBefore / NotOnOrAfter** | Bounds the assertion's validity window. | Accepting old assertions, omitting time checks, or overly wide clock skew. |
| **InResponseTo / request correlation** | Links the response to an SP-issued request when required by the flow. | Accepting responses unrelated to any valid login session. |
| **SubjectConfirmationData** | Binds subject, recipient, expiration, and bearer confirmation parameters. | Reading NameID while ignoring subject confirmation conditions. |
| **NameID and attributes** | Cross-domain user linking. | Using email as the unique key or mapping to another account. |
| **Allowed bindings / endpoints** | Accepts only valid transport bindings and endpoints. | Exposing unnecessary endpoints or changing config without approval. |

Conceptual configuration example (not full standard SAML metadata):

~~~yaml
federationType: SAML2
spEntityId: "https://portal.example.test/saml/sp"
idpEntityId: "https://login.partner.example.test/saml/idp"
acsUrl: "https://portal.example.test/saml/acs"
requireSignedAssertions: true
validateAudience: true
validateRecipientAndDestination: true
enforceAssertionTimeConditions: true
allowedSigningKeysRef: "trust-store://partner-idp/signing-keys"
accountMapping: "issuer-plus-persistent-subject"
~~~

The values above are **illustrative configuration**, containing no real keys/certificates and not replacing specific requirements of a SAML library or provider. Security depends on how the library actually validates assertions/responses, metadata integrity, algorithms, and evaluated protocols.

### 5.2. Signing Certificates and Encryption Certificates

**Signatures** help the SP verify data authenticity and integrity against a trusted public key. **Assertion encryption** can protect contents from anyone without the decryption private key, when deployment requires it. The two functions are distinct:

- Encryption does not replace signature, issuer, audience, or time checks.
- A valid signature does not guarantee assertion confidentiality in transit across intermediaries that can read the payload.
- Trusting a certificate does not always rely on public CAs: many SAML federations **pin signing keys/certificates via approved metadata or configuration**.
- When rotating keys, the SP must know which keys remain permitted and during which window, avoiding service outages or prolonging trust in compromised keys.

## 6. Establishing Trust in OIDC: Issuer, Client, and Token Validation

An RP must register with an OP and know the allowed endpoints, identifiers, keys, and policies. **OIDC Discovery** assists in reading metadata, but **does not mean every discovery URL is trustworthy**.

| Component | What to Confirm |
| --- | --- |
| **Issuer (`iss`)** | Exact match with the configured issuer and trusted OP context. |
| **Audience (`aud`)** | ID token intended for the exact RP/client; check `azp` when token context requires. |
| **Signature / `alg` / JWKS** | Use only allowed algorithms, keys fetched from the trusted issuer; do not arbitrarily trust `alg` or key URLs specified inside the token itself. |
| **`exp`, `iat`, and time conditions** | Token falls within valid window with appropriately bounded clock skew. |
| **`nonce` (when used/required)** | Binds ID token to the authentication request to mitigate replay/token substitution. |
| **`state`** | Binds authorization response to transaction session, preventing CSRF and flow mix-up. |
| **Authorization Code + PKCE** | Protects authorization code exchange, especially for public clients; recommended under modern OAuth/OIDC models. |
| **Redirect URI** | Registered URI list with strict matching; no arbitrary open redirects. |
| **`sub`** | Subject identifier scoped to issuer; may be public or pairwise depending on configuration. |
| **Authentication context / `acr`, `amr`** | Use only when published by the OP and the RP understands the assurance/method semantics. |

Conceptual application configuration example:

~~~json
{
  "protocol": "OIDC",
  "trustedIssuer": "https://idp.partner.example.test",
  "clientId": "workforce-portal-rp",
  "allowedRedirectUris": [
    "https://portal.example.test/oidc/callback"
  ],
  "responseType": "code",
  "requirePkce": true,
  "allowedIdTokenAlgorithms": ["RS256"],
  "jwksSource": "trusted-issuer-discovery",
  "subjectMapping": "iss-plus-sub",
  "authorizationPolicy": "local-role-and-account-state"
}
~~~

This is a **design example**, not a complete parameter set to deploy OIDC or a recommendation that all systems must use RS256. Algorithms, client authentication, token handling, and endpoints must follow current security standards and system capabilities.

### 6.1. Dangerous Token Validation Mistakes

1. **Checking signature only while ignoring issuer:** a valid token from an untrusted OP can be mistakenly accepted.
2. **Skipping audience check:** an ID token for App A gets accepted by App B.
3. **Trusting algorithm/key location from uncontrolled input:** can allow unapproved keys or verification bypasses.
4. **Skipping expiration and proper nonce/state checks:** increases replay or response-swapping risks.
5. **Using email to decide accounts:** email can change/be recycled, and the `email_verified` claim's meaning depends on the issuer.
6. **Using ID tokens as access tokens:** authentication tokens meant for an RP are presented to an API lacking matching audience/scope.
7. **Trusting privileged claims without a contract:** `admin=true` or `groups` from non-authoritative sources leads to privilege escalation.

Do not attempt to patch these errors by writing custom JWT/SAML validators without deep protocol knowledge. Use maintained libraries/SDKs, configure strict validation, and conduct appropriate security testing.

## 7. Establishing and Governing Trust via Metadata, Keys, and Endpoints

A trust relationship is not a configure-once-and-forget setting. Every trust must have an **owner, scope, version, approved changes, and termination plan**.

### 7.1. Trust Inventory

| Governance Field | Content |
| --- | --- |
| `trustId` | Unique ID for the trust relationship. |
| `protocol` | SAML2, OIDC, or another approved mechanism. |
| `trustedIssuer/entityId` | Identity domain permitted to issue. |
| `consumerId` | SP/RP/application receiving the proof. |
| `businessOwner`, `technicalOwner` | Person/team responsible for business and technical aspects. |
| `purpose`, `contractRef` | Connection purpose and basis for the external relationship. |
| `metadataSource`, `signingKeysRef` | Source of metadata and currently trusted keys/certificates. |
| `allowedEndpoints`, `allowedAlgorithms` | List of approved endpoints/algorithms. |
| `subjectMappingPolicy` | Rules linking cross-domain subjects to internal accounts. |
| `claimPolicy`, `accessPolicy` | Which attributes are accepted and what permissions may arise. |
| `reviewAt`, `expiresAt` (if any) | Review schedule or relationship termination date. |
| `state`, `lastVerifiedAt` | Trust state and most recent verification timestamp. |

Do not let **metadata URLs or JWKS URLs change arbitrarily** without control. Systems must know the metadata fetch location belongs to an approved issuer, use TLS and appropriate source authentication, monitor key/endpoint changes, and avoid feeding user-supplied URLs into sensitive metadata-fetching mechanisms.

### 7.2. Trust Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED: Integration request
    PROPOSED --> REVIEWED: Evaluate trusted party and scope
    REVIEWED --> ACTIVE: Approval + configuration + testing
    ACTIVE --> CHANGING: Key rotation / endpoint / claim policy change
    CHANGING --> ACTIVE: Testing and verification complete
    ACTIVE --> SUSPENDED: Incident / loss of authority / high risk
    SUSPENDED --> ACTIVE: Verification + recovery approval
    ACTIVE --> TERMINATED: Contract expiry / integration stopped
    SUSPENDED --> TERMINATED: Trust termination
    TERMINATED --> [*]
~~~

These states are an **illustrative internal model**. A product may support immediate trust disablement or only configuration deletion. Upon termination, the impact on **existing sessions, valid tokens, application accounts, and API credentials** must be clearly determined.

### 7.3. Safe Key Rotation

When an IdP/OP rotates signing keys:

1. An authoritative source notifies or provides the new metadata/JWKS via a trusted channel.
2. The receiving party fetches and verifies the key set/metadata per policy, without auto-accepting a new issuer.
3. Depending on protocol and provider capabilities, a controlled **overlap period for old and new keys** may be allowed to avoid login disruption.
4. Verify signatures from the new key and alert on unapproved keys.
5. After a valid transition window, remove the old key from the trusted list.
6. If a **key is compromised**, treat as a security incident: emergency revocation may be needed, invalidating related tokens/assertions and avoiding continued trust in the old key for compatibility.

**JWKS caches or metadata caches** can cause some RPs/SPs to keep using old keys. Refresh intervals, consistency across deployment regions, and emergency response capabilities during key compromise must be monitored; do not just fix configuration on one node.

## 8. Identity Mapping Across Trust Domains

Suppose Organization A has employee An, and an application at Organization B accepts IdP A. Application B must determine which internal account corresponds to **the exact person An**.

### 8.1. Stable Identifier Keys

A common OIDC linking approach relies on the **`iss` + `sub` pair**. In SAML, use a persistent NameID or an identifier agreed upon in the integration contract, combined with issuer/entity ID. Do not use **full name** or **email** as the sole key:

- Email can change due to name changes, domain changes, or rehires.
- An email address can be reassigned to another person over time.
- OIDC `sub` can be a **pairwise subject** differing across RPs, depending on provider config.
- SAML NameID can change depending on format, NameID policy, and how the IdP issues it.

Internal mapping example:

~~~json
{
  "trustId": "partner-a-to-portal-b",
  "externalIssuer": "https://idp.partner.example.test",
  "externalSubject": "opaque-user-id-0073",
  "localSubjectId": "external-person-2081",
  "localAccountId": "portal-user-891",
  "mappingStatus": "VERIFIED",
  "verifiedAt": "2026-11-20T09:30:00Z"
}
~~~

These identifiers are illustrative only; `externalSubject` need not reveal personal user details. If mapping is ambiguous or an issuer/subject change occurs, **do not auto-merge accounts by email**; use a verified and approved linking workflow.

### 8.2. Just-in-Time (JIT) Provisioning and SCIM

An application can create an account when a user **performs their first federated login (JIT)** or be pre-provisioned via **SCIM**. The two mechanisms have important differences:

| JIT Provisioning | SCIM / Lifecycle Provisioning |
| --- | --- |
| Creates/links account upon a valid login. | Can proactively create/update/deactivate accounts before the user signs in. |
| Convenient when user base varies or logs in infrequently. | Useful when needing to prepare permissions, manage groups, and offboard on time. |
| If relying solely on login, the app struggles to learn about Leaver **before the next login**. | Can send `active=false` and update attributes/groups per provider capabilities. |
| Risk of creating wrong accounts if claim mapping is loose. | Risk of duplicates if `externalId`, `id`, and internal IDs are not reconciled properly. |

**SCIM trust is an account provisioning integration relationship**, with its own credentials, endpoints, permissions, and owner; it does not establish or replace SAML/OIDC authentication trust. Conversely, login trust may be terminated while application accounts remain active if deprovisioning is not performed.

## 9. Trust Relationships and Authorization: Do Not Over-Trust Claims

An IdP may issue claims about department, job title, group, or authentication level. **The receiving party must decide which claims to use, with what meaning and authority.**

### 9.1. RBAC

With **Role-Based Access Control (RBAC)**, an application can map agreed-upon group or role claims to internal roles:

~~~text
External IdP assertion:
  issuer = trusted partner IdP
  subject = stable subject ID
  group = partner-readers
           |
           v
Approved local policy mapping
           |
           v
Application grants role: portal-read-only
~~~

Do not allow a partner IdP to self-assert `admin=true` to gain administrative rights unless **privileged governance policy** and an authority contract explicitly confirm it. Use an **allowlist** of meaningful values, version policies, and deny unagreed claims by default.

### 9.2. ABAC

With **Attribute-Based Access Control (ABAC)**, trusted attributes, resources, and context can be evaluated simultaneously:

~~~text
ALLOW if
    federationTrust.state == "ACTIVE"
    AND subject.localAccountState == "ACTIVE"
    AND subject.partnerAccessApproved == true
    AND request.action == "read"
    AND resource.partnerId == subject.partnerId
    AND resource.classification <= subject.approvedScope
~~~

This is **model pseudocode**. `partnerAccessApproved` must have a trusted approval source; it should not be inferred solely from a self-asserted claim or user email. For sensitive data authorization, attribute freshness must be controlled and stale cached or token claims handled.

### 9.3. Strong Authentication Is Not Enough to Grant Permissions

A partner signing in with passkey/MFA at their IdP may have authenticated securely, yet the receiving organization still needs to evaluate:

- Is the partnership or contract still valid?
- Is the subject approved by an internal sponsor/owner?
- Is the application account currently ACTIVE or locked?
- Are data scope, environment, and access expiration accurate?
- Are additional step-up, device conditions, or session restrictions required?

**Trusting identity ≠ trusting every authorization claim.** This distinction prevents outsourcing all access decisions beyond governance boundaries.

## 10. Trust Relationships Across Joiner–Mover–Leaver

### 10.1. Joiner: Establishing Access Based on Trusted Sources

When a new employee or partner joins:

1. An authoritative source confirms the person/relationship and effective start time.
2. IAM links a stable subject ID to the appropriate federation issuer/subject.
3. Determine whether the application needs an account pre-created via SCIM or created JIT at sign-in.
4. Grant only approved roles/entitlements with time bounds.
5. Verify the IdP enforces appropriate authentication methods, MFA, and required conditions.
6. Verify trust configuration prevents accounts from other issuers or other audiences from accessing.
7. Record source evidence, mapping, approvals, and actual account/permission outcomes.

### 10.2. Mover: Attributes and Permission Scopes Change

When an employee changes departments, managers, roles, or moves projects, **issuer/subject may remain the same** while permissions and attributes change. IAM must:

- Update attributes issued or used internally per authoritative sources.
- Recalculate RBAC/ABAC; revoke old permissions no longer appropriate.
- Synchronize SCIM/API and in-app groups if available.
- Check whether claims in old tokens/sessions may remain valid until expiration.
- Review exception permissions, admin accounts, delegations, and services managed by that person.

Changing managers should not be mistaken as requiring a new trust; conversely, residual permissions must not be ignored simply because SSO trust continues working normally.

### 10.3. Leaver: Revoking One Subject's Access Differs from Revoking Trust for an Entire IdP

When **one employee of a partner organization leaves**, it is normally necessary to **revoke access for that individual subject**, not delete trust between both organizations if others still need it.

| Change Scope | Appropriate Action | What to Verify |
| --- | --- | --- |
| **One person leaves partner** | Lock at source IdP; deactivate target app account/roles via SCIM/API or proactive workflow, revoke sessions/tokens. | App account can no longer access; no residual local permissions, PATs, or sessions remain. |
| **One person changes role** | Sync attributes, groups, and entitlements; clean up old permissions. | Actual permissions match new role without privilege accumulation. |
| **One app ends integration** | Disable/delete trust for that app; revoke client secrets, signing trust, tokens, permissions, and related accounts. | App no longer accepts assertions/tokens from the old integration. |
| **Entire partner relationship ends** | Revoke issuer/entity trust, provisioning APIs, partner accounts, permissions, credentials, and related sessions. | No unintended federation or API paths remain, with controlled retention of required data. |
| **Partner IdP compromised** | Apply trust isolation plan, lock/restrict access, rotate keys, and investigate suspect tokens/assertions. | RPs/SPs and caches enforce changes; record limits on still-valid tokens. |

**Disabling an IdP user does not automatically guarantee all applications cleared local sessions.** Likewise, deleting trust can prevent *new logins* but will not revoke already-issued **session cookies, access tokens, PATs, or API keys**. Each access path must be evaluated per system capabilities.

## 11. Inter-Organizational Trust: Two-Sided Responsibilities

In B2B federation, one party may manage passwords/MFA and personnel verification, while the other manages data, permissions, and usage conditions. Operational agreements must clearly define:

| Question | Responsible Party to Specify |
| --- | --- |
| Who verifies new users and maintains employment status? | Partner's HR source/IdP or approved model. |
| Who requires MFA and at what level? | Issuing IdP along with requirements the SP/RP can check/enforce. |
| Who is authorized to enable permissions in the target app? | Business owner and access policies at the receiving party. |
| Who notifies Leaver/Mover events and within what timeframe? | Bilateral JML workflow, not merely expecting "the partner will handle it." |
| Who handles IdP incidents, compromised keys, and bad tokens? | Technical/CSIRT contacts on both sides, emergency channels, and trust isolation authority. |
| Who rotates signing keys/certificates and checks metadata? | IdP/OP and SP/RP owners, along with change plans. |
| Who can view authentication logs or user data? | Authorization, legal basis, retention limits, and data protection requirements. |
| When the contract ends, who deletes/retains data and accounts? | App/data owners, IAM, and compliance per policy. |

Without an agreement on **Leaver notifications and target account handling**, a partner might lock a user in their IdP while the enterprise app keeps a local account active or accepts old tokens.

## 12. Common Trust Misconfigurations

| Misconfiguration | Potential Consequence | Defensive Control |
| --- | --- | --- |
| **Overly broad issuer trust** | Tokens/assertions from unlisted sources may be accepted. | Allowlist issuer/entity ID per trust and tenant. |
| **Skipping audience check** | Token meant for App A used at B. | Strict audience/client ID or SP entity ID validation. |
| **Skipping signature or checking wrong element** | Assertion/token forged or content swapped. | Standard libraries, validate exact structure/signature, test SAML signature wrapping where relevant. |
| **Trusting JWK/key URL supplied by token** | System fetches keys from attacker-controlled source. | Restrict keys to trusted issuer and controlled metadata. |
| **Skipping expiration/replay checks** | Old assertions or tokens reused outside policy. | Check exp, NotBefore, NotOnOrAfter, nonce, InResponseTo, state per protocol. |
| **Overly broad Redirect/ACS** | Login responses sent to wrong destination or flows mixed. | Approved endpoint list with strict matching. |
| **Mapping by email** | Accounts mismatched when email changes/is recycled. | Issuer + durable subject, verified mapping, and history. |
| **Trusting external `admin` claim** | Privilege escalation despite issuer lacking authority over internal rights. | Explicit role/claim mapping policy and privilege approvals. |
| **Not reviewing old keys** | Compromised or retired keys remain accepted. | Signing keys/JWKS lifecycle and compromise handling. |
| **Locking SSO only, ignoring sessions and SCIM** | Leaver retains accounts/permissions at target apps. | Multi-system deprovisioning, session/token revocation, reconciliation. |
| **Ownerless trust** | No one responsible when metadata changes, partner ends contract, or incidents occur. | Trust inventory, owners, reviews, and termination schedules. |
| **Using ID token instead of access token** | API accepts wrong token type and applies wrong audience/scope. | Separate validation by token type, RP, and resource server. |

**Secure trust configuration is not just an "Enable SSO" checkbox.** It is a verifiable set of constraints on identity, cryptography, endpoints, sessions, attributes, lifecycle, and accountability.

## 13. Practical Scenario: Partner Reassigns Staff, Yet App Still Accepts Old Session

**Context:** Enterprise B provides a project tracking portal for Partner A's employees. The portal uses OIDC SSO from IdP A, while project accounts and permissions are managed at B. Employee Mai at A transfers off the project on 01/12 and is no longer permitted to view project data at B.

| Hypothetical Timestamp | Evidence | Conclusion |
| --- | --- | --- |
| **30/11** | A notifies Mover; Mai's project access expires 01/12. | B has basis to schedule permission revocation. |
| **01/12 08:00** | A updates groups/roles; Mai remains an Employee at A. | No need to lock Mai's IdP since she is still employed. |
| **01/12 08:02** | B receives SCIM/API update or processes access deprovision request. | Change command issued; insufficient to conclude app enforced it. |
| **01/12 08:05** | Portal B still logs an active application session using old group claims. | Potential residual permissions or session. |
| **01/12 08:10** | B's owner disables project permissions and revokes related sessions; verified at API. | Evidence of control enforcement on the receiving side. |
| **01/12 08:15** | Reconcile accounts/roles at B and check login history. | Verify final state, determine potential exposure window. |

### Analysis

1. **OIDC trust with IdP A remains valid** for other partner employees and for Mai if she still has access to other apps.
2. **Mai's project relationship is what must be revoked**; Portal B's authorization policy must block Mai from viewing concluded project data.
3. **Group claims in old ID tokens/sessions** may not reflect instant HRIS changes. The application needs mechanisms to refresh current permissions, bound sessions, or revoke sessions where supported.
4. If B relies solely on old groups in long-lived tokens, a Mover can leave behind **privilege creep** even though federation still authenticates the right person.
5. Traceability is needed from A's HRIS event → partner policy → sync command → role change at B → API/session verification, with clear accountability between both organizations.

### What If the Entire Partner Ends Collaboration?

When the contract with A ends, B must not just revoke individual roles; it must inventory and terminate **trust with issuer A**, related clients/metadata/keys, SCIM provisioning paths, partner accounts and permissions, active sessions/tokens, alongside data required to be retained by contract/regulation. Business data that must be retained **is not a reason to keep the partner's SSO path active**.

## 14. Process for Changing or Terminating a Trust Relationship

A trust relationship change must be controlled like a critical security change:

1. **Initiation:** record change purpose, application/tenant scope, owner, business justification, and risk level.
2. **Assessment:** cross-check trust inventory, affected users/apps, credentials, endpoints, claims, permissions, and workload dependencies.
3. **Approval:** Security, Identity Governance, and application/partner owners approve per policy.
4. **Preparation:** verify metadata changes, certificates/JWKS, redirect/ACS, subject mappings, and safe rollback plans.
5. **Execution:** update each in-scope SP/RP and IdP/OP, coordinating parallel changes across multiple regions/tenants.
6. **Positive testing:** valid users from the right issuer can sign in and receive only policy-compliant permissions.
7. **Negative testing:** tokens/assertions with disallowed issuers, audiences, endpoints, keys, states, or expirations must be rejected; use authorized test environments and procedures.
8. **Session/token handling:** evaluate data held in issued sessions and tokens; revoke where supported and document remaining validity limits.
9. **Reconciliation:** target accounts/groups/roles and effective API permissions match desired state.
10. **Operational handover:** update inventory, integration docs, owners, incident runbooks, and review schedules.

### 14.1. Handling Trust-Loss Incidents

If IdP signing key compromise or issuer breach is suspected, prioritize **limiting the ability to accept forged proof**. Depending on risk, suspend federation, narrow accepted issuers/keys, require stepped-up authentication, revoke sessions/tokens, and inspect actions taken during the suspect window.

The process must clearly log **time of detection**, SPs/RPs that received changes, affected keys/metadata, and potentially live sessions/tokens. Do not mark an incident closed merely because a certificate was swapped on the IdP; receiving parties may still cache old keys or hold independent app sessions.

## 15. Tracing and Auditing Trust Relationships

Federation spans multiple domains, so logs from one side rarely suffice to reconstruct an entire event. **Issuers**, **consumers**, **authorization decisions**, and **application states** must be correlated.

### 15.1. Recommended Fields to Store

| Field / Evidence | Audit Value |
| --- | --- |
| **`trustId`, `protocol`, `configVersion`** | Identifies which trust was used and the configuration at event time. |
| **Issuer/entity ID and consumer ID** | Proves source and target were within approved scope. |
| **External subject and local subject mapping** | Traces the exact subject without relying on email. |
| **Event/correlation/request ID** | Links IdP, gateway, RP/SP, and authorization systems. |
| **Authentication outcome and policy version** | Distinguishes successful login, incomplete MFA, and rejections. |
| **Signing key ID / metadata version** | Identifies keys used for verification and trust changes. |
| **Audience / application ID** | Identifies which application the token/assertion was intended for. |
| **Account/entitlement state** | Related authorization and provisioning outcomes. |
| **Occurred/effective/verified at** | Distinguishes issuance time, business effective time, and target verification. |
| **Exception/owner/evidence reference** | Tracks incidents, out-of-sync systems, and handlers. |

**Do not log raw SAML assertions, ID/access tokens, authorization codes, private keys, client secrets, or session cookies in operational logs** merely for troubleshooting convenience. Event IDs, minimal claims, or non-sensitive metadata may be logged per policy. For cross-organizational identity data, control privacy permissions, retention periods, and access purposes.

### 15.2. Distinguishing "Authenticated" from "Authorized"

An IdP log can prove an authentication request was processed; **it does not prove** the application granted access or the user accessed data. To account for an operation, combine:

1. IdP/OP issued assertion or token under valid trust.
2. RP/SP validated protocol and mapped account.
3. Application evaluated status, RBAC/ABAC, and entitlements.
4. Resource/API recorded allowed or denied action.
5. On Mover/Leaver, access/session revocation outcomes verified within scope.

Absence of logs is also insufficient to conclude no activity occurred if one party lacks telemetry or experienced sync delays.

## 16. Metrics for Evaluating Trust Quality

| Metric | Suggested Measurement | Risk Detected |
| --- | --- | --- |
| **Share of trusts with valid owner and purpose** | Active trusts with owner, app, basis, and review cycle ÷ total trusts. | Relationships no longer governed. |
| **Share of trusts properly configured for checks** | Integrations meeting issuer, audience, signature, endpoint, and time validation ÷ inspected integrations. | Accepting out-of-scope proof. |
| **Share of federated accounts with stable mapping** | Accounts linked via trusted subject, not solely email ÷ linked accounts. | Identity mis-binding. |
| **Signing key/metadata update time** | From authoritative change until all in-scope SPs/RPs confirm. | Old keys trusted past due or service disruption. |
| **Revocation time on Leaver/Mover** | From effective timestamp until target permissions and accounts are verified accurate. | Residual access. |
| **Sessions/tokens remaining valid after trust termination** | Verified cases still usable within test scope. | Trust closed while access paths persist. |
| **Share of apps with JML reconciliation** | Federated apps checking actual accounts/entitlements ÷ total apps in scope. | SSO works while provisioning is wrong. |
| **Share of events with cross-domain audit trail** | Events linking source, app, decision, and result ÷ total in-scope events. | Insufficient investigative evidence. |
| **Count of overdue reviews or contractless trusts** | ACTIVE relationships whose owner/contract/review expired. | Retaining trust when no longer needed. |

Do not set one-size-fits-all thresholds for every organization. Metrics should be segmented by app sensitivity, partner type, tenant, protocol, and log coverage. Reporting "all trusts are secure" is only meaningful when testing methodology and scope are clearly disclosed.

## 17. Implementation and Operations Checklist

1. Have **trustor, trusted issuer, SP/RP, purpose, owner, and app/tenant scope** been defined?
2. Is there a clear distinction between **federation trust**, **SSO session**, **SCIM provisioning**, and **authorization**?
3. For SAML, are **issuer, entity ID, audience, ACS/recipient, signature, expiration, subject confirmation, and request binding** checked per protocol?
4. For OIDC, are **`iss`, `aud`, signature/JWKS, expiration, state/nonce, redirect URI, and PKCE** properly checked per flow used?
5. Are metadata, JWKS, signing certificates, and algorithms fetched from **trusted sources**, under change control, and rotated safely?
6. Is trust prevented from accepting issuers/tokens of other tenants, unauthorized privileged claims, and email-only account mappings?
7. Is **issuer + stable subject** or durable SAML identifier bound to the exact subject/account, handling name changes and rehires?
8. Are roles, groups, and ABAC claims from external sources **evaluated and mapped per internal policy** instead of granting default access?
9. Do **Joiners** get accounts for the right person at the right time; **Movers** have old permissions revoked; **Leavers** have sessions, tokens, local accounts, and API keys revoked within scope?
10. Are SCIM/API deprovision results verified at the application rather than relying solely on IdP login logs?
11. When a partner ends collaboration, is there a process to terminate trust and handle accounts, keys, sessions, entitlements, and lawfully retained data?
12. Are there runbooks for compromised signing keys, bad metadata, clock skew, token replay, and cross-organization federation incidents?
13. Can events be traced from JML events to issuer, RP/SP, mapping, authorization decisions, and target actions without logging raw tokens/assertions/secrets?
14. Are trust inventory, review cycles, technical/business owners, and orphan trust alerts operated regularly?

**Key takeaway:** **A trust relationship in Federation is conditional, scoped, and revocable trust between parties issuing and consuming identity proof.** An application must verify **the right issuer, right signature/key, right audience/endpoint, right time window, and right subject**, then apply **independent authorization** before granting access. Trust governance must accompany **Joiner–Mover–Leaver**, account synchronization via SCIM/API where appropriate, key rotation, session/token revocation, and target reconciliation. Only then does federation enable convenient SSO without introducing residual access or uncontrolled trust zones.
