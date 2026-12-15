# Identity Federation in Identity and Access Management (IAM)

## 1. What Is Identity Federation?

**Identity federation (cross-domain identity linking)** is a model that allows a system or organization to **accept authentication results and certain identity assertions from another identity provider** through an established trust relationship and agreed-upon protocols. Instead of requiring users to register a separate password for every application, an organization can use an **Identity Provider (IdP)** to perform authentication, while the application receives the result as a **Relying Party (RP)** in OpenID Connect or a **Service Provider (SP)** in SAML.

For example: an employee of Company A needs to access a project portal operated by Company B. Company B can allow that person to sign in through Company A's IdP. Upon successful sign-in, IdP A issues a cryptographically protected authentication result; Portal B verifies the result, links it to a guest identity approved by B, and independently decides project viewing permissions. **B trusts the authentication result within a defined scope, without granting A full access to B's data.**

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, federation connects identity systems across the **Joiner–Mover–Leaver (JML)** lifecycle: verifying and creating links for new joiners, adjusting attributes/permissions upon role changes, and terminating access upon departure or contract expiration. This model coordinates with **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and residual access controls**. Proper federation linking helps reduce password sprawl, but **does not automatically solve** account provisioning, entitlement governance, or deprovisioning.

**Lesson objectives:** understand the components and trust boundaries in identity federation; distinguish federation from SSO, OAuth, and provisioning; describe OIDC/SAML; know how to correlate subjects and validate tokens/assertions; organize JML for employees, partners, and workloads; and identify misconfigurations along with auditing controls.

## 2. Why Is Federation Needed?

When an organization has many applications, having each system maintain its own accounts and passwords can cause fragmented login experiences, multiple weak recovery paths, and difficulty enforcing MFA policies consistently. In B2B collaboration, forcing partner users to create separate passwords at each enterprise also increases support costs and the risk of password reuse.

Federation can provide:

- **Reuse of authentication at an appropriate IdP:** users sign in where the organization manages authenticators, MFA, and session conditions.
- **Reduction in application passwords stored:** RPs/SPs do not necessarily have to manage password verifiers for federated users.
- **Support for cross-organization collaboration:** the receiving party does not need to hold passwords for all partner employees.
- **Clear trust boundary governance:** accepting only issuers, clients, audiences, and attributes permitted by contract.
- **Alignment with operational workflows:** JML events, B2B onboarding, and access policies can be coordinated across parties.

However, **federation can expand the blast radius of a compromised IdP**. It also creates dependencies on external services, key/certificate management, metadata, and procedures for handling when an organization ends collaboration. Therefore, federation requires trust architecture, access governance, and lifecycle controls—not merely configuring a "Login with…" button.

## 3. Key Components and Terminology

| Concept | Role | Example |
| --- | --- | --- |
| **Identity Provider (IdP)** | Authenticates users and issues verifiable authentication results | Corporate IdP managing employees |
| **Relying Party (RP)** | Application consuming OIDC authentication results | Internal reporting portal signing in via OIDC |
| **Service Provider (SP)** | Application receiving SAML authentication assertions | SaaS receiving a SAML Response |
| **Identity subject** | The principal referred to by the authentication result | Employee, partner, or guest user |
| **Issuer** | Entity issuing tokens/assertions under trust configuration | Issuer URL in OIDC or SAML EntityID |
| **Audience / recipient** | Intended entity permitted to receive the result | RP's Client ID or SP EntityID |
| **Trust relationship** | Rules for accepting sources, keys, protocols, and data scope | B only trusts IdP A for an approved set of partners |
| **Claim / attribute** | Information asserted by the source about the subject or event | `sub`, email, name, authentication level |
| **Subject mapping** | Rule binding an external identifier to an internal record | `(issuer, sub)` → guest's `identityId` |
| **Federation metadata** | Configuration used to discover endpoints, keys, and parameters | OIDC discovery/JWKS or SAML metadata |
| **Federated session** | Related sign-in sessions or states across systems | IdP session and application-specific session |

In OIDC, an **RP** is often called a *client*. In SAML, the term **SP** is more common. Enterprise documentation sometimes uses "SP" or "application" generically, but technical verification must adhere to the specific protocol.

**Identity federation is different from identity proofing.** An IdP can assert that a user has successfully signed in without implying they underwent legal-document identity verification at the level required by the receiving organization. The RP must know the identity assurance agreement, MFA mechanism, attribute source, and actual trust level.

## 4. How Do Federation, SSO, OAuth, and Provisioning Differ?

