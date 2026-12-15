# Service Provider in Federation: Role, SSO Flows, and Identity Lifecycle Management

An enterprise uses an **Identity Provider (IdP)** so employees can sign in to multiple applications with a single work identity. When a user opens a project management portal, the application redirects the browser to the IdP, receives the authentication result, establishes a working session, and decides whether that person may view or edit projects. In the **SAML Federation** model, this application is called a **Service Provider (SP)**.

At first glance, an SP might seem to merely "receive a login success notification." In reality, it is a **trust enforcement point**: verifying messages from the IdP, identifying the right subject, preventing forgery and replay, managing application sessions, enforcing authorization, and handling identity changes across **Joiner–Mover–Leaver (JML)**. If an SP trusts an unverified email field, skips signature verification, or keeps sessions alive after an employee leaves, SSO may appear to work in the UI while leaving behind **residual access**.

This lesson focuses on the **Service Provider in Federation**, distinguishes a **SAML** SP from a **Relying Party (RP)** in **OpenID Connect (OIDC)**, and connects them to **IAM, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and access revocation workflows.

## 1. What Is a Service Provider?

In **SAML 2.0**, a **Service Provider (SP)** is a system providing services to users that **relies on identity assertions from an Identity Provider** to establish an authenticated session or support access decisions.

Examples:

- An HR application using a corporate IdP for employee sign-in.
- A SaaS reporting portal accepting SAML Responses from a registered IdP.
- An internal application receiving SAML assertions from a trusted identity partner.
- An application of Enterprise B allowing employees of Enterprise A to sign in via federation established between both parties.

An SP **does not necessarily hold passwords** for users if using federated login exclusively. Instead, the SP must know **which IdP is trusted, for which application, under which protocol, and with what verification conditions**.

### 1.1. The SP Is Part of a Trust Relationship

A simplified model:

```mermaid
flowchart LR
    U["User / Browser"] --> SP["Service Provider<br/>Application"]
    SP -->|"AuthnRequest (typically via browser)"| IDP["Identity Provider<br/>Authenticates subject"]
    IDP -->|"SAML Response / Assertion"| SP
    SP -->|"Session + authorization"| APP["Application resources"]
```

Actual paths depend on SAML bindings and browser redirection mechanisms; the diagram illustrates logical responsibilities only.

The **IdP** authenticates the user and issues appropriate messages. The **SP** verifies incoming messages and decides whether to establish a session. The **resource owner or policy engine** decides which application operations are permitted. These responsibilities may reside in the same application yet must remain security-isolated.

### 1.2. Distinguishing SP, IdP, RP, and Resource Server

| Term | Protocol / Context | Primary Role |
|---|---|---|
| **Identity Provider (IdP)** | Federation generally, especially SAML | Authenticates users and issues identity assertions. |
| **Service Provider (SP)** | SAML | Receives and verifies SAML assertions and provides services/app sessions. |
| **OpenID Provider (OP)** | OIDC | Party that authenticates and issues ID Tokens under OIDC. |
| **Relying Party (RP)** | OIDC | Application relying on ID Tokens/OIDC flows to sign users in. |
| **OAuth Client** | OAuth 2.0 | Application requesting authorization/tokens to perform tasks under a grant. |
| **Resource Server** | OAuth 2.0 | API/resource receiving and validating access tokens intended for itself. |
| **SCIM Client/Server** | SCIM | Parties executing and receiving User/Group management operations. |

In technical conversation, many call every SSO-integrated app an "SP." However, **in SAML, SP is the exact protocol term**; in OIDC, the corresponding term for a login application is **Relying Party**, which also typically acts as an OAuth Client. Do not call an API validating access tokens a SAML SP if that API acts solely as an OAuth Resource Server.

**Authentication** and **authorization** also differ: "the IdP authenticated Alice" does not mean "Alice is permitted to delete production data."

## 2. Why Do Enterprises Use Service Providers in Federation?

### 2.1. Benefits

- **Centralized login:** the SP avoids maintaining a separate password store for every user.
- **Unified authentication controls:** the IdP can enforce MFA, risk evaluation, device posture policies, and corresponding authentication requirements.
- **Easy scaling to SaaS:** the organization integrates many apps without requiring every app to implement identity verification flows from scratch.
- **Separation of responsibilities:** the IdP focuses on authentication; the SP focuses on services, resources, sessions, and app-specific permissions.
- **B2B collaboration support:** enterprises can accept identities from other organizations under trust agreements.
- **Support for JML management:** employee events can update the IdP and propagate via provisioning to applications.

### 2.2. Unsafe Assumptions

Federation does not automatically guarantee:

- That the SP always receives the latest personnel attributes and status.
- That all applications revoke sessions immediately when an IdP account is locked.
- That local SP accounts are no longer usable.
- That the SP lacks direct roles or permission groups distinct from the IdP.
- That email in an assertion/token suffices to link a person without verification rules.
- That SCIM syncing Users/Groups also revokes all API keys, sessions, and credentials.
- That an IdP trusted for App A is implicitly trusted with the same scope for App B.

Federation benefits are achieved only when the SP **validates messages properly, scopes trust, and maintains access aligned with valid status**.

## 3. Technical Components of a SAML Service Provider

### 3.1. Entity ID

**SP Entity ID** is the SP's identifier in the SAML domain, typically formatted as a URI. It is a **logical identifier**, not necessarily an endpoint a browser opens.

Fictitious example:

```text
SP entityID:
  https://projects.example.invalid/saml/metadata

IdP entityID:
  https://login.example.invalid/idp
```

The SP can use Entity ID as the **Audience** that assertions must target. During configuration, do not merely eyeball familiar-looking URLs; compare **exact identifiers against metadata/trust configuration** and product rules.

### 3.2. Assertion Consumer Service (ACS)

**ACS** is the SP endpoint receiving SAML Responses or assertions per the configured binding, commonly HTTP POST in browser SSO deployments.

Example:

```text
ACS URL:
  https://projects.example.invalid/saml/acs
```

An ACS is not just a "form receiver URL." It must perform **signature and content validation**, replay prevention, request correlation, destination checks, time checks, and recipient checks before creating a session.

### 3.3. SP Metadata

SAML metadata can publish:

- The SP's Entity ID.
- Supported ACS endpoints and bindings.
- Public keys/certificates for verification or encryption per configuration.
- Signing requirements for certain messages.
- Certain contact information or supplementary settings.

