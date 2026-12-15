# Identity provider (IdP): establishing identity trust and verification in Security Assurance

## 1. What is an Identity Provider and why does it require evidence-based assessment?

When users open an HR application, the login screen may redirect them to the enterprise's centralized login system. After authentication, the app receives a message or token stating who the user is, and then decides what they are permitted to do. The system providing this authentication service and identity information is commonly called an **Identity Provider (IdP)**.

An **Identity Provider** is a component that manages or verifies identities and issues **authentication outcomes/identity assertions** so other systems can rely on them under an established relationship. Depending on architecture, an IdP may also manage user directories, authentication methods, MFA, Single Sign-On (SSO), login policies, and session lifecycles. Across protocols, terminology varies: OIDC has an *OpenID Provider*, SAML has an *Identity Provider*, and OAuth 2.0 has an *Authorization Server*. One product often performs multiple roles, yet **that does not make those three roles identical**.

An application using an IdP **is not automatically secure**. For example:

- The IdP successfully authenticates an employee of Tenant A, yet the app relies on a client-sent `tenantId` parameter to read Tenant B's payroll.
- The app accepts tokens from the right IdP yet skips checking `audience`; tokens intended for another service are misused out of context.
- A departed employee is disabled in the directory, yet the app still accepts an unrevoked session or API key.
- The IdP requires MFA, yet the account recovery workflow allows resetting authentication factors far too easily.
- Users log in legitimately, yet their privileges have never been recertified; the IdP only proves identity, never replacing access reviews.

Within the **Identity assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, this lesson focuses on how to **define which identity claims a system may trust, verify federation relationships, and gather evidence of actual effectiveness**. This forms part of an evidence-based security assurance program spanning risk analysis, requirements, and security controls to testing, auditing, finding remediation, and continuous improvement across development and operations.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish **identity proofing, authentication, federation, provisioning, and authorization**; delineate responsibilities between the IdP and applications.
2. Describe OIDC/SAML login flows, trust boundaries, and critical validations on the message-receiving side.
3. Evaluate how an IdP manages identities, authentication methods, sessions, keys, claims, MFA, account recovery, and personnel lifecycles.
4. Define security assurance requirements, positive/negative tests, evidence, and effectiveness statuses for IdP integrations.
5. Analyze incidents, vendor dependencies, cross-tenant privileges, logout/revocation, and residual risk decisions within proper authority.

## 2. Boundaries: what does an IdP prove, and what does it not prove?

### 2.1. Five easily confused concepts

| Concept | Question answered | Example | Responsibilities to separate |
| --- | --- | --- | --- |
| **Identity proofing** | How accurately does the registered identity correspond to the real entity? | Verifying new hires via HR records/onboarding workflow. | Identity source, sponsor, or proofing provider. |
| **Authentication (AuthN)** | Does the current subject prove authority to use the identity? | Passkey/MFA, session verification, and result issuance. | IdP/authenticator and verifier. |
| **Federation** | From which provider and for which app can the receiving system trust auth results? | OIDC ID token or SAML assertion. | IdP and receiving app (RP/SP), trust relationship. |
| **Provisioning/lifecycle** | How are accounts, groups, and attributes created/edited/revoked? | User sync, SCIM, JML from HRIS. | HR source, IdP/directory, target applications. |
| **Authorization (AuthZ)** | What is this identity permitted to do on a specific resource? | Tenant A user can view record A but cannot download record B. | App/resource server, business and data policies. |

**Successful login does not equal sufficient permissions.** The IdP can supply a trustworthy identity, yet reading, writing, exporting CSVs, and approving payments require permission checks **where the action executes**, based on the resource and current context. If a system relies on the IdP to emit groups or attributes, the app must still establish **which claims are trusted, fresh, and meaningful within the tenant/role context**.

### 2.2. Identity assurance differs from strong passwords

Identity assurance is the level of confidence a system can place in:

- **Registration and identity binding:** who gets an account created and to which organization/tenant are they bound?
- **Authentication strength:** how control over identity is proven; resisting phishing, device loss, and account takeover attacks.
- **Federated linkage:** do authentication results arrive from the right provider, for the right app, and for the right session?
- **Lifecycle consistency:** are departing users, role changers, service accounts, and temporary privileges updated on time?
- **Operational evidence:** are controls genuinely functioning on the current configuration/build?

A system using MFA that lets support swap emails/re-register factors without adequate verification can still suffer takeover via **account recovery**. A system with strong authentication that maps accounts by self-declared email without tenant checks still risks data hijacking.

### 2.3. Parties in the architecture

| Role | Common terms | Primary role |
| --- | --- | --- |
| **End user / subject** | User, principal | Subject logging in and requesting services. |
| **Identity Provider** | IdP, OpenID Provider (OP) in OIDC | Authenticates and issues assertions/ID tokens per protocol and policy. |
| **Relying Party** | RP in OIDC, Service Provider (SP) in SAML | Consumes identity assertions/results to create app sessions. |
| **OAuth client** | Client application | Requests tokens or authorization per suitable OAuth flows. |
| **Authorization Server (AS)** | OAuth AS | Issues access tokens after executing appropriate authorization/auth flows. |
| **Resource Server** | Protected API | Receives access tokens and validates conditions before serving resources. |
| **Identity source** | HRIS, directory, customer tenant roster | Data source initiating/verifying identity lifecycles. |
| **Lifecycle/provisioning system** | SCIM client/server, IAM workflow | Synchronizes accounts, groups, and privilege changes. |

A single platform can act simultaneously as IdP, AS, and directory, yet **the RP, resource server, and risk owner retain distinct responsibilities**. Never treat the identity provider as the business access decision-maker for every API in the organization.

## 3. Typical architecture and trust boundaries

A multi-enterprise HR SaaS system may connect each enterprise's IdP via federation, using an application tier to establish sessions and guard database resources.

```mermaid
flowchart LR
    U["Tenant A User"] --> B["Browser / application"]
    B -->|"Login request"| RP["HR SaaS: RP / OIDC client"]
    RP -->|"Redirect with flow state/nonce/PKCE"| IDP["Tenant A's IdP"]
    IDP -->|"Authenticate, MFA per policy"| U
    IDP -->|"Appropriate federation result"| RP
    RP -->|"App session / appropriate access token"| API["Backend and resource server"]
    API -->|"Verify tenant + object permissions"| DB[("HR records")]
    API --> LOG["Audit / detection"]
    HR["HRIS / Lifecycle source"] -->|"JML / provisioning"| IDP
    HR -->|"Appropriate provisioning"| RP
```

This diagram is an **architectural example**, not confirmation that any protocol or control is implemented. Boundaries requiring inspection include:

1. **Browser ↔ RP:** safe redirects, sessions, cookies, login controls, and preventing CSRF/login mix-up.
2. **RP ↔ IdP:** trust relationship, issuer, client, endpoints, metadata, keys, signatures, and lifetimes.
3. **IdP ↔ HR source:** who creates/disables identities, tenant attributes, and contract status.
4. **RP ↔ API:** token types, audiences, lifetimes, separating authentication from access permissions.
5. **API ↔ resources:** **per-object** permission checks and right-tenant data sources, never trusting client-supplied IDs.
6. **Logs/monitoring:** are authentication, policy edits, and sensitive events captured completely and protected?

### 3.1. Establishing trust relationships before accepting tokens

The RP must know **which IdP is trusted for which tenant**. This typically includes **issuer/metadata endpoints, client registrations, redirect URIs, keys/certificates, protocols, allowed algorithms, claim contracts, and operational responsibilities**. An IdP URL received via a user's query parameter **is not a trust configuration**.