| Mechanism | Question Solved | What It Does **Not** Solve Automatically |
| --- | --- | --- |
| **Federation** | Can authentication results/claims from another identity domain be trusted? | Does not automatically decide business permissions at the receiving party |
| **Single Sign-On (SSO)** | Can a user use a single sign-in experience across multiple applications? | Does not necessarily involve multiple organizations; does not manage all permissions |
| **OpenID Connect (OIDC)** | Which protocol does an application use to receive and verify information about the authentication event and subject? | Does not replace fine-grained authorization per resource |
| **OAuth 2.0** | By what mechanism can a client obtain delegated access to resources/APIs? | OAuth 2.0 itself is not a user identity authentication protocol |
| **SAML 2.0** | How do two parties exchange subject/authentication assertions via an XML protocol? | Does not manage application account lifecycles by default |
| **SCIM** | How are Users and Groups created/updated/deactivated at the target system? | Not a login protocol or MFA verification mechanism |
| **IGA/RBAC/ABAC** | Who has which permissions, under which policies and approvals? | Does not independently prove a password/token was properly authenticated |
| **Deprovisioning** | Which accounts/credentials must be blocked, revoked, or deactivated? | Not guaranteed merely because a federated login session ends |

**SSO and federation can go together, but they are not synonymous.** An organization using the same IdP for five internal applications already has SSO even without federating two independent organizational domains. Conversely, a federation relationship between two companies may apply to a single application.

**Federation and SCIM complement each other.** B may accept A authenticating employees, yet still need a guest record at B with `partnerId`, `sponsorId`, expiration date, and approved access permissions. B can pre-create that record via SCIM/API or via JIT if policy permits.

## 5. Trust Boundaries: Who Controls What?

Federation works because there are **deliberately configured boundaries of responsibility and trust**. Between Company A and Company B:

- A manages employee accounts, credentials, authentication policies, and workforce status within A's domain.
- B owns resources, access conditions, guest identities, authorization policies, and collaboration periods within B's domain.
- B only trusts **specific assertions** from A after verifying issuer, signature, recipient, validity period, and protocol conditions.
- A cannot unilaterally grant `finance-admin` privileges at B via a claim issued by A if B has not approved that mapping rule.
- When a user leaves A or the A–B collaboration ends, B still needs a **path to detect and revoke local permissions**, and cannot simply wait for the user to stop signing in.

```mermaid
flowchart LR
    U["Company A Employee"] --> A["Home IdP A<br/>Authentication + MFA"]
    A -->|Token/Assertion per trust| T["Federation trust boundary"]
    T --> B["RP/SP at Company B<br/>Verify result"]
    C["Sponsor / B2B Contract<br/>Party B"] --> I["Company B IAM / IGA"]
    I -->|Guest, roles, expiration| B
    B --> P["RBAC/ABAC Policy<br/>Company B Resources"]
    D["JML of Party A and B"] --> I
    P --> R["Applications / Data"]
```

**A properly signed token only proves it was signed with a key corresponding to a configured trusted issuer; it does not automatically prove every claim is business-valid for the RP.** The RP must specify *which claims* can be used, *which source* is authoritative, and *what permissions* are derived from them. If B only wants to know whether the user authenticated at A, B can use `issuer + subject` and look up permissions in its own store rather than trusting an `admins` group from the partner.

### Home Identity and Local Guest Identity

One person may simultaneously have:

1. **Home identity:** identity profile in IdP A.
2. **Federated subject identifier:** identifying key in the assertion/token A issues to B.
3. **Local guest identity:** record managed by IAM B, with a sponsor, policy, and expiration date.
4. **Application account:** technical representation in a specific system of B.

These objects can be linked together, but **are not a single record**. When B revokes the guest, A may still retain a valid employee account for working at A.

## 6. Federated Login Flow with OIDC

**OpenID Connect** provides an identity authentication layer on top of OAuth 2.0. For web applications and many modern client types, the **Authorization Code Flow** with appropriate protections (typically including **PKCE**) is a common implementation approach.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant RP as Application B / RP
    participant I as IdP A / OP
    participant G as IAM-IGA B
    U->>RP: Access resource requiring login
    RP->>RP: Generate state, nonce/PKCE per config
    RP-->>U: Redirect to authorization endpoint
    U->>I: Authenticate and complete MFA per policy
    I-->>U: Redirect back to RP with authorization code
    U->>RP: Send code and state
    RP->>RP: Verify state and initiating session
    RP->>I: Exchange code for tokens, using appropriate PKCE/client authentication
    I-->>RP: ID token and required tokens per flow
    RP->>RP: Verify signature, issuer, audience, expiration, nonce when used
    RP->>G: Map subject and look up valid guest/entitlement
    G-->>RP: Eligibility decision and scope
    RP-->>U: Create application session if conditions are met