Abbreviated structural example **for reading comprehension only**, not complete deployable metadata:

```xml
<md:EntityDescriptor
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    entityID="https://projects.example.invalid/saml/metadata">
  <md:SPSSODescriptor
      protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol">
    <md:AssertionConsumerService
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
        Location="https://projects.example.invalid/saml/acs"
        index="0"/>
  </md:SPSSODescriptor>
</md:EntityDescriptor>
```

In practice, metadata may also include key descriptors, NameID formats, message-signing requirements, and other settings. **Never treat example metadata as a validated or fully configured file.**

### 3.4. Keys, Signatures, and Certificates

The SP must hold a set of trusted **IdP signing keys** obtained from metadata or a trusted configuration workflow. Digital signatures protect the integrity and issuing source of messages within the signed scope.

Distinguish clearly:

- **Signing certificate/public key:** used to verify signatures issued by the IdP.
- **Encryption key/certificate:** may be used to encrypt assertions for the SP if required by the integration.
- **TLS certificate:** protects HTTPS transport; does not replace SAML signature checks in scenarios requiring assertion verification.
- **Metadata signing:** may be used in controlled metadata distribution models; trust depends on key governance and metadata verification mechanisms.

**Do not trust any public key attached inside an unverified message** simply because that key can verify the message's own signature. Verification keys must be bound to a trusted IdP via configuration or secure metadata distribution.

## 4. SP-Initiated SAML Login Flow

**SP-initiated SSO** begins when a user opens an SP application without a valid session.

### 4.1. Key Steps

1. The user accesses a resource on the SP.
2. The SP determines the user lacks an appropriate session and generates an **AuthnRequest**.
3. The SP records the **request ID**, timestamp, and related state for later correlation.
4. The browser is directed to the configured IdP SSO endpoint, typically with SAMLRequest and RelayState per binding.
5. The IdP authenticates the user and may execute MFA/step-up per policy.
6. The IdP generates a SAML Response containing an assertion tailored to the SP and returns it to the ACS via the browser.
7. The SP validates signature, issuer, destination, audience, time conditions, correlation, and replay.
8. The SP maps the subject to an application identity/account.
9. The SP checks account status and authorization, then creates an **application session** if valid.
10. The user is redirected to the original resource within safe redirect bounds.

### 4.2. Sequence Diagram

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant SP as SAML Service Provider
    participant IDP as Identity Provider
    participant APP as Application resource
    participant AUD as Audit

    U->>SP: GET /projects (no session yet)
    SP->>SP: Generate AuthnRequest + request ID
    SP-->>U: Redirect to IdP
    U->>IDP: Send SAMLRequest
    IDP->>IDP: Authenticate + MFA per policy
    IDP-->>U: SAML Response targeting ACS
    U->>SP: POST SAMLResponse to ACS
    SP->>SP: Verify signature, issuer, audience, time, request, replay
    SP->>SP: Resolve subject and check permissions
    SP-->>U: Session cookie + valid redirect
    U->>APP: Request resource via SP/session
    APP-->>U: Data per authorization
    SP->>AUD: Log login event and outcome
```

In the model above, the application and SP may be the same system. Different products may use different bindings or step ordering, but **the SP must validate before treating the user as signed in**.

### 4.3. What Information Does an AuthnRequest Carry?

An AuthnRequest may include:

- `ID`: request identifier needed for correlation.
- `IssueInstant`: issuance timestamp.
- `Issuer`: the SP's Entity ID.
- `Destination`: the IdP's endpoint.
- `AssertionConsumerServiceURL` or agreed ACS selection mechanism.
- Requested authentication context if needed and supported by IdP/SP.

Illustrative example, **abbreviated and unsigned**:

```xml
<samlp:AuthnRequest
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_req_91"
    Version="2.0"
    IssueInstant="2026-12-01T09:00:00Z"
    Destination="https://login.example.invalid/sso"
    AssertionConsumerServiceURL="https://projects.example.invalid/saml/acs">
  <saml:Issuer>
    https://projects.example.invalid/saml/metadata
  </saml:Issuer>