Specifically in multi-tenant federation, prevent users from binding an IdP they control to another's tenant merely by claiming an email domain or tenant ID. Establishing federation relationships requires **authorized tenant owner** confirmation, change history, and adherence to organization-approved domain/tenant onboarding policies.

## 4. Protocols and technologies related to IdPs

| Technology | Primary role | Common components/evidence | Warning to remember |
| --- | --- | --- | --- |
| **OpenID Connect (OIDC)** | Identity layer atop OAuth 2.0 enabling RPs to verify user authentication. | Issuer discovery, client registration, ID tokens, auth codes, scoped userinfo. | ID tokens are for RPs, **not access tokens for APIs**. |
| **OAuth 2.0** | Authorization framework letting clients access resources per grants. | Authorization codes, access tokens, scopes, token endpoints. | OAuth 2.0 **alone is not a user identity login protocol**. |
| **SAML 2.0** | XML assertion-based federation between IdP and SP. | Metadata, issuers, assertions, signatures, audience/recipient, lifetimes. | Must verify signatures and assertion context, avoiding mere XML parsing. |
| **SCIM 2.0** | Synchronizes identities, groups, and account lifecycles across systems. | User/Group APIs, provisioning/deprovisioning logs. | SCIM does not prove login sessions were revoked across every app. |
| **FIDO2/WebAuthn** | Public-key authentication bound to RP origin; can support phishing-resistant auth. | Credential registration, challenge/response, authenticator metadata/attestation per policy. | Does not replace recovery, device lifecycle, and account-linking controls. |
| **LDAP/Directory** | Stores/looks up identities and groups; may participate in enterprise auth. | Directory entries, group memberships, sync logs. | Does not equate to having safe OIDC/SAML federation. |
| **MFA / step-up** | Demands extra factors or heightened assurance for high-risk actions. | Authentication events, policy mappings, context and factors used. | "Has MFA" is insufficient if enrollment/recovery or bypass paths are weak. |

**Implementing everything is unnecessary.** Select based on user model, applications, federation methods, risk, obligations, and operational capability. A B2B SaaS may support OIDC for modern apps and SAML for legacy enterprise SSO, yet must test/assess each integration separately without assuming the two protocols behave identically.

## 5. Accounts from creation to revocation: identity sources and lifecycle

### 5.1. Identity proofing and onboarding

When creating accounts, answer **who holds authority to confirm a person belongs to a specific organization and tenant?** For internal employees, info may originate from governed HR systems. For enterprise customers, tenant owners and approved invite/provisioning mechanisms may serve as authoritative sources.

Risks:

- Registrants self-enter emails of another organization and gain tenant assignment without verifying ownership.
- Two accounts from different organizations merge merely due to matching display emails.
- An old account is reused after a former person's name/email is reassigned.
- Users bind external social logins to high-privilege accounts without verifying commensurate assurance.

**Evidence:** onboarding rules, authoritative sources, `issuer` and `subject` links, assigned tenants, approvers, account creation events, and tests against identity misbinding.

### 5.2. Using stable identifiers

In OIDC, the **`iss` + `sub`** pair typically identifies a user at the RP, provided the issuer is trusted and subjects follow the provider's contract. Emails, usernames, or phone numbers can **change, be recycled, or lack sufficient verification**, so avoid using them alone as global identity keys for sensitive decisions.

For example, two IdPs may issue `sub = "123"` to two distinct people; the RP must not merge them just because `sub` collides. Conversely, someone with the same email switching organizations may require handling as a **new identity/tenant relationship** via an approved account-linking flow.

### 5.3. Joiner – Mover – Leaver (JML)

| Event | Controls needed | Suitable evidence |
| --- | --- | --- |
| **Joiner** | Create accounts only from valid sources/approvals; grant minimal roles and right tenant. | HR/vendor/tenant requests, provisioning logs, effective roles. |
| **Mover** | Revoke old role privileges, grant new ones, check conflicts/segregation of duties. | Change records, before/after entitlements, reviewers, and effective dates. |
| **Leaver** | Revoke accounts/sessions/tokens/credentials per type and policy, including local accounts. | Deprovision outcomes, session/token handling, effective access tests. |
| **Guest/vendor expiry** | Scope to assignment/contract and review upon expiration. | Sponsors, expirations, revocation evidence, and remaining access paths. |
| **Service/workload identity** | Assigned owner, scope, secret/role lifecycles, and revocation rules. | Workload inventories, IAM policies, rotation/revocation tests. |

**A SCIM "user disabled" result does not prove all access vanished.** If the app keeps local roles, sessions/cookies, or valid unrevoked tokens under applicable mechanisms, inspect real effective access.

### 5.4. Synchronization and source drift

Inspect paths from **HRIS → directory → IdP → provisioning → apps/APIs**. Out-of-sync updates can cause:

- Termination occurs yet webhooks fail and never reach the application.
- Group membership changes yet active tokens keep carrying old claims.
- IdP disables an account while an app retains an active separate local user.
- A department creates unapproved service accounts lacking sponsors.

Assurance requirements must address **latency, retries, dead-letter handling, reconciliation, and sync failure detection**, not just "SCIM is integrated."

## 6. Authentication at the IdP: methods, MFA, recovery, and step-up

### 6.1. Authentication capability and risk

Design policies around asset sensitivity, takeover consequences, access conditions, and applicable obligations. An app serving public info and an app approving money transfers warrant different authentication requirements.

| Component | Objective | Conditions/evidence to evaluate |
| --- | --- | --- |
| **Authenticators** | Subject proves control over identity. | Enrollment, actual methods, takeover resistance, and revocation. |
| **MFA** | Limits impact if one factor is exposed. | Mandatory policies, paths exempt from MFA, per-event evidence. |
| **Phishing-resistant authentication** | Reduces users being tricked into sending auth outputs to fake sites. | Methods and right RP/origin binding, recovery/bypass paths. |
| **Step-up** | Elevates authentication level for high-risk actions. | Trigger conditions, auth freshness, events, and bypass tests. |
| **Session management** | Binds sessions to appropriate contexts and lifetimes. | TTL, idle timeouts, cookie security, logout, and session invalidation. |
| **Account recovery** | Restores legitimate access without creating takeover backdoors. | Verification workflows, approvals, audits, alerts, and fraud tests. |
| **Authenticator lifecycle** | Registration, replacement, lost devices, disabling. | Events, decision-makers/sources, blocking unauthorized self-registration. |

Do not treat all MFA equally. Some forms resist phishing and bind tightly to exact websites/resources better than one-time codes. Selecting assurance levels must rest on **authentication properties and risk models**, not just how many UI prompts appear.

### 6.2. Recovery is part of the authentication control

Suppose an IdP uses passkeys yet lets users reset authentication factors by phoning a support agent who checks insufficient authority. Weak recovery paths can **bypass strong login mechanisms**.

When reviewing an IdP, inspect: adding new factors, swapping devices, account locks, emergency support, suspicious events, out-of-band notifications, and support staff rights. **Never publish recovery bypass instructions** in broadly distributed docs; express tests at the level of security criteria and expected behavior.

### 6.3. Step-up differs from authorization

Changing a payroll account may require **recent reauthentication** via an appropriate method. However, step-up only increases confidence in **who is acting**; the application must still verify **whether that person has permission to edit that account/resource** and holds valid approval state.

## 7. OIDC: understanding the flow and what must be verified

Common web integrations use the **Authorization Code Flow** with PKCE per suitable client model. Once the RP starts a login session, the browser redirects to the IdP; the IdP authenticates and returns an **authorization code**; the client exchanges the code per protocol to receive tokens. Specific details vary by client type, configuration, and protocol version.