```

An **OIDC ID token** is typically a JWT containing claims about the authentication and subject. Example **illustrative payload** (unsigned and not to be used directly as a real token):

```json
{
  "iss": "https://login.partner-a.example",
  "sub": "user-pairwise-19",
  "aud": "project-portal-b",
  "iat": 1795410000,
  "exp": 1795413600,
  "auth_time": 1795409900,
  "amr": ["hwk", "user"]
}
```

For a token received from the IdP, the RP must validate according to the protocol profile and registered configuration: **signature and allowed algorithms, exact issuer, audience/client ID, expiration, issuance time when relevant, nonce if applicable, and other flow conditions**. When needing to ensure MFA or authentication freshness, `acr`, `amr`, and `auth_time` can be evaluated **under agreement with the IdP**; do not assume all `amr` values across providers have identical meanings.

### Why Do state, nonce, and PKCE Matter?

- **`state`** binds the response to the initiating session's request and helps prevent CSRF/mix-up when properly implemented.
- **`nonce`** binds the ID token to the authentication transaction in flows that require/use it; the RP must match it accurately.
- **PKCE** binds the authorization code to the initiating client via the code verifier, helping mitigate code interception and unauthorized use.
- **Redirect URI** must be strictly registered and validated; an uncontrolled redirect can leak codes or tokens.
- **Token endpoint and JWKS** must come from trusted configuration/metadata, not arbitrarily taken from client-supplied parameters.

An **access token** issued for API A should not be treated as a user's ID token at B; access tokens have their own purpose, audience, and validation rules. Nor does an ID token replace authorization policies for all of B's APIs.

## 7. Federated Flow with SAML 2.0

**Security Assertion Markup Language (SAML) 2.0** is commonly used for enterprise SSO. In the standard model, the **SP** requests the IdP to authenticate the user, the IdP sends a **SAML Response containing an Assertion** to the registered **Assertion Consumer Service (ACS)**, and the SP creates an application session after checking trust conditions.

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant SP as Service Provider B
    participant I as Identity Provider A
    U->>SP: Access request
    SP-->>U: SAML AuthnRequest via redirect
    U->>I: Access IdP with AuthnRequest
    I->>I: Authenticate user and apply policy
    I-->>U: Return SAML Response via browser
    U->>SP: POST Response to ACS
    SP->>SP: Verify signature, issuer, audience, recipient, and conditions
    SP->>SP: Verify InResponseTo, time window, replay, NameID
    SP-->>U: Application session if local access is valid
```

Key items in SAML verification:

- **Digital signature and signature placement:** verify the content actually being processed, rather than just finding a valid signature anywhere in the XML. Protect against **XML signature wrapping**.
- **Issuer and metadata:** accept only the IdP EntityID and certificates/keys trusted for this relationship.
- **Audience, Recipient, Destination:** the assertion/response must target the exact SP, endpoint, and intended recipient.
- **Conditions and time:** check `NotBefore`, `NotOnOrAfter`, and allowed clock skew.
- **`InResponseTo`:** for SP-initiated flows, bind the response to the matching request; handle IdP-initiated flows, if enabled, under a dedicated policy.
- **Replay prevention:** prevent the same assertion from being reused to create multiple sessions outside permitted conditions.
- **NameID/attributes:** match the subject accurately; distinguish NameID types with different stability properties.

**A valid SAML assertion does not mean all application permissions are granted.** After authentication, B must still look up the guest identity, contract, roles, and resource policies before establishing a session or performing sensitive actions.

## 8. OIDC vs. SAML: When Is Each Appropriate?

| Criterion | OIDC | SAML 2.0 |
| --- | --- | --- |
| Information representation | Typically JSON/JWT and HTTP endpoints | XML assertion/response and HTTP bindings |
| Typical roles | OP/IdP and RP/client | IdP and SP |
| Common footprint | Modern web/mobile/API applications | Enterprise apps and SaaS supporting SAML SSO |
| Trust mechanisms | Issuer, discovery/JWKS, keys, client/audience, token validation | EntityID, metadata, certificates, XML signatures, and assertion conditions |
| Subject linking | `iss` + `sub` scoped to issuer/sector | NameID or agreed-upon stable attribute |
| MFA and context | `acr`, `amr`, `auth_time` if contracted | AuthnContext and related attributes per agreement |
| Common failure points | Redirect, state/nonce, PKCE, token mix-up, audience, claim trust | XML signature wrapping, replay, recipient/audience, changing NameID |
| Provisioning | **Not** a SCIM mechanism | **Not** a SCIM mechanism |

One cannot conclude that one protocol is "always more secure" simply because its format is newer. **Security depends on the protocol profile, libraries, configuration, key management, claim handling, and permission lifecycle.** If an application has solid OIDC support and a fitting architecture, OIDC is a common choice; when integrating a SaaS that only supports SAML, SAML can still be operated securely with proper validation.