</samlp:AuthnRequest>
```

This example is not a valid authentication message for production. If the protocol or configuration requires signing AuthnRequests, omitting the signature causes the request to be rejected.

## 5. How Must the SP Verify SAML Responses and Assertions?

**Never create a session simply because the ACS received a parameter named SAMLResponse.** Messages must be verified using a trustworthy SAML library and proper trust configuration.

### 5.1. Checklist of Critical Conditions

| Item | SP Must Verify | Risk If Skipped |
|---|---|---|
| **Digital signature** | Signature is valid, covers the required scope, and is verified using a trusted key of the permitted IdP. | Assertion forgery or post-signing tampering. |
| **Issuer** | Assertion/Response comes from the exact trusted IdP for the tenant and application. | Accepting results from an unauthorized IdP. |
| **AudienceRestriction** | Assertion targets an Entity ID accepted by the SP. | Using another application's assertion to sign in. |
| **Recipient / Destination** | Assertion/Response is sent to a valid ACS. | Token substitution or misdirected delivery. |
| **InResponseTo** | Matches an unused AuthnRequest from the SP when flow requires correlation. | Login CSRF, replay, or session mis-binding. |
| **NotBefore / NotOnOrAfter** | Time conditions valid within controlled clock skew. | Using assertions outside their valid window. |
| **SubjectConfirmation** | Method and subject confirmation conditions match binding, recipient, and expiration. | Accepting a subject failing usage constraints. |
| **AuthnStatement** | Authentication context/time meets scenario policy. | Granting sensitive access after insufficient authentication. |
| **Replay detection** | Assertion ID or key message has not been accepted previously. | Reusing authentication results. |
| **XML parsing/signature wrapping** | Safe parsing library, verifying the exact node consumed. | Attacker tricks SP into using unsigned data instead of signed data. |

Exactly which element must be signed, binding types, verification methods, and encryption requirements must follow the SAML profile and bilateral config. Never flip a "skip signature check" switch just to troubleshoot an integration error.

### 5.2. Assertion vs. SAML Response

**SAML Response** is the protocol message envelope; **SAML Assertion** holds information about the subject, authentication, and optionally attributes. In many configurations, one or both carry digital signatures. The SP must validate **signature placement and scope per policy**, ensuring data used to establish a session lies within the verified boundary.

**Never** search for an arbitrary `<Signature>` element anywhere in XML and trust the rest of the document. Verification must check the exact element, reference IDs, valid algorithms, and relationship to the consumed subject.

### 5.3. Role of Time Conditions

An assertion issued at 09:00 may only be valid for a short interval. The SP must validate time using **synchronized clocks** with a small configured skew tolerance, avoiding expired messages.

Time checks **do not replace replay protection**. An unexpired assertion that has already been consumed can still be replayed; the SP should detect reused IDs across an appropriate retention window.

### 5.4. RelayState and Safe Redirection

**RelayState** often helps the SP remember which resource the user wanted to open. However, if the SP trusts any received URL value and redirects to it, attackers can exploit **open redirects** or attack the login flow.

Requirements:

- Bind RelayState to the initiated request, e.g., an opaque token paired with server-side state.
- Permit redirects only to internal paths or an allowlist of destinations.
- Never store secrets, tokens, or unnecessary personal data in RelayState.
- Never use RelayState as the sole source for identifying subjects or permissions.

## 6. SP-Initiated and IdP-Initiated SSO

### 6.1. SP-Initiated

The SP initiates an AuthnRequest and awaits the corresponding Response. The advantage is that the SP can validate **InResponseTo** and the request context it created, binding the login flow tightly.

### 6.2. IdP-Initiated

In some setups, users click an app tile from an **IdP portal**; the IdP sends a SAML Response directly to the SP's ACS without a prior SP-generated AuthnRequest. There may be **no SP-issued request ID for correlation**.

IdP-initiated login may be supported by a product, but the SP must:

- Explicitly enable **unsolicited responses** only if approved by the organization.
- Strictly verify signature, issuer, audience, recipient, time, and replay.
- Constrain tenant, account, and redirect target per configuration.
- Mitigate **login CSRF/session confusion** risks with appropriate controls.
- Never assume every application must support IdP-initiated login.

**One cannot require InResponseTo to point to a nonexistent AuthnRequest**, yet all remaining checks must still be enforced. For sensitive applications, consider favoring SP-initiated flows and disallowing unsolicited responses unless business-justified.

## 7. From Subject in Assertion to SP Account

Successful authentication is not enough; the SP must determine **which application account** the assertion refers to.

### 7.1. Choosing a Stable Linking Key

SAML assertions can carry **NameID** and other attributes. NameID representation depends on format, configuration, and IdP stability. Some deployments use persistent NameID or a dedicated identifier attribute for mapping.

Do not **default to email as the sole unique key**:

- Email can change with name or domain changes.
- Email can be recycled.
- Two different IdPs might issue the same email.
- An external account might have an unverified email.
- User-entered email does not necessarily prove ownership.

A mapping key should consider at least **trusted issuer + stable subject identifier + tenant scope**. For OIDC, the common key is the **`(iss, sub)` pair**, not just `email`.

### 7.2. Illustrative Mapping Table

| Field | Example Value | Meaning |
|---|---|---|
| `trustedIdpEntityId` | `https://login.example.invalid/idp` | Issuer identifier trusted by the SP. |
| `externalSubjectId` | `user-persistent-029` | Subject ID bound to the source. |
| `spTenantId` | `tenant-a` | Application/customer domain boundary. |
| `localAccountId` | `app-user-1045` | Account used by the SP. |
| `identityLinkStatus` | `VERIFIED` | Link status per policy. |
| `sourceLastConfirmedAt` | `2026-12-01T09:00:00Z` | Timestamp when attributes/link were verified. |

If the SP receives a valid assertion yet **cannot find an account or sufficiently trusted mapping**, behavior may be to reject login, prompt enrollment, or JIT-provision an account per policy; never fuzzy-match by closest name.

### 7.3. Do Not Confuse NameID with Permissions

NameID is subject identification under the SAML model. It **does not prove** the subject holds Administrator rights or can read all resources. The SP must compute permissions based on account status, roles/entitlements, and trusted policies.

## 8. How Does the SP Manage Application Sessions?

### 8.1. IdP Sessions and SP Sessions Differ

Federated login typically creates:

1. **IdP session:** user's authenticated state at the IdP.
2. **SP application session:** state issued by the app after validating the assertion and applying policy.
3. **Access token/API session** (if any): credentials meant for other resources or services.

For instance, a user's account is locked at the IdP while the SP still holds a valid session cookie. The IdP rejecting **new logins** does not automatically delete previously issued SP sessions.

### 8.2. Basic Session Requirements

- Issue **unpredictable session IDs** and rotate session IDs appropriately on login to mitigate session fixation.
- Apply cookie protections such as `Secure`, `HttpOnly`, and `SameSite` where application and browser flows permit.
- Define idle timeouts and absolute lifetimes based on risk.
- Gate resources with authorization on each sensitive request, not only at session creation.
- Provide local logout and session revocation when permissions or account status change, to the extent feasible.
- Protect against CSRF on state-changing operations under cookie/session models.
- Consider **reauthentication/step-up** when high-risk actions require fresher authentication.

### 8.3. Single Logout (SLO) and Limitations

**SAML Single Logout** can be used when both IdP and SP support the profile/binding and are properly configured. However, in multi-application environments, logging out from one side **does not guarantee all applications always terminate every session successfully**.

Evaluate:

- Do both SP and IdP support corresponding SLO/notifications?
- Could logout delivery fail due to browser/network issues?
- Are app sessions, API tokens, and local login paths handled separately?
- For urgent Leavers, is there a way to block directly at the SP/resource?

**UI logout** and **deprovisioning/effective access** are distinct processes, even though they can work together.

## 9. OIDC Relying Party: Similar to SP, Yet Not Identical

In **OpenID Connect**, the login application is called a **Relying Party (RP)**. It relies on an **OpenID Provider (OP)** and uses an **ID Token** to authenticate user information.

### 9.1. Authorization Code + PKCE Flow

A modern OIDC flow for suitable applications typically uses the **Authorization Code Flow** with **PKCE**, along with protections like `state` and `nonce` depending on context/implementation.

1. The RP creates an authorization request to the OP with `client_id`, `redirect_uri`, `scope=openid`, `response_type=code`.
2. The RP binds the request session with `state`, prepares PKCE `code_verifier`/`code_challenge`, and `nonce` as needed.
3. The browser redirects to the OP; the user authenticates.
4. The OP redirects the user back to the registered redirect URI with the authorization code and state.
5. The RP validates state and exchanges the code at the token endpoint per client/PKCE requirements.
6. The RP **verifies the ID Token** and required binding conditions.
7. The RP maps `(iss, sub)` to an account and creates an application session per authorization.