```mermaid
sequenceDiagram
    participant U as User browser
    participant RP as RP / OIDC client
    participant OP as IdP / OpenID Provider
    participant API as Protected API
    U->>RP: Initiate login
    RP->>RP: Generate state, nonce, and PKCE per flow
    RP-->>U: Redirect to authorization endpoint
    U->>OP: Login/MFA per policy
    OP-->>U: Redirect back to RP with code + state
    U->>RP: Authorization response
    RP->>RP: Validate state and login context
    RP->>OP: Exchange code, verify client/PKCE
    OP-->>RP: ID token and scoped tokens
    RP->>RP: Verify issuer, audience, signature, time, nonce
    RP-->>U: Establish appropriate app session
    RP->>API: Request with valid access token when needed
    API->>API: Check token, privileges, and resources
```

### 7.1. Objects not to be confused

| Object | Intended recipient/meaning | Should not be used to |
| --- | --- | --- |
| **Authorization code** | Temporary value exchanged for tokens per flow and client rules. | Do not use as API access token or store long-term. |
| **ID token** | OIDC assertion about authentication event and identity, issued for the **RP/client**. | Do not substitute for access tokens toward APIs outside its audience. |
| **Access token** | Grants resource access per issuer, audience, scopes/claims/contract. | Do not use to claim a user underwent a specific proofing level unless the token asserts it. |
| **Refresh token** | Mechanism to obtain new tokens when permitted, protected per client type and lifecycle policy. | Do not place in URLs, logs, or unauthorized storage. |
| **Application session** | Internal session after verifying IdP outcomes, with own timeouts and controls. | Do not assume IdP logout automatically ends all app sessions. |

**Access tokens can be JWTs or opaque tokens.** Resource servers must validate them appropriately (e.g., JWT validation or introspection where required), never merely parsing JSON or checking if strings look like JWTs.

### 7.2. Critical checks at the RP

- **Issuer (`iss`):** must match the registered trusted provider for the session/tenant; never pick issuers arbitrarily from user input.
- **Audience (`aud`):** token issued for exact client/resource per contract. For multi-audience or `azp` cases, follow protocol rules and applicable configs.
- **Signatures/algorithms:** verify with permitted keys/algorithms from the right issuer; never trust algorithm choices or key URLs steered by unverified token headers.
- **Timestamps (`exp`, `nbf`, `iat` where applicable):** check validity with bounded clock skew; never accept expired tokens arbitrarily.
- **`nonce`:** verify binding of authentication outcome to initial request as required by OIDC flows; `state` binds authorization responses to sessions to block spoofing/mix-up.
- **Redirect URIs and code flows:** allow only exact pre-registered redirect URIs per protocol rules; use PKCE and protect codes/sessions.
- **Token type and context:** block ID tokens from acting as access tokens; block tokens meant for other clients/resources.
- **Session and claims mapping:** use verified identity, map tenants via app-governed bindings, restrict rights if claims are missing or untrusted.

This is a **design control checklist**, not a substitute for detailed protocol and library specs. Use maintained OIDC/OAuth libraries rather than writing custom parsers or validators relying on simple string checks.

### 7.3. A systemic design flaw

Suppose an RP connects multiple enterprise IdPs. The app receives a validly signed ID token yet **fails to bind the verified issuer to the tenant the user is logging into**. An IdP configured for another tenant must not have authority to assert identities or admin groups for the target tenant.

**Design fix:** trust relationships and `(issuer, subject) → local principal → tenant membership` mappings must be controlled, avoiding auto-assigning tenants by email or request parameters; test cross-IdP logins, wrong-audience/issuer tokens, and unauthorized account linking.

## 8. SAML 2.0: assertions and Service Provider checks

An enterprise system may use SAML federation: the **SP** requests/receives login responses; the **IdP** issues signed SAML assertions per config; the SP validates them and creates app sessions.

| Design control | Verification question | Evidence/test |
| --- | --- | --- |
| **Metadata and trust anchor** | Does SP hold accurate trusted IdP certificates/keys and entity IDs? | Approved metadata, rotation runbooks, runtime config. |
| **Signature validation** | Are signatures on the exact decision-driving data valid and bound to the right assertion/response? | Tests rejecting tampered assertions or invalid signatures. |
| **Issuer/Entity ID** | Does assertion come from an IdP registered for this app/tenant? | Tests rejecting mismatched issuers and other IdPs. |
| **Audience restriction** | Is the assertion issued specifically for this SP? | Tests with assertions meant for another SP. |
| **Recipient/Destination** | Did response/assertion arrive at the exact endpoint and recipient per flow? | Tests with invalid endpoints or recipients. |
| **InResponseTo/flow binding** | Does response correlate to the active login request when required by flow? | Replay/mismatched-request tests. |
| **Conditions/SubjectConfirmation** | Is assertion unexpired with valid time/method conditions? | Expired, premature, or wrong-condition tests. |
| **Identifier/attributes** | Are NameID/attributes stably mapped to right tenant/roles? | Cross-tenant user or untrusted attribute tests. |
| **Replay protection** | Can the same assertion/response be accepted repeatedly against rules? | Controlled replay tests, detection logs. |

**Seeing an XML `"signed"` attribute is insufficient.** The SP must validate signatures and consume **the exact authenticated assertion/response** per library/protocol, avoiding mismatches between signed XML nodes and nodes actually read by app code.

Some SAML deployments allow **IdP-initiated login**. Session and request binding differ from SP-initiated flows; if supported, assess login CSRF/mix-up risks, tenant mapping, and anti-replay controls under an approved design. Never assume both flows carry identical assurance.

## 9. Token, session, and key lifecycles: easy sources of false trust

### 9.1. Token validation at the exact receiver

Validation isn't just the RP's job. **Every API/resource server** needs token protection and matching permission decisions. For JWT access tokens, verify **issuer, signature, expiration/not-before, right audience, token type/scopes, and contracted claims**. For opaque tokens, use valid verification like introspection when designed.

A validly signed token issued for a payments API **does not automatically grant access to an HR records API**. Audience and authorization policies are distinct, equally necessary controls.

### 9.2. Key rotation and JWKS

IdPs rotate signing keys. Receivers must:

- Trust only **keys/metadata from registered issuers** via supported mechanisms.
- Manage key caching, refreshes, and availability when the IdP is briefly unreachable, without silently accepting unknown keys.
- Test old → new key transitions and incident key revocations, considering live sessions/tokens.
- Separate production/test environments and trust-config edit rights.
- Log metadata/key changes appropriately without logging secret keys.

Never fetch a key URL declared inside an unverified token to decide trust. Use **protocol-vetted libraries and configured trust anchors**.

### 9.3. Sessions and logout/revocation

Logging out at the IdP, revoking refresh tokens, expiring access tokens, and clearing RP session cookies **are not always the same event**. Design must define:

| Event | Assurance question |
| --- | --- |
| User logs out of app | Does RP session end, cookie invalidate, and do backend tokens stop working? |
| Logout at IdP | Which apps receive logout notices/awareness? Are lingering sessions bounded? |
| User disabled | IdP blocks new auth; how are current sessions, API tokens, and local rights handled? |
| Privileged role revoked | Active tokens hold stale role claims; do resource servers check fresh state when needed? |
| Token exposed | Are revocation/TTL-limiting mechanisms, logs, detection, and response ready? |
| Third party outage | Do valid sessions continue under clear rules, or is access halted safely? |

**Shortening TTLs limits exposure windows yet impacts operations and UX.** Decisions must align with risk appetite, token/session types, revocation capability, and business needs; no single duration fits all applications.

### 9.4. Cookies and browsers

Web apps issuing sessions must verify cookie flags such as **Secure, HttpOnly, and contextual SameSite**, CSRF defenses, session fixation, lifetimes, and redirect protections. These complement IdP authentication; never assume the IdP solves RP-side session security.