## 9. Identity Linking: Avoiding Misidentification and Duplicate Accounts

This is the most critical part of identity federation for the IAM lifecycle. A properly signed token can still be linked to the **wrong internal account**, causing user A to receive user B's permissions.

### Do Not Use Email as a Default Global Key

Email addresses can change with name or company changes, can be recycled after someone leaves, and may not be verified to the level the receiving organization requires. With an external IdP, the `email` field might even be self-asserted or lack specific guarantees without a trust contract.

A more suitable key for OIDC:

```text
federatedSubjectKey = (trustedIssuer, subjectWithinIssuer)
localIdentityId     = "guest-id-7821"
applicationAccount  = "portal-user-204"
```

**`sub` is meaningful within the scope of the issuer and client/sector agreement.** Some IdPs issue *pairwise* subjects, so the same person may have different `sub` values for different clients/sectors. When correlating links across multiple applications, appropriate policies and correlation evidence are needed; do not assume two tokens with the same email always refer to the same person.

With SAML, NameID can be `persistent`, `transient`, or another configured format. **A transient NameID is not a long-term key** for account linking; the enterprise needs an agreed-upon attribute or reliable mapping mechanism, potentially combined with SCIM/IGA sources.

### Example Mapping Table

| Attribute | Illustrative Value | Meaning |
| --- | --- | --- |
| `homeIssuer` | `https://login.partner-a.example` | IdP accepted by B |
| `homeSubject` | `user-pairwise-19` | Subject per issuer/client contract |
| `localIdentityId` | `guest-id-7821` | Internal key used by B for lifecycle management |
| `sponsorId` | `employee-id-518` | Sponsor from B |
| `partnerId` | `partner-a` | Partner organization scope |
| `accessExpiresAt` | `2027-01-31T00:00:00Z` | Access expiration approved by B |
| `applicationAccountRef` | `portal-user-204` | Account in the target application |

This is an **illustrative business schema**, not a mandatory SCIM or OIDC standard. Real systems must retain mapping history and control who can modify it, especially when a partner changes IdP, undergoes organizational mergers, changes domains, or has rehires.

### When Is Manual Review Needed?

- Two old guest identities appear to match the same email/attributes.
- An IdP changes issuer or adopts a new subject namespace after a tenant migration.
- A user loses their home account and is issued a new home account.
- There is a request to merge a partner identity with an employee identity.
- A target account already exists without proof of the rightful subject.

Do not automatically merge accounts or transfer permissions solely from matching name/email claims. B must have a confirmation workflow executed by an authoritative owner and recorded in audit logs.

## 10. Claims and Attribute Sources: Trust Conditionally, Never Blindly

A token/assertion may contain `name`, `email`, `groups`, `department`, `tenant`, `roles`, and other attributes. **A valid signature proves the issuing source**, but does not guarantee the source IdP has authority to dictate all those attributes in the receiving domain.

| Attribute | Potentially Authoritative Source | Safe Usage |
| --- | --- | --- |
| `iss`, `sub` | Token-issuing IdP per contract | Identify and link subject within proper scope |
| `auth_time`, `acr`, `amr` | Authenticating IdP | Evaluate authentication level/freshness if meanings are defined |
| Full name, email | IdP or linked profile; verification depends on context | Controlled display/contact; do not default as key or permission |
| Employee A's `employmentStatus` | A's HRIS/IdP per contract | A signal; B must still check B's own sponsor/contract |
| `partnerId` in B's domain | B's contract registry/IGA | Do not trust external self-asserted values to bypass tenant isolation |
| Party A groups/roles | A's IdP or IGA | Map only groups permitted by B; do not inherit `admins` automatically |
| Resource B entitlement | B's IGA, application/data owner | B makes final decision per RBAC/ABAC and resource scope |
| Account status at B | B's IAM/application | Must block if guest expired even if A still allows login |

**Prevent privilege escalation through claim mapping.** For example, IdP A issues `groups=["admins"]`. If B automatically turns any `admins` value into `tenant-admin` at B, A could indirectly grant elevated privileges in a system it does not govern. A mapping catalog with owners, approvals, issuer/client restrictions, and additional conditions is required.

### Role of RBAC and ABAC

- **RBAC** maps approved guests/employees to B's business roles and permission groups. Certain trusted claims can be used as *inputs*, without turning them into the sole decision.
- **ABAC** evaluates attributes such as `partnerId`, `contractActive`, data classification, session context, and purpose. Critical attributes must come from B's authoritative sources.
- **SoD (Segregation of Duties)** checks for conflicting roles, especially administrative or transaction-approval privileges. Federation does not exempt internal approvals.