```mermaid
sequenceDiagram
    participant U as Browser
    participant RP as OIDC Relying Party
    participant OP as OpenID Provider
    participant API as Resource Server

    U->>RP: Open application
    RP->>RP: Generate state + PKCE + nonce per config
    RP-->>U: Redirect to authorize endpoint
    U->>OP: Authorization request
    OP->>OP: Authentication + consent when appropriate
    OP-->>U: Redirect code + state
    U->>RP: Callback
    RP->>RP: Verify state
    RP->>OP: Exchange code with code_verifier and client auth when needed
    OP-->>RP: ID Token + tokens per grant
    RP->>RP: Validate ID Token, resolve subject, create session
    RP-->>U: Application session
    RP->>API: Access token with exact audience/scope if applicable
```

This is a conceptual diagram, not replacing protocol and security requirements of the chosen OIDC library.

### 9.2. Validating the ID Token Properly

The RP must validate attributes matching the flow and profile used:

- **Issuer (`iss`)** matches the exact configured trusted OP.
- **Audience (`aud`)** contains the proper client ID; check `azp` when warranted.
- **Signature** and algorithm within allowed list, using the right key from trusted JWKS/metadata.
- **Expiration (`exp`)** and related time conditions, handling clock skew under control.
- **Nonce** matches the generated request when nonce is used/required for the flow.
- **Subject (`sub`)** exists and links accurately to issuer/tenant.
- **Authentication context** such as `acr`, `amr`, `auth_time` if app policy relies on them.
- **State/PKCE/redirect_uri** controlled during authorization prior to ID Token processing.

Never accept a token merely because a JWT carries a valid signature from **some** arbitrary issuer. Signatures are meaningful only when key and issuer match the RP's trust configuration.

### 9.3. ID Token Differs from Access Token

- **ID Token:** intended for the RP, providing user authentication details under OIDC.
- **Access Token:** intended for Resource Servers/APIs per granted scopes and dedicated validation rules.
- **Refresh Token:** may be used to obtain new tokens, if permitted by grant and policy.

**Never use an ID Token as an access token to call APIs**; APIs must validate access tokens matching their audience/scope, issuer, expiration, and policy. **Never treat an arbitrary access token as login proof for an RP** while skipping OIDC checks.

### 9.4. OIDC Discovery, JWKS, and Key Rotation

RPs may use OP discovery metadata per trusted configuration to locate endpoints, issuer, JWKS URI, and protocol capabilities. When the OP rotates signing keys:

- The RP needs proper JWKS refresh/caching mechanisms.
- Trust only keys belonging to the configured OP, never arbitrary URLs inside unverified tokens.
- Constrain supported algorithms; disallow signature verification downgrades.
- Monitor unknown `kid` errors and safe key transitions.
- Avoid permanently hardcoding a single key if the product requires rotation.

In SAML, the equivalent concept is **managing IdP metadata/signing certificate rollover**. The two ecosystems differ technically, yet both require managing the lifecycle of trusted keys.

## 10. Comparing SAML SP and OIDC RP

| Aspect | SAML Service Provider | OIDC Relying Party |
|---|---|---|
| Assertion format | XML SAML Response/Assertion. | ID Token, typically JWT, per OIDC. |
| Issuing party | SAML Identity Provider. | OpenID Provider. |
| Application identity | Entity ID. | Client ID; issuer/redirect URI config. |
| Receiving endpoint | Assertion Consumer Service (ACS). | Redirect URI/callback; token endpoint for code exchange. |
| User identifier | NameID or agreed attribute. | Typically `(iss, sub)` pair. |
| Trust keys | SAML metadata and signing certificates per trust. | OIDC discovery/JWKS and issuer/client config. |
| Replay/correlation prevention | Request ID, InResponseTo, assertion ID, time limits. | State, nonce when applicable, single-use code, PKCE, TTL. |
| Session management | SP creates its own app session. | RP creates its own app session. |
| Account provisioning | Not inherently part of authentication protocol. | Not inherently inside OIDC. |
| Revocation on Leaver | Requires coordinating IdP, SP sessions, entitlements, and connectors. | Requires coordinating OP, RP sessions, tokens, and target rights. |

Both protocols solve federated login, yet **you cannot take a SAML Response and process it as an ID Token**, nor treat an API access token as a SAML assertion.

## 11. Federation and Provisioning Are Two Different Activities

An SP may receive a valid SAML assertion yet **have no internal account yet**. Two common models exist, which can be combined depending on the product.

### 11.1. Just-in-Time (JIT) Provisioning

The SP can create an account when a user signs in for the first time if policy is met.

Example:

1. User presents a valid assertion from a registered IdP.
2. SP identifies tenant and trusted subject ID.
3. No matching account is found.
4. SP verifies creation eligibility, attribute source, and qualification status.
5. SP creates the account with least-privilege rights per policy.
6. SP stores the mapping and records an audit log.
7. Sensitive permissions are evaluated separately; never auto-grant just because `admin=true` appears from an untrusted source.

**Risk:** if the SP unconditionally creates accounts for every valid assertion or matches by email, the organization can end up with leftover, duplicate, or overly privileged accounts.

### 11.2. Pre-Provisioning via SCIM or Connectors

**System for Cross-domain Identity Management (SCIM)** provides mechanisms to manage objects like Users/Groups when supported. Enterprises can create, update, disable, or manage account groups **prior to** first login.

Example:

- HRIS generates a Joiner event.
- IAM/IGA computes target permissions.
- Connector/SCIM creates the User at the SP/SaaS.
- IdP is configured for federated sign-in.
- On first SSO, the SP locates the pre-provisioned account and creates a session.

The benefit is controlling **who is eligible for an account** and assigning permissions before the user accesses the app. Still, SCIM **does not validate SAML assertions**, **does not replace SSO**, and **does not automatically revoke already-issued sessions/tokens**.

### 11.3. SCIM Is Not Identical to SAML/OIDC

| Question | Answering Protocol / Component |
|---|---|
| Who is signing in? | IdP/OP via SAML or OIDC and validation at the SP/RP. |
| Does an account exist in the app yet? | Inventory, JIT provisioning, or SCIM/API target. |
| Is the account allowed to operate? | Lifecycle/policy state alongside target account state. |
| Is action X permitted? | SP/API authorization, RBAC/ABAC, and effective entitlements. |
| When a user leaves, who removes groups/accounts? | IAM/IGA and SCIM/connectors/APIs per capability. |
| Were prior sessions closed? | SP/RP/session manager and actual logout/revoke mechanisms. |