## 10. Multi-tenant boundaries: which IdP represents whom?

In B2B SaaS, each tenant may bring its own IdP for employee logins. This raises specific questions:

1. **Who can configure an IdP for a tenant?** Only verified, authorized tenant owners may edit issuers/certificates/metadata.
2. **Which tenant is each IdP trusted for?** Never let IdP A outcomes place users into Tenant B.
3. **How are principals identified?** Use stable issuer/subject identifiers; avoid relying arbitrarily on global emails.
4. **What do group claims mean?** Customer A's `Admins` group does not mean platform-wide admin; enforce authoritative mappings.
5. **When IdPs change tenants/domains/metadata:** Are reviews, confirmations, rollbacks, and cross-tenant tests run?
6. **Can customers use both SSO and local logins?** Establish clear policies for login paths, MFA/recovery, support accounts, and bypass risks.
7. **When a user belongs to two tenants:** Privileges and resources must stay context-isolated; never merge rights arbitrarily.

### 10.1. Identity mapping pattern

A logical pattern:

```text
Federated identity key:
    verified_issuer + stable_subject

Local identity binding:
    federated_identity_key -> local_principal_id

Tenant membership:
    local_principal_id + tenant_id -> allowed_roles/scopes

Resource decision:
    authenticated_principal + active_tenant + resource
        -> policy evaluation -> allow / deny
```

Mappings must be created by trusted workflows with history and authoritative provenance. **Never trust client-supplied `tenant_id`** as permission evidence; verify every data request against trusted identity sources, memberships, and target objects.

### 10.2. Flawed federated account linking scenario

An Enterprise A user shares an email with a legacy local account in Tenant B. If the app **auto-merges accounts solely by email**, the user gains unintended privileges. Controls must mandate identity linking through approved workflows with oversight, testing **different issuers, changed emails, unverified emails, colliding names, and users switching organizations**.

## 11. Identity providers in distributed architectures and machine accounts

User IdPs differ from issuing identities for workloads:

- **Human federation:** user login results via OIDC/SAML/SSO, paired with sessions and MFA/recovery policies.
- **Service-to-service identity:** workloads or service accounts using credentials/tokens per suitable flows, requiring scopes, audiences, and machine lifecycles.
- **CI/CD identity:** pipelines/runners needing artifact, deploy, and secret access without uncontrolled standing admin rights.
- **Privileged identity:** PIM/PAM, JIT, and emergency access requiring reviewers, lifetimes, monitoring, and post-reviews.

Never impose **human UI MFA** on every service-to-service call; use architecture-fitting workload identity/credential models with lifecycle and privilege governance. A **client credentials access token** represents a client/service within authorized scope and **must not impersonate an end-user identity** absent explicit delegation mechanisms.

### 11.1. Preserving actor context across multi-service delegation

Suppose a user triggers an export, the API enqueues a background job, and the job uses a service identity to fetch data. Distinguish:

- **Actor (initiator):** authenticated user/tenant originating the request.
- **Execution identity:** service/job actually querying databases/storage.
- **Authorization context:** data scope permitted for the job per checked decisions.

Audits may need both actor and service identity, without logging raw tokens. If a job uses broad service privileges while **failing to enforce limits from the approved request**, users can trigger unauthorized exports despite valid IdP logins.

## 12. Designing IdP controls: from risk to acceptance criteria

| Control ID | Risk scenario/objective | Control design | Verifiable criteria |
| --- | --- | --- | --- |
| **IDP-01** | Unapproved IdP logs into another tenant → confidentiality breach. | Approved issuer/tenant/client registry; onboarding with owner. | Out-of-tenant issuers rejected; trust edits require approvals. |
| **IDP-02** | Forged/wrong-app/expired tokens accepted. | RP/API validates tokens and claims per protocol, audience, and time. | Negative signature/issuer/audience/time/token-type tests all rejected. |
| **IDP-03** | Email/subject misbinds accounts. | Approved `(issuer, subject)` mapping; controlled account linking. | Duplicate-email/different-issuer tests do not grant wrong access. |
| **IDP-04** | User account hijacked via MFA enrollment/recovery. | Auth policy, verified enrollment/recovery, logs, business step-up. | Unauthorized factor-change tests denied; reviewer evidence exists. |
| **IDP-05** | Departed staff retain access. | JML/SCIM/reconciliation, sessions/tokens handled per policy. | Disable/revoke effective at RP/APIs under defined conditions. |
| **IDP-06** | Group claims grant overly broad privileges. | Per-tenant role mapping, least privilege, access reviews, and SoD. | Underprivileged users fail sensitive actions despite valid tokens. |
| **IDP-07** | Key rotation breaks logins or trusts untrusted keys. | Trust anchors, JWKS/certificate rotation, failure behaviors. | Rotation drills run; wrong-key tokens rejected and recovery verified. |
| **IDP-08** | Account takeovers or policy changes go undetected. | Auth/audit events, alerts, triage, response. | Synthetic events reach on-call per procedure with adequate data and no secret leaks. |
| **IDP-09** | IdP outage disrupts entire service or causes fail-open. | HA/DR, session controls, authorized degraded modes. | Dependency timeout/outage tests; sensitive auth never skipped. |
| **IDP-10** | Overprivileged workload identities/tokens. | Per-service scoping, credential lifecycles, owners, and monitoring. | Services cannot call APIs outside audience/scope; secrets controlled. |

These IDs are **illustrative internal control catalog identifiers**, not industry standard codes. In practice, attach risk IDs, requirements, environments, builds, owners, verification methods, and history.

### 12.1. Design effectiveness vs. operating effectiveness

A diagram reading "Validate JWT" is only **intended design**. Library configurations specifying issuer/audience are **implementation evidence**. Only with appropriate **tests, runtime configs, and operational observations** is there basis to assert controls operate effectively within the assessed scope.

### 12.2. Dependency chains never to ignore

```mermaid
flowchart TD
    SSO["CTRL-SSO: RP consumes federation outcome"] --> TRUST["IdP trust registry / issuer / keys"]
    SSO --> VALID["Token / SAML assertion verification"]
    AUTHZ["CTRL-AUTHZ: tenant and resource rights"] --> SSO
    AUTHZ --> MAP["Trusted account + role mapping"]
    LIFECYCLE["CTRL-JML: lifecycle revocation"] --> HR["Authoritative HR / tenant sponsor"]
    LIFECYCLE --> SYNC["Provisioning / SCIM / App state"]
    DETECT["CTRL-DETECT: identity risk detection"] --> LOG["Auth + provisioning + app audit logs"]
    DETECT --> OPS["On-call and response playbooks"]
    REC["CTRL-REC: login continuity/recovery"] --> KMS["Key / certificate availability"]
    REC --> DR["IdP/provider DR and runbooks"]
```

If most controls share a dependency on **one IdP** or key vault, that creates a common point of failure. However, **an IdP outage does not automatically cause a data leak**: if the RP fails closed, confidentiality holds while availability drops. Document failure modes, fallback conditions, and evidence rather than treating controls as fully independent layers.

## 13. Test plans and evidence for IdP integrations

### 13.1. OIDC/federation test suite