An application may accept A's authentication result yet **deny access** if guest B has expired or the resource belongs to another partner.

## 11. Federation Combined with Account Provisioning: SCIM and JIT

Federated login does not necessarily create user profiles and entitlements in an application. Two common models:

### 11.1 Pre-provisioning via SCIM/API

Before a user signs in, the receiving party's IGA/IAM or a trusted provisioning source creates the guest/account and approved groups/roles in the application. **SCIM** can manage `User`, `Group`, `active`, and other attributes depending on support level; custom APIs can handle granular entitlements.

The advantage is that the receiving party can enforce sponsor, contract, scope, and approval checks **before the first sign-in**, while maintaining proactive disable/revocation control. However, `externalId` mapping, provider-assigned User IDs, duplicate errors, email changes, and reconciliation must be managed to prevent orphan accounts.

### 11.2 Just-in-time (JIT) Provisioning

Some applications create or link an account upon receiving a valid token/assertion for the first time. **JIT does not mean "anyone signing in from a trusted IdP gets an account and permissions."** Proper rules should check *eligibility*, partner organization, invitation or sponsor, effective dates, subject link stability, and least privilege.

A secure JIT flow:

1. Validate the token/assertion for protocol, issuer, and audience.
2. Link the subject to an existing local identity via the agreed-upon key.
3. If no mapping exists, verify invitation/registration, sponsor, and contract.
4. Create a local identity/account with restricted status per policy, granting no default privileges.
5. Apply RBAC/ABAC and session conditions; record audit, expiration, and reconciliation.
6. Reject or route to review if information is insufficient or conflicting.

**A login result does not replace deprovisioning.** If an application only creates accounts via JIT and lacks SCIM/revocation connectors, the receiving party needs a separate mechanism to disable/delete permissions when the contract expires, rather than treating "no new logins" as a secure state.

## 12. Joiner–Mover–Leaver Lifecycle in Federation

Federation can **reduce the number of places where passwords must be managed**, but **increases the need to coordinate changes** between the home IdP and receiving resources. Each side must define sources of truth and event response timelines.

| Event | Source Party Responsibility (Home IdP/Partner) | Receiving Party Responsibility (RP/SP/Resource Owner) |
| --- | --- | --- |
| **Joiner** | Verify subject, establish account, MFA, stable identifier | Confirm invitation, sponsor, partner relationship, guest, expiration, and internal permissions |
| **Mover** | Update role, unit, or authentication conditions per authoritative source | Recalculate RBAC/ABAC permissions, scope, SoD; handle old sessions/claims |
| **Leaver** | Disable home account and handle credentials/sessions per policy | Block guest, revoke accounts/permissions/sessions at B even if A has not completed |
| **Contract expiration** | Home identity may remain unchanged | B independently revokes guest and access because the relationship with B ended |
| **IdP/tenant change** | Change issuer/configuration and notify migration plan | Evaluate trust, mapping, verify identity, bound transition window |
| **IdP/key incident** | Revoke/rotate keys and handle incident | Restrict trust, block suspect tokens, assess local sessions and permissions |

### Joiner: Approve Access Before Linking

For example, Partner A assigns a specialist to Project B. A authenticates that person; B must have an internal sponsor, business justification, contract term, and approved permissions. B then creates the guest identity and subject mapping. If B merely trusts A's email domain or the first incoming token, B could inadvertently onboard someone without a valid contract.

### Mover: New Claims Are Insufficient If Old Permissions Remain

An employee of A rotates off the project operated by B. A might update `department` or `groups`, but B's application might still retain directly assigned legacy groups or previously issued tokens/sessions. B must **determine desired permissions**, revoke permissions no longer needed, handle sessions, and verify actual state.

A role transition to privileged access may require a **higher level of authentication assurance**, but B should not assume `amr` or `AuthnContext` across all IdPs are equivalent. An assurance-level contract and step-up/device conditions are needed where appropriate.

### Leaver: Do Not Wait for Home IdP to Lock Guest

Specialist A leaves the company, while B still holds a guest account. If A locks the account, that person cannot initiate new logins from A; however, B may still have **its own application sessions**, **API tokens**, shared permissions, or local accounts. B must revoke within its system capabilities. Conversely, when the A–B contract ends while the specialist still works at A, B must independently block the guest based on B's contract source.

**Do not equate a Leaver at A with a Leaver at B.** The two sides have different business bases and effective timestamps. Agreed notification/contract workflows and fail-safe conditions are required.

## 13. Sessions, Logout, and Residual Windows After Revocation

A federation link typically creates multiple independent states:

1. Login session at the **home IdP**.
2. ID token/SAML assertion used during authentication.
3. **RP/SP** session or cookie created after accepting login.
4. Access token, refresh token, or related application/API credentials.