**A successful SAML login does not prove the account is properly governed in JML.** Federation must be combined with lifecycle management and reconciliation.

## 12. RBAC/ABAC and Service Provider Authorization

An SP often receives certain attributes from an IdP, yet **must decide for itself—or call an authoritative policy engine to decide—which actions are permitted**.

### 12.1. RBAC: From Groups/Roles to Application Permissions

**Role-Based Access Control (RBAC)** can be represented as:

```text
Role: project-reader
  - projects.read
  - documents.read

Role: project-maintainer
  - projects.read
  - documents.read
  - projects.update

Role: project-admin
  - projects.manage-members
  - projects.configure
```

An SP can map groups/roles from trusted sources to application roles. However:

- Mapping rules must be configured and approved.
- Group assertions must not automatically unlock privileges higher than policy allows.
- Legacy groups persisting in tokens/sessions after a Mover must be handled.
- Permissions assigned directly inside the app must be inventoried and reviewed separately.

### 12.2. ABAC: Evaluating by Attributes and Context

**Attribute-Based Access Control (ABAC)** may require:

```text
Allow documents.read when:
  subject.lifecycleState == ACTIVE
  AND subject.department == resource.ownerDepartment
  AND subject.projectMembership contains resource.projectId
  AND session.assurance satisfies resource policy
```

This is **pseudocode**, not syntax for any specific product. Conditions are trustworthy only when attribute sources and effective timestamps are controlled.

For example, the `department` field in an assertion might come from HRIS or be self-editable at the IdP. If users can edit this field themselves, the SP should not rely on it to unlock sensitive financial data.

### 12.3. Authorization Must Be Checked Per Request

Having a valid SP session **does not imply access to every API or every resource**. After creating a session, every sensitive action must pass appropriate authorization:

- Which department's data may be viewed?
- Is modification allowed or read-only?
- Is the user the resource owner or delegated?
- Are admin/JIT privileges still within their valid window?
- Has identity/account status changed since the session was created?

If the SP checks roles solely at login and preserves them indefinitely in the session, Mover or Leaver events can leave improper access windows. TTL/caching/invalidation must be designed according to business sensitivity.

### 12.4. Step-Up Authentication

For highly sensitive operations, the SP/RP can demand a **higher or fresher authentication level** before allowing execution, based on SAML/OIDC and IdP/OP capabilities.

Examples:

- Reading a project list only: SSO session per baseline policy.
- Changing billing details or granting Admin rights: requires MFA/step-up, SoD check, and approval.
- Deleting production data: requires dedicated admin rights and context, not merely "used MFA."

Claims/contexts such as **SAML AuthnContext** or **OIDC `acr`/`amr`/`auth_time`** can support evaluation, but the SP/RP must understand **what values the IdP actually commits to**, rather than arbitrarily interpreting every string as a specific assurance level.

## 13. Service Provider in the Joiner–Mover–Leaver Lifecycle

### 13.1. Joiner: Before and During First Login

When a new employee joins:

1. An **authoritative source** confirms identity, role, start time, and required details.
2. IAM/IGA calculates target applications and permissions, per approvals.
3. The IdP provisions the account and appropriate authenticators.
4. The SP account is **pre-provisioned via connector/SCIM** or created JIT per policy.
5. The SP verifies the assertion/token and maps the subject to the right account.
6. The SP creates a session only if account status is valid and permissions are defined.
7. Auditing records account creation, first login, role origin, and access decisions.

**Joiner is not merely "the user can log in."** A JIT account might log in successfully while lacking proper working permissions or receiving broader access than needed; reconciliation is required.

### 13.2. Mover: Updating Accounts and Removing Legacy Rights

Suppose an employee transfers from Support to Finance:

- HRIS updates department, manager, and effective date.
- IAM computes **new target permissions** and compares them with actual permissions.
- Connector/SCIM updates attributes, groups, or roles supported by the SP.
- The SP re-evaluates direct/internal permissions, not just IdP claims.
- Support permissions no longer valid must be revoked; Finance permissions are granted upon approval.
- Existing sessions or cached permissions may need refreshing or blocking based on risk.
- Readback confirms no out-of-policy access paths remain.

If the SP only sees `department=finance` in a new login assertion while **legacy Support roles remain in its database**, the app could allow both permission sets and cause **privilege creep**.

### 13.3. Leaver: Disabling Login Is Not Enough

When an employee leaves:

1. Receive an authoritative Leaver event with effective timestamp.
2. IdP/OP blocks new logins per policy.
3. IAM/IGA revokes roles/groups, accounts, or entitlements at the SP via SCIM/API/connectors.
4. SP terminates or restricts existing sessions and local/API access paths as supported.
5. Credentials decoupled from the IdP—such as API keys, OAuth grants, or standalone tokens—must be evaluated.
6. User-owned resources must be handed over, retained, or processed per policy.
7. Reconciliation compares **desired state vs. actual state**, recording evidence and exceptions.
8. Accounts may be deleted per retention **after** blocking access, rather than conflating data deletion time with permission termination time.

**Never assume deleting a user at the IdP or sending SCIM `active=false` automatically closes all SP sessions.** Depending on the product, session cookies and access tokens may continue being accepted until revoked/expired or rejected by resource policies.

### 13.4. Table of JML Impacts on the SP

| Event | What the SP Must Observe | Outcome Verification |
|---|---|---|
| Joiner | New eligible subject, account in right tenant, valid baseline rights. | Login maps to right identity, scoped roles, no duplicate accounts. |
| Mover | New attributes/roles and legacy rights removed per policy. | Reconcile groups, direct grants, and effective access. |
| Leaver | Account no longer eligible for login/access. | Block SSO/local login, sessions, and tokens per capability; verify via readback. |
| Contractor expiration | Source sponsor and term ended. | Prevent federation from recreating accounts or out-of-term rights. |
| Admin role change | Admin and PAM/JIT privileges no longer valid. | No active/eligible privileges or self-escalation paths remain. |

## 14. Multi-Tenant Federation and External IdPs

A SaaS SP may serve multiple organizations, each using its own IdP. In that scenario, **tenant boundaries** are part of federation security.