| Test ID | Scenario | Expected outcome | Evidence to retain |
| --- | --- | --- | --- |
| **T-SSO-01** | Valid user logs into right tenant/issuer/client. | Login succeeds with accurate local principal and tenant. | Issuer/client mappings, synthetic test identity, version, timestamp. |
| **T-SSO-02** | Token with invalid signature or untrusted key. | Rejected; no session/privileges created. | Negative test, expected/actual, build. |
| **T-SSO-03** | Wrong `iss` or valid issuer of another tenant. | Rejected for target tenant. | Issuer–tenant registry and cross-tenant tests. |
| **T-SSO-04** | Wrong `aud` or ID token used as API access token. | Rejected at the right component. | RP/resource server tests, policy/token type. |
| **T-SSO-05** | Expired token, future `nbf`, or mismatched state/nonce where applicable. | Rejected per rules and protocol context. | Synthetic test data, timestamp checks, request correlation. |
| **T-SSO-06** | Auth response redirects to unregistered URI. | Rejected, no unauthorized session created. | Client registration, negative responses. |
| **T-SSO-07** | Same email from two different issuers or changed email. | Does not mismerge local principals and tenants. | Mapping records, account-linking tests. |
| **T-SSO-08** | Valid user lacking permission reads another tenant's record. | AuthN passes; API AuthZ denies unauthorized resource. | Resource-level negative tests. |
| **T-SSO-09** | IdP timeout or temporary service outage. | RP/API handles per approved fail-safe and availability plan. | Controlled fault injection, logs, and recovery. |
| **T-SSO-10** | Key/certificate rollover per approved procedure. | Valid tokens verified cleanly; wrong-key tokens rejected. | Rotation plans, runtime metadata, outcomes. |

Never use real production access tokens or customer data as test fixtures. Create scoped synthetic identities in **authorized environments**; changing production IdPs/keys or inducing outages requires plans, approvals, and rollback procedures.

### 13.2. SAML test suite

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **T-SAML-01** | Valid assertion from registered IdP for exact SP. | SP establishes right principal and scoped session. |
| **T-SAML-02** | Tampered signature or assertion content mismatching signed node. | Rejected; no privileges granted from unverified data. |
| **T-SAML-03** | Wrong audience/issuer/recipient. | Rejected without misbinding tenant or SP. |
| **T-SAML-04** | Expired, replayed assertion, or flow-mismatched response. | Rejected per applicable policy/protocol. |
| **T-SAML-05** | Planned certificate rotation or old key revocation. | Trust/distrust behavior matches transition. |
| **T-SAML-06** | NameID/attribute mapping altered. | Does not auto-grant elevated rights; clear migration/review. |

### 13.3. Lifecycle, MFA, and recovery tests

- **JML:** create employee, swap roles, leaver; reconcile IdP, RP/local accounts, cloud/API scopes, sessions/tokens per design.
- **Service identities:** check ownerless accounts, overly broad tokens, missing expiries, or credentials still usable post-revocation.
- **MFA/recovery:** test login paths, factor enrollment/edits, recovery, step-up, and support privileges per criteria; verify audits omit secrets.
- **Privileged accounts:** test eligible/active roles, lifetimes, temporary approvals, break-glass, and post-reviews.
- **Detection:** emit valid synthetic auth events; trace events to alerts and on-call responders.
- **Availability:** test IdP outages and lost keys/metadata in controlled environments.

### 13.4. Separating "having logs" from "effective control"

Login logs only prove events were recorded within that scope. They do not prove authentication policies are strong, claims are validated accurately, or on-call teams can respond. Detective controls require **signal → rule → alert → responder → reaction and trace**.

## 14. Identity Assurance evidence package for auditors

### 14.1. Minimum components

| Evidence ID/type | Content | Proves | Limitations |
| --- | --- | --- | --- |
| **EV-TRUST** | Issuer registry, tenant mappings, IdP registrations, and approvals. | Trust relationships defined/governed. | Does not prove RP runs right config. |
| **EV-DESIGN** | Data flows, security requirements, threat model, token/claim contracts. | Design considers risk paths and objectives. | Does not prove runtime. |
| **EV-CONFIG** | RP/SP/AS configs, runtime trust anchors, protocol versions. | Configuration state in tested build/environment. | Insufficient to prove user behavior. |
| **EV-TEST** | OIDC/SAML positive/negative tests, issuer/audience/tenant/flows. | Pass/fail behavior in tested cases and deployment. | Does not cover unassessed scenarios. |
| **EV-AUTH** | Versioned auth/MFA/recovery/step-up events and policies. | Observed events/policies during period. | Does not prove user proofing or API authorization. |
| **EV-JML** | HR/provider sources, SCIM logs, deprovisioning, and after-states. | Lifecycle changes and outcomes at checked sources. | Local accounts/sessions still need checks. |
| **EV-REVIEW** | Access reviews, entitlements, reviewer decisions, PAM records. | Privilege necessity reviewed within scope. | Does not replace resource-level authz tests. |
| **EV-DR** | Provider evaluations, HA/DR/rotation drills, support and escalations. | Availability/recovery assumptions assessed and tested. | Does not prove all provider outage scenarios. |
| **EV-ACTION** | Findings, owners, deadlines, fixes, retests, and risk decisions. | Traceable remediation closure. | Closed tickets alone fail without tests. |

Every evidence ref should cite **source, asset, in-scope issuer/client/tenant, version or commit, environment, timestamp, executor/tool, expected/actual, and limitations**. Materials containing sensitive user identities, trust diagrams, metadata, and unfixed flaws must be safeguarded per policy; never put refresh tokens or secrets into reports.

### 14.2. Evidence quality

Minimum checks:

1. **Completeness:** are in-scope IdPs/tenants/clients/APIs and accounts complete?
2. **Accuracy:** do configs and permission groups reflect effective state rather than planned docs?
3. **Freshness:** does evidence remain representative after issuer, key, IdP, tenant, or build edits?
4. **Authenticity/integrity:** who extracted/reviewed it, edit history, and trusted provenance?
5. **Traceability:** do findings link to tests, controls, risks, and decisions?
6. **Independent verification:** for high risk, are reviewers/testers sufficiently independent from implementers when required by policy?

A screenshot reading "MFA enabled" is point-in-time configuration evidence; **it does not prove recovery cannot bypass MFA**, nor that all tenants or flows share identical policies.

## 15. Case study: integrating two enterprise IdPs into an HR SaaS

**Hypothetical context:** an HR SaaS product serves Tenant A and Tenant B. Both use SSO, yet **two separate enterprises manage their respective IdPs**. SaaS stores employee records, payroll, and CSV exports; a support account is permitted access per approved tickets. Several service accounts execute batch exports.

### 15.1. Risk catalog

| Risk ID | Scenario | Security objective | Related controls |
| --- | --- | --- | --- |
| **R-ID-01** | Tenant A IdP token mis-mapped by RP to Tenant B. | Confidentiality and tenant isolation. | Issuer–tenant trust, stable subject mapping, API authorization. |
| **R-ID-02** | API accepts token meant for another client/resource. | Confidentiality/integrity. | Audience/type/scope validation at exact resource server. |
| **R-ID-03** | Departed user retains local account or active session/API token. | Confidentiality, accountability. | JML, SCIM, revocation/session controls, effective-state tests. |
| **R-ID-04** | Support staff hijacks account via weak recovery. | Confidentiality/integrity. | Recovery policy, MFA, step-up, audits, and support limits. |
| **R-ID-05** | IdP/key service fails ahead of payroll run. | Availability. | HA, key rotation, fail-safes, runbooks/DR. |
| **R-ID-06** | Service identity can export data across multiple tenants. | Confidentiality. | Least privilege, job authorization context, access reviews. |
| **R-ID-07** | Unapproved trust metadata edit makes RP trust rogue issuer. | Confidentiality/integrity. | Config change control, trusted issuer registry, and monitoring. |

### 15.2. A mixed assessment run

Suppose the team observes:

| Check | Hypothetical observation | Accurate status |
| --- | --- | --- |
| User A logs in via IdP A. | Login succeeds and binds Tenant A. | **Pass in this positive case**, not yet concluding tenant isolation. |
| Token with issuer A sent to Tenant B binding flow. | App matches email and creates Tenant B local session. | **Fail – account/tenant binding**. |
| Records API receives ID token from client instead of access token. | An endpoint still serves data for that token. | **Fail – token type/audience contract** if endpoint shouldn't accept it. |
| Departed user disabled in IdP. | IdP blocks new logins; local session continues until expiry per current design. | **Partially effective / residual risk**; must compare against leaver thresholds and session policies. |
| T-SSO negative cases in staging. | Issuer and audience tests pass on tested build. | **Pass in staging scope**, not automatically true in production. |
| Key rotation. | No drill run on new IdP config yet. | **Implemented/unverified**; needs testing and fallback plans. |

**Key point:** proving IdP A authenticates User A properly cannot mask **the RP assigning Tenant B permissions**. In an assurance chain, authentication can pass while **federation mapping or authorization controls fail**.

### 15.3. Prioritized remediation actions

1. **R-ID-01:** block invalid tenant assignment paths; fix mappings via trust registry and durable identity keys; run cross-issuer/tenant/account-linking tests with synthetic data.
2. **R-ID-02:** configure APIs to accept only contracted token types, issuers, audiences, and scopes; test rejection of out-of-context ID/access tokens.
3. **R-ID-03:** define explicit leaver/session timeframes and effectiveness rules; test across IdP, RP, local accounts, and tokens/permissions in scope.
4. **R-ID-05:** prepare key rotation and outage plans, testing recovery times/login continuity against approved targets without falling back to fail-open.
5. **R-ID-06:** assign service account owners, bound permissions by workload and tenant; test API exports/jobs/storage.

If evidence indicates **real data was accessed without authorization**, trigger incident response, preserve evidence, and address obligations immediately without waiting for quarterly risk reviews.

### 15.4. Illustrative assurance conclusion

Rather than reporting "SSO works fine," write:

> Tenant A OIDC login functions within the tested scope, yet account/tenant mapping and one API endpoint fail token validation conditions. Post-leaver session control effectiveness still depends on token lifetimes and state; key rotation remains untested. There is insufficient evidence to conclude the product's overall IdP integration and access controls meet requirements. Findings require owners, exposure-reduction steps, deadlines, and retests before authoritative decisions.

## 16. Reusable IdP assessment record template

This is **YAML describing evidence and decisions**, not a runnable IdP config file or mandatory schema. IDs and names are fictional examples:

```yaml
assessment_id: "IA-HR-2026-Q4-08"
title: "Assurance review for HR SaaS federated IdPs"
service: "HR SaaS multi-tenant"
environment: "staging-and-production-review"
period: "2026-Q4"
method_version: "IDP-Assurance-Checklist-v1"
scope:
  tenants: ["tenant-A", "tenant-B"]
  identity_sources: ["customer-idp-A", "customer-idp-B"]
  protocols: ["OIDC"]
  applications: ["HR web RP", "HR API resource server"]
  principal_types: ["human", "service", "support"]
  exclusions: ["Does not cover all customer-side user account recovery"]
trust_relationships:
  - trust_id: "TRUST-A"
    tenant: "tenant-A"
    issuer_ref: "approved-issuer-A"
    client_registration_ref: "CLIENT-HR-A"
    owner_role: "Identity platform owner"
    approval_ref: "APPROVAL-TRUST-A"
controls:
  - control_id: "IDP-01"
    objective: "Issuer only represents approved tenant"
    design_status: "approved"
    implementation_status: "implemented"
    operating_status: "failed"
    test_refs: ["T-SSO-01", "T-SSO-03", "T-SSO-07"]
    evidence_refs: ["EV-TRUST-01", "EV-TEST-ISSUER-03"]
    finding_ref: "FINDING-IA-01"
  - control_id: "IDP-02"
    objective: "RP/API validates tokens per context"
    design_status: "approved"
    implementation_status: "implemented"
    operating_status: "failed"
    test_refs: ["T-SSO-02", "T-SSO-04", "T-SSO-05"]
    evidence_refs: ["EV-TEST-TOKEN-07"]
    finding_ref: "FINDING-IA-02"
  - control_id: "IDP-07"
    objective: "Safe key rotation and trust material"
    design_status: "approved"
    implementation_status: "implemented"
    operating_status: "unverified"
    evidence_refs: ["EV-ROTATION-PLAN-01"]
findings:
  - id: "FINDING-IA-01"
    risk_ref: "R-ID-01"
    action: "Fix identity binding and run cross-tenant negative tests"
    owner_role: "Engineering lead"
    verifier_role: "Security QA"
    status: "open"
  - id: "FINDING-IA-02"
    risk_ref: "R-ID-02"
    action: "Configure resource token validation and retest"
    owner_role: "API security owner"
    verifier_role: "Security QA"
    status: "open"
decision:
  risk_owner_role: "Product risk owner"
  conclusion: "not_ready_for_unrestricted_release"
  decision_ref: "DECISION-IA-08"
  residual_risk: "Requires reassessment after remediation verification"
review:
  triggers: ["Issuer change", "Tenant onboarding", "Incident", "Key rotation"]
  next_due: "Per approved schedule and risk level"
evidence_manifest_ref: "EV-MANIFEST-IA-08"
```

**Note:** `implementation_status: implemented` does not mean controls pass; two controls **failed** and one is **unverified**. Distinguish **design evidence, implementation evidence, and operating effectiveness evidence**, and never lower current residual risk merely because a fix is planned.

### 16.1. Traceability chain for a finding

```text
THREAT-T01    Tenant A user misbound into Tenant B
  RISK-R01    Employee records exposed across tenants
  REQ-ID-01   Trust only issuers authorized for that tenant
  CTRL-IDP-01 Registry and issuer + subject mapping
  CTRL-AUTHZ  Backend checks tenant and object permissions
  TEST-SSO03  Issuer A token cannot start Tenant B session
  EV-TEST03   Test outcomes, build, environment, time
  FIND-IA01   Fail: email-based tenant binding insufficient
  ACTION-01   Fix mapping, retest, verify effective access
  DEC-IA08    Risk owner/authorized party decides remaining risk
```

Recording linked IDs helps reviewers **trace from requirements to evidence and decisions**, rather than looking at a single "SSO compliant" label.

## 17. Java and Spring Security: application authentication boundaries

For Java backends, use **Spring Security and OAuth2/OIDC libraries maintained for the app's version**, with explicit issuer/trust configs and resource-level authorization. Never write custom JWT validators by splitting dots or decoding payloads.

### 17.1. Example checking tenant after token validation

The Java code below shows **authorization business logic** and avoiding trusting request-supplied tenants. `VerifiedPrincipal` here is an **object produced by token validation middleware and trusted issuer/subject-to-principal mapping**, not a DTO created from client headers.

```java
public final class TenantAuthorization {
    private final MembershipRepository memberships;

    public TenantAuthorization(MembershipRepository memberships) {
        this.memberships = memberships;
    }

    public void requireReadEmployee(
            VerifiedPrincipal actor,
            EmployeeRecord employee) {

        if (actor == null || employee == null) {
            throw new AccessDeniedException("Access denied");
        }

        // Record tenant comes from DB; actor tenant was mapped
        // from issuer + subject via trusted membership source.
        boolean allowed = memberships.hasPermission(
                actor.localPrincipalId(),
                employee.tenantId(),
                "employee.read");

        if (!allowed) {
            throw new AccessDeniedException("Access denied");
        }
    }
}
```