**Ending the IdP session does not necessarily end the application session.** If B has created a local session cookie and does not receive or process a logout signal, the user can continue using B until the session expires or is blocked at the authorization layer. With self-contained JWTs, a resource server that only checks signature and `exp` may still accept the token until expiration unless introspection/revocation or current-state checks exist.

Controls to consider based on risk:

- Appropriate token and session lifetimes, idle timeouts, and absolute timeouts for sensitive applications.
- Session/token revocation where supported, and policies checking current identity/entitlement status at the resource.
- Logout coordinated according to protocol and product capabilities, without promising one action cancels all sessions across every system.
- Requiring reauthentication or step-up for sensitive tasks if authentication credentials are too old.
- Bounding attribute and group caches; updating authorization on Mover or Leaver.
- Contingency plans when the home IdP is unavailable: avoid opening administrative access just to "bypass" an outage.

### Deprovisioning Is Not Logout

A user can log out of an application while retaining entitlements and a guest account; conversely, a disabled account may still have an unexpired access token. **Deprovisioning** must include deciding and enforcing access blocks at the IdP/application/resource server, reconciling remaining access paths, and handling exceptions under control.

## 14. Managing Trust, Metadata, and Key/Certificate Lifecycles

A federation link is a security configuration that must be **registered, reviewed, rotated, and revocable**. A trust relationship left unattended for years may accept an IdP or key that is no longer permitted.

**Typical configuration components:**

| Item | OIDC | SAML 2.0 |
| --- | --- | --- |
| Issuer identity | Exact Issuer URL | Approved IdP EntityID |
| Metadata | Discovery document published by trusted issuer | IdP/SP SAML metadata |
| Verification keys | JWKS and rotation/trust rules | Signing key certificates in trusted metadata |
| Recipients | Client ID/audience, redirect URI | SP EntityID/audience, ACS endpoint |
| Endpoints | Authorization/token/JWKS/userinfo if used | SSO endpoint, ACS, logout if configured |
| Claims | `sub`, `acr`, `amr`, permitted groups | NameID, AuthnContext, permitted attributes |
| Failure mode | Reject invalid tokens/unlisted issuers | Reject responses with bad signature/destination/conditions |

**Rotation must be planned.** With OIDC, the IdP can publish the new signing key in JWKS prior to use; the RP must refresh the key set from the proper source and support a reasonable transition window. With SAML, parties must update and verify metadata/certificates ahead of the signing switch. **Never disable signature verification or accept any certificate just to "keep SSO running."**

A sound trust governance process:

1. Register purpose, partner organization, relationship owner, and responsible systems.
2. Verify issuer/entity ID and metadata via a trusted channel, not from arbitrary input.
3. Specify client/SP, redirect/ACS endpoints, keys, scopes/claims, and assurance level.
4. Test login, rejection of forged tokens, wrong-audience tokens, expired tokens, and ambiguous mappings.
5. Record configuration version, approver, review date, and rotation plan.
6. Monitor authentication errors, signature failures, metadata changes, and anomalous accounts.
7. When collaboration ends, disable trust, guest accounts, and related sessions/permissions in a safe order.

**Do not auto-discover an issuer and trust any metadata provided by a user-supplied `issuerUrl` parameter.** That behavior can lead to trusting the wrong domain, fetching unsafe URLs, or accepting attacker-controlled keys. Issuer lists and metadata must be governed.

## 15. Federation for Workloads and Service Accounts

Federation concepts do not apply solely to interactive user logins. In **workload identity federation**, a service or pipeline can use identity proof issued by one platform to obtain access in another system **without storing long-lived destination keys**.

For example, a CI/CD job from platform A receives a signed OIDC token, then uses a token exchange mechanism or a trust policy at cloud B to obtain short-lived credentials. Destination B must verify the **issuer, audience, subject, and workload-binding claims** before granting access.

```mermaid
sequenceDiagram
    autonumber
    participant W as CI/CD workload
    participant I as Workload issuer A
    participant T as Security token service B
    participant R as Cloud resource B
    W->>I: Request workload identity token for job
    I-->>W: Signed token with bound audience and subject
    W->>T: Present token per federation trust
    T->>T: Verify issuer, signature, audience, and trust conditions
    T-->>W: Short-lived credentials with permitted scope
    W->>R: Call API using B's credentials
    R->>R: Verify credentials and authorization
```

**Trust must be scoped to specific workloads**, rather than simply trusting "any token issued by platform A." It may be necessary to constrain repo, branch, environment, namespace, Kubernetes service account, project, workflow, or audience depending on the technology; which values are trustworthy depends on how the issuer actually mints and verifies them.