### 14.1. Do Not Rely Solely on Email Domain to Select Trust

A table can be configured:

```text
tenant-a:
  trustedIssuer: https://login-a.example.invalid/idp
  spEntityId: https://saas.example.invalid/saml/tenant-a
  allowedAudience: https://saas.example.invalid/saml/tenant-a

tenant-b:
  trustedIssuer: https://login-b.example.invalid/idp
  spEntityId: https://saas.example.invalid/saml/tenant-b
  allowedAudience: https://saas.example.invalid/saml/tenant-b
```

This is an organizational configuration example, not metadata syntax or a product schema. The SP must validate **the issuer bound to the target tenant**, audience/ACS, subject mapping, and tenant authorization policies. Never allow an assertion from tenant A to be accepted for tenant B resources simply because emails look similar.

### 14.2. Account Linking in B2B

Partner users may change emails or hold multiple identities across multiple IdPs. Linking rules must:

- Distinguish **external issuer** and **subject ID**.
- Have a process proving account control when linking to an existing identity.
- Avoid auto-merging solely because an email appeared on another side.
- Attach a sponsor, internal owner, or contract if business requires.
- Enforce relationship and access expiration dates.
- When a partner changes IdP, treat migration as a controlled workflow rather than silently assuming a new subject ID is the old person.

### 14.3. Dynamic IdP Configuration Must Be Controlled

If users can enter arbitrary metadata URLs or issuers to "add SSO," the SP can be steered toward untrusted sources. An authorized IdP onboarding workflow, domain/tenant verification, and secure key configuration are required. **Unauthenticated OIDC discovery or SAML metadata is not magic that creates trust.**

## 15. Threats Against Service Providers

| Threat | Failure Mechanism | Primary Control |
|---|---|---|
| **Forged assertion/token** | SP skips signature check or uses arbitrary keys. | Verify with trusted IdP/OP keys and approved algorithms. |
| **Wrong audience** | Token for App A used at B. | Validate Audience/Recipient or aud/client_id per protocol. |
| **Issuer confusion** | Assertion from another tenant accepted. | Bind issuer to tenant and trust configuration. |
| **Replay** | Reusing assertion/code/token within valid window. | Request correlation, nonce/state/PKCE, TTL, and appropriate replay cache. |
| **SAML XML signature wrapping** | Data consumed by SP is not the signed element. | Hardened SAML library, safe parser, validate verified node. |
| **Login CSRF/session fixation** | Binding wrong session or signing into attacker-chosen account. | State/correlation, rotate session ID, govern unsolicited login. |
| **Open redirect** | RelayState or return URL redirects externally. | Allowlist/opaque state, validate redirect. |
| **Attribute spoofing** | Groups/roles taken from self-asserted source. | Source-of-authority, mapping policy, and freshness checks. |
| **Stale local session** | Leaver keeps using SP session. | Session invalidation, logout/revoke, resource authorization. |
| **Local-login bypass** | SP retains standalone passwords/API keys outside SSO. | Inventory and deprovision all login paths. |
| **Key rollover error** | SP trusts old key too long or rejects valid new key. | Key lifecycle, metadata/JWKS rollover, and monitoring. |
| **JIT overprovisioning** | SP auto-creates accounts/rights for any subject. | JIT policy, tenant binding, least privilege. |
| **Cross-tenant access** | Tenant A subject mapped to tenant B account. | Clear namespacing, enforce tenant checks at all layers. |

### 15.1. Beware of Misconfigurations That "Skip Checks to Make SSO Work"

An integration failing due to signature mismatch, wrong audience, or expired certificate requires **fixing the trust configuration**. Never fix it by:

- Disabling signature verification.
- Accepting any issuer or any audience.
- Skipping assertion expiration checks.
- Allowing any redirect URI or ACS.
- Enabling JIT with default admin roles without approval.
- Matching accounts by email while ignoring issuer.

These shortcuts can turn an operational hiccup into an **unauthorized login path**.

## 16. Controlled Service Provider Implementation

### 16.1. Pre-Integration Checklist for IdP Onboarding

1. Determine the protocol: SAML SP or OIDC RP.
2. Define **tenant**, SP Entity ID/client ID, and valid endpoints.
3. Exchange metadata/discovery via a trusted channel; verify issuer and keys.
4. Configure signatures, encryption if required, and algorithm policies.
5. Register exact ACS/redirect URIs; avoid unnecessary wildcards.
6. Define a stable subject identifier and account mapping rules.
7. Choose JIT or SCIM/pre-provisioning based on lifecycle needs.
8. Design role/group mappings and authoritative sources for attributes.
9. Control sessions, logout, and Leaver scenarios.
10. Define logging, monitoring, owners, and key/certificate rotation schedules.
11. Test failure modes: wrong issuer assertion, expired, replay, wrong audience, duplicate IDs.
12. Maintain safe configuration rollback and incident support without disabling security checks.

### 16.2. Conceptual SP Configuration Example

```yaml
serviceProvider:
  tenantId: tenant-a
  protocol: SAML2
  entityId: https://projects.example.invalid/saml/metadata
  acsUrl: https://projects.example.invalid/saml/acs
  trustedIdpEntityId: https://login.example.invalid/idp
  requireTrustedSignature: true
  validateAudience: true
  validateRecipient: true
  validateTimeConditions: true
  requireRequestCorrelation: true
  preventAssertionReplay: true
  accountLinkingKey:
    - trustedIssuer
    - persistentSubjectId
  provisioningMode: SCIM_PREPROVISIONED
  defaultRole: NONE
  allowLocalPasswordLogin: false
```

These keys are **pseudoconfig**, not an actual schema of any library or product. Production deployments must follow the documentation, key security, and capabilities of the specific SP/IdP.

### 16.3. Structuring ACS Processing Code into Steps

```text
handleSamlResponse(request):
    tenant = resolveTenantFromApprovedRoute(request)
    trust = loadTrustedIdpForTenant(tenant)

    parsed = secureSamlLibrary.parseAndVerify(
        request.samlResponse,
        trust.signingKeys,
        trust.allowedAlgorithms
    )

    requireIssuer(parsed, trust.issuer)
    requireAudience(parsed, trust.spEntityId)
    requireRecipientAndDestination(parsed, trust.acsUrl)
    requireValidTimeWindow(parsed, allowedClockSkew)
    requireValidSubjectConfirmation(parsed)
    requireRequestCorrelationUnlessApprovedIdpInitiated(parsed)
    requireNotReplayed(parsed.assertionId)

    externalSubject = verifiedSubjectIdentifier(parsed)
    account = lookupOrProvisionUnderPolicy(
        tenant, trust.issuer, externalSubject
    )
    requireActiveAndAuthorizedAccount(account)

    session = issueBoundedApplicationSession(account)
    auditAuthenticationAndDecisionWithoutSecrets()
    return safeRedirectToOriginallyRequestedResource(session)
```