**Example limits:** this code assumes `VerifiedPrincipal` and `MembershipRepository` are properly implemented; it is not a complete buildable Spring Boot example. Real implementations must examine query methods, token validation, stale permissions/caches, race conditions, and protect every endpoint/list/export/download. **Client-supplied tenant IDs** must never serve as permission proof.

### 17.2. Framework-layer checks to include

- APIs accept **exact token types** and validate issuer, signature, lifetime, audience, and scopes per contract.
- OIDC clients/RPs manage auth flows and `state`/`nonce`/PKCE properly via libraries.
- Never put raw access/refresh tokens in HTTP logs, exception traces, or metrics labels.
- Logout/session endpoints enforce expiration, revocation, or re-verification policies when needed.
- Negative tests must cover **wrong issuer, wrong audience, expired, missing role, wrong tenant, and local accounts with colliding emails**.
- CI tests must tie to versions/builds; inspect runtime trust registries at deployment.

**Clear distinction:** token-validation middleware answers *is this identity/token trusted in this context?*, while the authorization service answers *what can that identity do on the requested resource?*. Both are essential when handling sensitive data.

## 18. Failure modes and IdP incidents

| Failure mode | Potential risk | Controls and tests |
| --- | --- | --- |
| **IdP outages/timeouts** | New logins fail; if RP fails open, data can leak. | Fail securely, approved availability modes, fault tests, rollback/DR. |
| **Token issuer/audience ignored** | Tokens from other contexts accepted as valid rights. | Negative validation tests, trust config reviews. |
| **Flawed JWKS/certificate rotation** | Login outages or trusting wrong keys. | Rotation drills, cache/rules, metadata checks. |
| **Claim/group mapping drift** | Admin rights or tenants misassigned. | Mapping contracts, change reviews, regression tests. |
| **Broken provisioning sync** | Departed users keep rights; new hires locked out. | Reconciliation, retries/dead letters, after-state checks. |
| **Account recovery abused** | Identity hijacked despite strong MFA. | Recovery controls, audits, anomaly triage, policy checks. |
| **Sessions/tokens outlive revocation** | Privileges linger across unwanted windows. | TTL/revocation design, testing IdP vs. RP vs. API effective access. |
| **Overbroad support or service identities** | Out-of-scope data reads/edits, huge blast radius. | JIT/least privilege, sponsors, access reviews, and negative tests. |
| **Audit pipeline stops** | Inability to detect/investigate promptly. | Event-to-alert tests, health monitoring, and on-call teams. |
| **IdP vendor changes policy unannounced** | Trust/MFA model no longer matches prior assumptions. | Supplier/change governance, periodic reviews, contracts, and evidence. |

### 18.1. Fail-open is not a standard solution for IdP outages

If the IdP is unreachable, a record-protecting API must not allow every request "to maintain uptime." Designs may permit already validly authenticated sessions to continue under **approved bounds and conditions**, or deny high-risk operations; verify expirations, revoked rights, detection capability, and availability targets. No single solution fits every service.

### 18.2. Suspected token or key exposure incidents

Response teams must scope provenance/exposure, evaluate active keys or tokens, preserve logs, block or revoke per procedures, and inspect which RPs/APIs trust affected trust material. Coordinate with the IdP provider, service owners, and data owners. **Do not wait for an audit cycle** if evidence points to active unauthorized access.

### 18.3. Supplier/shared responsibility

Vendor certifications or audit reports can supply evidence of **their operations within their assessed scope**, yet cannot prove your app checks `audience`, binds right tenants, configures valid roles, or revokes sessions fully. Separate:

- **Provider:** authentication service, provided policies, keys/metadata, and contractual operational support.
- **Identity platform owner:** tenant federation registration, MFA policies, provisioning integrations, keys, and change governance.
- **RP/API owner:** token validation, role mapping, sessions, resource authorization, and audits.
- **Risk owner:** approving treatments or accepting residual risk within authority.

## 19. RACI governance in Identity Assurance

The matrix below is an **educational example** requiring adjustment to each organization's hierarchy and scope. **R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed:

| Activity | Leadership (LD) | Product/Risk owner (PO) | Identity platform (ID) | App/API engineering (ENG) | Security/GRC (SEC) | QA/Assessor (QA) | Operations (OPS) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Establish assurance levels and risk thresholds | **A** | **R** | C | C | **R** | C | C |
| Approve IdP onboarding and tenant trust registry | I | **A** | **R** | C | C | C | C |
| Configure IdP authentication/MFA/recovery policies | I | C | **A/R** | C | C | C | R |
| Design RP token/claim validation and account mapping | I | C | R | **A/R** | C | C | C |
| Design and implement resource-level authorization | I | **A** | C | **R** | C | C | C |
| Execute JML/provisioning to applications | I | C | **A/R** | R | C | C | R |
| Test OIDC/SAML, tokens, sessions, and negative tenant cases | I | I | R | R | C | **A/R** | C |
| Assess assurance outcomes, evidence, and findings | I | C | R | R | **A** | **R** | C |
| Remediate IdP/config/runtime flaws | I | C | **A** | R | C | C | R |
| Accept residual risk within authority | I | **A** | C | C | **R** | C | C |
| Risks exceeding PO authority | **A** | **R** | C | C | **R** | C | C |
| Review program effectiveness and supplier dependencies | **A** | R | R | C | **R** | C | C |

In the resource authorization design row, **PO is A for requirements and business accountability**, while ENG is R for design/implementation; if an organization splits both activities, A may differ. **Never use RACI to implicitly grant engineering authority to accept business risks on its own.**

For high-privilege or high-risk scopes, reviewers/testers should remain adequately independent per requirements. If a small team wears multiple hats, enforce peer reviews, reproducible evidence, and proper approval authority.

## 20. Metrics: measuring IdP effectiveness without vanity numbers

| Illustrative KPI/KRI | Measurement method | Limitations to disclose |
| --- | --- | --- |
| **Federation trust coverage** | In-scope IdPs/clients/tenants with approved trust registration / total relationships needing checks. | Being registered does not mean token validation works. |
| **Protocol negative-test coverage** | Critical token/assertion test cases with passing outcomes / total mandatory cases defined. | APIs, issuers, and environments may have gaps. |
| **MFA/recovery policy coverage** | In-scope login/recovery paths with verified policies and evidence / total in-scope paths. | An "MFA on" checkbox does not prove recovery is safe. |
| **JML deprovision verified** | Leaver events with revocation/session-check evidence at target apps / total due events. | Disabled in IdP does not mean local accounts/sessions vanished. |
| **Unmapped or unowned identities** | Identities/privileges lacking owners or trusted bindings / total in-scope principals. | Low counts may reflect incomplete inventories. |
| **Privileged identity reviews** | Active/eligible privileged rights reviewed on time / total in-scope privileges. | Cannot measure out-of-scope support/break-glass paths. |
| **Token/key lifecycle findings** | Unretested or overdue findings on issuers, keys, audiences, sessions. | Closed tickets do not prove runtime compliance. |
| **IdP outage recovery** | Recovery time and fail-safe behavior in drills vs. approved targets. | One drill does not represent every provider outage. |
| **Detection-to-response** | Time from landmark auth event to detection, triage, and action. | Measures only observed events, missing out-of-scope false negatives. |
| **Exception aging** | Expired trust/role/recovery/session exceptions lacking decisions/verification. | Must never auto-renew silently over time. |

For example, a dashboard showing **"98% login success"** reveals nothing about **whether wrong-audience tokens are denied**, departed employees keep API access, or tenants are isolated. Identity assurance metrics must combine **authentication strength, federation accuracy, lifecycle, authorization, and operational evidence**.