Compared to storing static client secrets in pipelines, workload federation can reduce the need to distribute long-lived secrets. However, it **does not exempt managing service owners, permission scopes, logs, trust rotation, credential lifetimes, and deprovisioning**. When a project stops or changes ownership, IAM must update trust conditions and revoke destination permissions.

Do not confuse **OAuth client credentials** with "workload identity federation" in every case: client credentials is an OAuth grant for a client to access resources; federation requires a trust relationship and proof from another domain, potentially using various exchange/delegation mechanisms depending on the platform.

## 16. Threat Model and Common Misconfigurations

| Scenario | Risk | Control |
| --- | --- | --- |
| Accepting any issuer | Tokens from arbitrary domains trusted as valid identities | Issuer/entity ID allowlist, approved trust onboarding |
| Skipping audience check | Token issued for another app used at B | Validate audience/client/SP in proper context |
| Trusting role claims from external IdP | Self-escalation via `admins`, `tenant` | Attribute authority matrix, mapping catalog, and internal approval |
| Linking accounts by email | Hijacking old guest or mis-merging when email is recycled | Mapping by issuer/subject and evidence on link changes |
| Skipping signature/algorithm checks | Accepting forged or tampered tokens/assertions | Maintained libraries, algorithm policies, and trusted keys |
| Replaying SAML assertion | Reusing an assertion to create unintended sessions | Time validation, request correlation, replay cache |
| Broken OIDC redirect/PKCE/state | Code injection, CSRF, flow swapping, or code leakage | Strict redirect URI, state, PKCE, nonce per profile |
| XML signature wrapping | SP validates signature on different data than the assertion processed | Verify exact XML element and use safe parsers |
| Failing to rotate keys/certificates | SSO breaks upon expiration or compromised keys remain trusted | Rotation process, monitoring, incident response |
| Locking only home IdP | Sessions/tokens/guests at B remain active | Local deprovisioning, token policy, reconciliation |
| Overly broad default JIT permissions | Any partner employee gets an account with elevated rights | Sponsor, scope, expiry, approval, and least privilege |
| Overly broad workload issuer trust | Unapproved jobs/repos receive elevated cloud permissions | Restrict subject/audience and workload conditions |

**Federation reduces password entry frequency; it does not eliminate account takeover risk.** A compromised IdP or weak recovery flow can affect many RPs at once. MFA methods, devices, subject verification, and incident investigation capabilities should be evaluated on both sides.

### When an IdP Is Disrupted or Key Compromise Is Suspected

The receiving party needs a **trust owner**, the ability to restrict/halt acceptance of the risky issuer or key, procedures for handling active sessions, and a partner communication plan. Do not create weak local login paths for all guests as a "fallback solution" without proper controls and approvals.

## 17. Auditing, Reconciliation, and Operational Metrics

To account for a federated session, it must be possible to correlate the **authentication event at the IdP**, the **acceptance decision at the RP/SP**, and the **authorization decision in the resource system**.

An appropriate audit trail may record:

- Identity of the RP/SP, issuer/entity ID, and trust policy version.
- Local `identityId` or guest ID, external subject reference as needed and per data protection policy.
- Authentication timestamp, assurance level, or method if both sides have an agreed-upon meaning.
- Token/assertion validation outcome, error code, request/trace ID; **do not log full sensitive tokens, secrets, or private keys**.
- RBAC/ABAC decision, sponsor, contract, permitted permissions/environments, and denial reason.
- Account creation, mapping changes, Mover/Leaver events, session/guest deactivation, and SCIM/API results.
- Key/certificate rotation events, issuer changes, client changes, and trust suspension or termination.

| Metric | Question to Answer |
| --- | --- |
| **Federated login success/failure rate** | Are there issuer, audience, signature, configuration, or user errors? |
| **Unknown/mismatched subject rate** | How many logins fail to link properly to an approved local identity? |
| **JIT provisioning exception rate** | Are new guests created outside approved invitations, sponsors, or scopes? |
| **Expired partner guest count** | Are there guests with expired contracts whose accounts/permissions remain active? |
| **Time to revoke federated access** | How long from a leaver/expiration event until actual access at B is blocked? |
| **Trust certificate/key expiry risk** | Which relationships have upcoming key changes without a verified rotation plan? |
| **Reconciliation drift** | How far do actual permissions, roles, and sessions diverge from B's policy? |
| **Ownerless trust relationships** | Are there IdP links without a relationship owner or review date? |

**Reconciliation** must observe what actually persists at applications and in tokens/sessions within product capabilities. An "IdP disabled user" event is source evidence, **not sufficient to conclude B removed all local permissions**. Unresolved exceptions require a clear owner, deadline, and risk level.