This is **pseudocode** illustrating responsibilities. Never implement XML signature validation or a SAML parser from scratch; use a maintained and security-tested library.

## 17. Monitoring, Auditing, and Federation Troubleshooting

### 17.1. Events to Record

The SP can log:

- Timestamp of receiving authentication result and success/failure outcome.
- Verified **tenant**, SP Entity ID, and issuer identifiers.
- Safely mapped subject/account ID.
- SP-initiated or IdP-initiated flow type when applicable.
- Request/response correlation IDs and event codes, **without** logging raw assertions/tokens.
- Denial reasons: signature, audience, issuer, time, replay, mapping, account disabled, authorization.
- Session creation, expiration, or blocking per policy.
- Mapping/role changes, JIT enrollment, SCIM deprovisioning, and readback results.
- Trust configuration/metadata version and key rollover events.

Logs should not contain raw SAML Responses, ID Tokens, access tokens, passwords, private keys, or usable session cookies. Identifying details must also be access-controlled and retained per policy.

### 17.2. Key Metrics

| Metric | What to Monitor |
|---|---|
| **Federated login success rate** | Rate of valid logins succeeding within tenant/protocol scope. |
| **Signature/issuer/audience rejection** | Number and trend of trust verification failures. |
| **Replay/invalid correlation attempts** | Signs of assertion reuse or session confusion. |
| **Account linking failure rate** | Authenticated users lacking a trusted mapping. |
| **JIT provisioning exceptions** | JIT accounts created improperly or lacking approval. |
| **IdP metadata/key rollover incidents** | Failures during certificate/JWKS or trust config changes. |
| **Deprovisioning latency at SP** | Time from Leaver/Mover effective moment until SP permissions are truly blocked. |
| **Residual session count** | Sessions/tokens still usable past the block cutoff, where observable. |
| **Role/attribute drift** | Internal permissions differing from desired state or current source data. |
| **Unknown coverage** | Classes of accounts, sessions, or tokens the SP cannot verify. |

Reporting "SSO uptime 99.9%" alone does not prove **access rights are accurate**. Revocation capability, data freshness, reconciliation outcomes, and session-observability limits must also be measured.

### 17.3. Troubleshooting Common Errors

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Repeatedly redirected back to login page | Session cookie not set, broken IdP/SP state, redirect loop. | Inspect cookies, binding, session, and log correlation. |
| Signature validation failed | Certificate/metadata mismatch, rollover, mismatched content/signature. | Cross-check trusted keys, algorithm policy, and official metadata. |
| Audience mismatch | Assertion meant for a different Entity ID. | Inspect SP entityID and IdP config; do not disable audience checks. |
| Invalid Recipient / ACS | Response sent to endpoint differing from configuration. | Check registered ACS URL and proxy/hostname. |
| InResponseTo unknown | Request session lost, replayed response, or unapproved IdP-initiated flow. | Inspect request cache, TTL, and approved flow types. |
| User authenticates yet "no account found" | Issuer/NameID mapping differs, not provisioned. | Check identity linking and SCIM/JIT policy. |
| Login succeeds yet lacks permissions | Entitlements not granted, wrong role mapping, ABAC unmet. | Compare desired vs. actual and source policies. |
| Leaver still has access | Active SP session, local roles, tokens, or local login. | Block directly at SP, reconcile sessions, and deprovision. |
| OIDC invalid nonce/state | Callback mismatches initial request or state storage error. | Check session correlation/PKCE and flow security. |
| Tenant A user enters tenant B | Trust/mapping fails to bind issuer and tenant. | Audit tenant resolver and authorization boundaries urgently. |

During remediation, avoid "turning off security to get it running"; **maintain a fail-closed state** and investigate via controlled logs/evidence.

## 18. End-to-End Scenario: SAML SaaS for Two Departments

### 18.1. Joiner

A company uses a shared IdP and a SAML SP reporting application. Employee An joins the Support department.

- HRIS verifies An is active and belongs to Support.
- IAM/IGA computes baseline reporting permissions.
- SCIM creates An's User in the SaaS with a dedicated target ID.
- On An's first sign-in, the SP validates the IdP assertion and maps NameID to the pre-provisioned account.
- The SP verifies the account is active, issues a session, and permits only Support-scoped reports.

**If the SP cannot find an account, it must not auto-grant an admin role as a fallback.**

### 18.2. Mover

An transfers to Finance:

- HRIS updates role/department and effective date.
- IAM/IGA removes old Support rights and grants appropriate Finance read access.
- SCIM updates groups or roles as supported by the SaaS.
- The SP must ensure Support access is no longer active via direct roles or cached sessions.
- Reconciliation checks the application itself, not just the IdP.

If session data still records `department=Support` after Mover, the SP needs appropriate refresh/invalidation policies, especially when that attribute governs sensitive data access.

### 18.3. Leaver

An leaves the company:

- IdP prevents new authentication.
- IAM/IGA sends SaaS account disable/deprovision actions and revokes roles.
- The SP must block sessions or check account status per policy.
- Local login/API key paths, if any, must be handled separately.
- The account may be deleted per retention after data/ownership handover.
- Reconciliation reporting verifies whether permissions remain.

**Scenario conclusion:** Federation confirms **who signed in**, whereas JML and SP policies decide **whether that person may continue accessing and what they may do**.