## 21. Common mistakes when assessing IdPs

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Treating SSO = secure system. | Authorization, session, and tenant-mapping bugs persist. | Verify IdP, RP, API, and data access end to end. |
| Using OAuth 2.0 tokens as login proof regardless of context. | Conflates authorization and identity. | Use OIDC/federation per contract; distinguish ID vs. access tokens. |
| Decoding JWTs without verifying signature/issuer/audience. | Trusts unqualified data. | Safe validation libraries and negative tests. |
| Using email as automatic global identifier. | Mismerges people/tenants; recycled emails break trust. | `(Issuer, subject)` and controlled account linking. |
| Trusting client-passed roles/tenants. | Cross-tenant access or privilege escalation. | Trusted mappings and resource-level authorization. |
| Enabling MFA while ignoring recovery/bypasses. | Account takeover via support or resets. | Assess enrollment, recovery, and step-up together. |
| Treating SCIM deactivation as revoking all sessions. | Local tokens, sessions, and grants persist. | Effective-state checks and session design. |
| Testing only successful logins. | Misses wrong issuer/audience, replay, key rotation, flow mix-ups. | Negative tests, timeouts, and cross-tenant scenarios. |
| Failing to review keys/metadata on vendor changes. | Outages or trusting invalid issuers/keys. | Change control, trust registries, rotation drills. |
| Failing open when IdP is unavailable. | May accept unauthenticated sensitive requests. | Fail securely, authorized degraded modes, and tests. |
| Forgetting service/CI identities and break-glass rights. | High privileges sit outside lifecycle reviews. | Owners, scopes, access reviews, and evidence per principal type. |
| Treating supplier audits as proof the integrated app passes. | Misses app-specific token/tenant-mapping bugs. | Assess shared responsibilities and test the receiving side. |
| Logging tokens/PII in test reports and auth logs. | Evidence becomes a data breach vector. | Synthetic data, secret masking, and access-controlled evidence stores. |
| Lowering current residual risk right after merge without retest. | Relies on hopes rather than actual effectiveness. | Separate current/target risk; verify before concluding. |

## 22. Practical exercise: designing assurance for a multi-tenant IdP

**Scenario:** a payments management SaaS serves Tenants A and B. A uses an OIDC IdP; B uses SAML. The app has a payment-info API, beneficiary editing, background jobs, log storage, and backups. Some support users assist multiple tenants via time-bound tickets. Recent inspection notes:

- Tenant B rotated its SAML certificate, yet the app team has no rotation drill evidence.
- The RP links accounts by email; two tenants once shared matching display emails.
- The API rejects expired access tokens yet has not tested **wrong-audience** access tokens.
- An outsourced worker departed; the IdP disabled them, yet a local session stays valid.
- MFA is enabled on SSO, yet device-replacement workflows were never reviewed.
- Transaction-processing jobs run with a service credential having read access across multiple tenants.
- Login logs exist, yet anomaly alerts were never tested end-to-end to on-call responders.

Tasks:

1. **Draw the architecture:** user, browser, Tenant A OIDC IdP, Tenant B SAML IdP, RP/SP, API, IAM/SCIM, jobs, data, and audits. Mark trust boundaries.
2. **Analyze scenarios:** write at least seven risk scenarios covering confidentiality, integrity, availability, and accountability; specify whether the IdP or RP/API owns each control.
3. **Design a trust registry:** fields for issuer/entity ID, client/SP, tenant, key/certificate, metadata, owner, approval, change triggers, and account mappings.
4. **Write verifiable requirements:** token/assertion validity, audience, account linking, MFA/recovery, session revocation, JML, role mapping, and resource authorization.
5. **Create a test plan:** at least ten positive/negative cases, covering contextual OIDC `state`/`nonce`/PKCE, SAML audience/recipient/signature, wrong tenant, key rotation, leaver, and timeouts.
6. **Separate evidence:** design reviews, runtime trust configs, test outcomes, provisioning logs, access reviews, recovery, DR, and evidence manifests; specify source/time/version/environment.
7. **Handle findings:** for account linking and wrong-audience tokens, describe exposure reduction, actions, owners, retests, release gates, and risk decisions.
8. **Analyze residual risk:** when fix code is merged yet untested, record current vs. target residual separately; when staging passes, state production limitations.
9. **Build a RACI:** separate IdP provider, tenant administrator, identity team, app engineering, QA, security, and risk owner.
10. **Governance report:** what can be asserted as passing, what is failed/unverified, escalations needed, and post-release monitoring schedule.

**Pass criterion:** an independent reviewer can trace **risk → control objective → trust/config → protocol test → evidence → finding/remediation → residual risk → decision**, without using "login works" as proof all access is secure.

## 23. Self-check questions

**1. Does successful user authentication at an IdP prove they may read all tenant resources?**  
No. The IdP proves authentication details and contracted attributes; apps/APIs must check membership, permissions, and concrete resources.

**2. Are OAuth 2.0 and OIDC the same?**  
No. OAuth 2.0 is an authorization framework; OIDC adds an identity layer and ID tokens for relying parties. Distinguish ID tokens from access tokens.

**3. Why validate `aud` if a token already has a valid signature?**  
Because an issuer-valid token may be issued **for a different recipient**. Resources must never accept tokens not meant for them.

**4. Can accounts from two IdPs be merged solely by email?**  
Do not. Emails can collide, change, be recycled, or lack trust; require approved account linking and appropriate `(issuer, subject)` identifier pairs.

**5. Does SCIM reporting a user disabled prove they cannot access the app?**  
Not yet. Inspect local accounts, effective grants, sessions, API tokens, and actual revocation policies.

**6. Does having MFA enabled prove account recovery is secure?**  
No. Enrollment, resets, device swaps, and support privileges must be assessed separately with evidence.

**7. Should APIs skip auth checks during IdP outages to maintain uptime?**  
No. Handle failures safely; degraded modes may permit designed operations for valid existing sessions under explicit approved rules, never failing open on sensitive resources.

**8. Why test key rotation?**  
To verify the system continues validating tokens/assertions under trusted keys upon changes and rejects unauthorized keys—avoiding outages or invalid acceptance.

**9. Logging in via IdP A yet receiving Tenant B permissions points to an error where?**  
Likely RP/API trust configuration/account mapping or resource authorization. Valid IdP A authentication never justifies granting Tenant B.

**10. Do supplier audits always prove the SaaS validates issuers/audiences properly?**  
No. Provider reports cover their own scope; apps require separate integration tests and runtime checks.

**11. When may current residual risk drop after fixing token validation?**  
When adequate evidence shows the control is deployed and operating on the relevant paths/environment alongside risk assessment by accountable parties—not merely because code merged.

**12. What attributes define quality IdP assurance evidence?**  
Trusted provenance, scope, issuer/client/tenant, version, environment, timestamp, method, outcomes/limitations, reviewer, and links to risks/controls/findings/decisions.

## 24. Summary

**An Identity Provider supplies and anchors authentication trust—not a blanket pass to access all data.** Evaluating IdPs requires separating **identity proofing, authentication, federation, provisioning, authorization, and sessions**, understanding the proper roles of OIDC, OAuth 2.0, SAML, SCIM, and authentication factors. Trustworthy integrations demand approved issuer/tenant relationships, context-accurate token/assertion checks, stable account linking, timely lifecycles, sound MFA/recovery, key management, and response/recovery plans.

In **SECURITY_SECURITY_ASSURANCE**, claims like "SSO/MFA enabled," "IdP configured," or "login works" are only **partial evidence**. Assurance conclusions must follow the chain **risk/threat → identity requirement → IdP/RP/API control → design + operating tests → evidence → finding → remediation/retest → residual risk → decision and continuous monitoring**. Only by understanding and verifying each trust boundary can organizations justify that identities are properly verified, rights are properly enforced, and security goals stay protected across development and operations.