## 18. Practical Scenario: Partner Accessing a Project Portal

Company B operates a project management portal exclusively for B's employees and approved engineers from Company A. An engineer named Huong has a home identity at IdP A. Company B has a contract with A, an internal sponsor, and only wants Huong to view documents for project `project-orion`.

**Federation setup phase.** B's IAM team registers A's issuer, client ID/metadata, keys/certificates, appropriate redirect/ACS, and subject linking rules. B does not allow all emails from domain A to access; the sponsor creates an invitation for Huong, contract, and expiration date. IAM B creates guest `guest-7821`, maps `issuer + subject` through a verified workflow, and assigns role `orion-read`.

**Normal sign-in.** Huong opens Portal B; B redirects to IdP A. A authenticates per MFA policy and issues a valid token/assertion. B verifies issuer, audience, signature, expiration, and mapping, then verifies the guest is active and evaluates RBAC/ABAC. Huong can only view Orion documents and cannot alter `projectId` in the URL to view other projects because the application checks the target resource.

**Mover at A.** Huong changes teams and is no longer on the Orion project. A updates attributes and notifies changes per the agreed mechanism. B reviews the guest, revokes `orion-read`, and handles active sessions. The fact that A still successfully authenticates Huong for A's internal apps does not allow Huong to retain Orion permissions.

**Leaver at B but not at A.** The Orion contract ends; Huong remains an employee of A. B relies on the contract registry and sponsor to terminate the guest/permissions, deactivate the application account, and reconcile. B does not ask A to delete Huong's account. If B's tokens/sessions remain usable because the app does not re-check permissions, B handles this per revocation/TTL capabilities and flags an unresolved exception.

**A changes IdP.** Later, A migrates from an old IdP to a new IdP. B does not automatically link the guest solely by Huong's email; a trust change plan, subject mapping, linking evidence, and controlled cutover are needed to avoid creating duplicates or granting access to the wrong person.

Through this scenario, federation solves **cross-domain authentication**, while the identity lifecycle, sponsor, project permissions, sessions, and revocation at B remain B's responsibility.

## 19. Identity Federation Implementation Checklist

1. **Objective:** Which domains need federation, for human users or workloads, and for which specific applications and resources?
2. **Relationship ownership:** Does the trust have a sponsor, application owner, security owner, and review date?
3. **Protocol:** Is OIDC or SAML suitable for system capabilities? Are maintained verification profiles and libraries available?
4. **Trust boundary:** Have issuer/entity ID, client/SP, redirect/ACS, audience, keys/certificates, and endpoints been registered through a trusted channel?
5. **Authentication:** What MFA methods, assurance levels, recovery, and `acr`/`amr`/AuthnContext details does the source IdP commit to?
6. **Identity correlation:** Is an `(issuer, subject)` key or appropriate stable mapping used? Are pairwise subjects, IdP changes, and mis-merges handled?
7. **Attributes:** Which claims are authoritative, which are display-only, and which receiving-side sources decide contracts, tenants, and roles?
8. **Provisioning:** Is pre-provisioning via SCIM/API or JIT needed? Do guests have sponsors, expirations, and least privilege?
9. **RBAC/ABAC:** Are permissions derived from trusted catalogs and data sources, checking scope, tenant isolation, and SoD?
10. **Protocol protection:** Does OIDC check signature, issuer, audience, expiration, state, PKCE, and nonce per profile; does SAML check signature, destination, conditions, replay, and InResponseTo per flow?
11. **Sessions:** How are IdP sessions, RP sessions, refresh tokens, access tokens, and logout managed separately?
12. **JML:** Does Joiner link the right person; does Mover revoke old permissions; does Leaver/contract end block access on the receiving side even if the source IdP remains active?
13. **Workloads:** Is trust restricted by issuer/audience/subject and environment, with short-lived destination credentials and clear owners?
14. **Rotation:** Have key/certificate changes, metadata/issuer updates, incident response, and the ability to disable the trust relationship been tested?
15. **Auditing:** Can cross-domain authentication, account mapping, authorization decisions, provisioning/deprovisioning, and observed state be traced without exposing tokens/secrets?
16. **Reconciliation:** Are orphan guest accounts, residual sessions/permissions, drifted groups, and ownerless trusts measured?

**Identity federation is a scoped trust relationship, not a wholesale transfer of identity and access authority.** OIDC/SAML allow RPs/SPs to accept authentication results from another IdP; SCIM/JIT handle accounts; RBAC/ABAC and IGA decide permissions; and JML along with reconciliation ensure identities and permissions are updated and revoked on time. When source boundaries, subject mapping, key lifecycles, sessions, and cross-party responsibilities are clearly designed, federation provides convenient SSO while reducing impersonation risks and residual access.