## 19. Common Design Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Calling every OAuth app a SAML SP. | Confusing flows, tokens, and security mechanisms. | Distinguish SAML SP, OIDC RP, and OAuth Resource Server. |
| Skipping assertion signature verification. | Accepting forged content. | Use standard SAML libraries and trusted IdP keys. |
| Accepting any issuer or audience. | Tokens/assertions for other tenants or apps misused. | Scope trust and audience by SP/tenant. |
| Checking signature only, skipping time/correlation. | Replay or login CSRF. | Check conditions, InResponseTo, replay cache. |
| Treating email as the sole identity key. | Account confusion or takeover on email change/reuse. | Issuer + stable subject ID + tenant. |
| Creating JIT accounts with default admin rights. | Increased overprovisioning risk. | Least privilege and approvals for sensitive permissions. |
| Trusting all group claims to grant roles. | Role escalation via unauthoritative data. | Select trusted sources, mappings, and reviews. |
| Trusting IdP key from URL inside unverified assertion. | Letting attackers supply their own keys. | Governed trust/metadata configuration. |
| Enabling IdP-initiated without risk review. | Login CSRF/session confusion and missing request correlation. | Dedicated unsolicited login policy, extra checks. |
| Equating IdP logout with all SP sessions closed. | Residual access via sessions/tokens. | Session invalidation and target reconciliation. |
| Treating SCIM as a login protocol. | Confusing provisioning with authentication. | Separate SAML/OIDC login and SCIM account lifecycle. |
| Ignoring local accounts/APIs outside SSO. | Leaver retains an alternate login path. | Inventory and deprovision all credentials/sessions. |
| Using ID tokens to call APIs. | Token confusion and wrong audience. | ID Token for RP; Access Token for exact resource server. |
| Failing to update metadata/JWKS on key rotation. | SSO outages or expired trust. | Safe rollover governance, testing, and monitoring. |
| Using IdP reports to conclude all SP rights are gone. | Missing internal roles and sessions. | Readback effective access at the SP. |

## 20. Knowledge Check Exercises

### Scenario A — Valid Signature but Wrong Audience

A SAML assertion carries a valid signature from a trusted IdP, but `AudienceRestriction` specifies another application. The current SP still creates a session.

**Question:** What is wrong? Why is a valid signature insufficient?

**Hint:** the signature proves content was signed by a trusted source and unaltered, but the assertion **is not intended for the current SP**. Audience, Recipient/Destination, and other conditions must be checked.

### Scenario B — Mover Where App Permissions Stay Unchanged

An employee transfers from Support to Finance. The IdP switched groups, yet the SaaS SP still has a directly assigned Support role.

**Question:** Is federation broken? Who must remediate?

**Hint:** SSO may authenticate properly; the issue is **authorization/provisioning**. IAM/IGA and the application must compute target rights, revoke direct roles, and perform readback.

### Scenario C — Two IdPs Sharing an Email

A SaaS application serves two tenants. Both IdP A and IdP B issue `user@example.invalid`. The SP looks up accounts solely by email.

**Question:** What is the risk and how to fix it?

**Hint:** potential account confusion/cross-tenant access. Link using verified tenant + issuer + subject ID, not solely email.

### Scenario D — Leaver Still Using an Old Session

An employee is locked at the IdP. In their browser, an unexpired SP session can still open the dashboard.

**Question:** Why, and what controls are needed?

**Hint:** SP sessions are separate from IdP sessions; session revocation/authorization at the resource, deprovisioning, and verification within actual capabilities are required.

### Scenario E — OIDC ID Token Used to Call an API

An RP receives a valid ID Token and sends that ID Token to an API instead of an Access Token.

**Question:** What is the protocol confusion here?

**Hint:** ID Tokens are for the RP to authenticate users; APIs must use appropriate Access Tokens and independently check audience/scope/policy.

### Scenario F — IdP-Initiated Enabled by Default

An application previously supported only SP-initiated SSO. Operations turns on accepting all unsolicited SAML Responses for easier integration without designing extra controls.

**Question:** Why does this change warrant risk assessment?

**Hint:** loss of request correlation can increase login CSRF/session confusion risks; approval and restrictions on issuer/tenant, signature, audience, destination, replay, and redirect are needed.

## 21. Secure Service Provider Implementation Checklist

1. Have **protocol and role** been properly identified: SAML SP or OIDC RP?
2. Are **Entity ID/client ID, issuer, and ACS/redirect URIs** configured accurately per tenant?
3. Are metadata/JWKS and trusted keys received through a controlled process?
4. Are **signature**, algorithms, issuer, audience, and recipient/destination verified per protocol?
5. Are time bounds, request correlation, replay, and login CSRF/session fixation protections enforced?
6. If IdP-initiated is supported, is there a dedicated policy for unsolicited responses?
7. Are RelayState/return URLs constrained and open redirects prevented?
8. Are **stable subject ID + issuer + tenant** used to link accounts, avoiding email reliance?
9. Does JIT provisioning create accounts only when eligible, without default admin rights?
10. Is **SAML/OIDC authentication** separated from **SCIM provisioning**?
11. Are there RBAC/ABAC policies and authoritative sources for roles/groups/departments?
12. Is authorization checked per resource/action rather than only at login?
13. Do SP sessions have appropriate TTL, logout, and lifecycle-based blocking?
14. Is it clearly known which sessions/tokens/local logins may persist after the IdP locks an account?
15. Does the Mover workflow remove direct roles, inherited groups, and residual app rights?
16. Does the Leaver workflow reconcile accounts/entitlements/credentials and sessions at the SP?
17. Are privileged/PAM/JIT accounts classified and reviewed separately?
18. Do machine identities/API credentials outside human login flows have separate owners and lifecycles?
19. Does multi-tenant trust prevent cross-tenant issuer/subject confusion?
20. Are key rollover, certificate/JWKS updates, and safe config recovery tested?
21. Does auditing capture verification, mapping, permissions, sessions, errors, and readback results without secrets?
22. Is **coverage/UNKNOWN** explicitly recorded when sessions or permissions cannot be verified at a system?

## Conclusion

A **Service Provider (SP)** in **SAML Federation** is the application provider that **relies on IdP assertions to authenticate subjects**, yet must independently verify **signatures, issuer, audience, time conditions, request correlation, replay prevention, and account mapping** before establishing a session. In **OIDC**, the equivalent login role is the **Relying Party (RP)**, which must validate ID Tokens and protect authorization flows with appropriate mechanisms such as `state`, `nonce`, and PKCE.

Most importantly, **federation does not replace lifecycle management and authorization**. **IdP/SSO** supports federated sign-in; **SCIM/connectors** handle account creation, updates, and revocation; **RBAC/ABAC** decide effective rights; and **IAM/IGA, PAM, session management, and reconciliation** enforce **Joiner–Mover–Leaver**. When an SP verifies trust within proper bounds, binds accounts to stable identities, revokes invalid rights/sessions, and retains audit evidence, the organization delivers convenient SSO while reducing **residual access**.
