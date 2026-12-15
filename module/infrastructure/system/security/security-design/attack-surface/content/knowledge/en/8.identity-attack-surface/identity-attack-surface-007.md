# Identity federation

Within an organization, employees can log into multiple applications with a single corporate account. Partners can access a data-sharing portal using identities managed by their own organization. A cloud workload can also use a machine identity to invoke services in another account or platform. These flows reduce the number of accounts and passwords to manage while introducing a trust boundary across systems.

**Identity federation** is a mechanism allowing one system to accept authentication credentials or identity assertions issued by another system, based on an established trust relationship and agreed verification rules. The system issuing identities is typically called the Identity Provider (IdP); the application or service accepting identities is typically called the Service Provider (SP) or Relying Party (RP), depending on the protocol.

Federation is a critical part of the identity attack surface. When an application trusts an IdP, user access depends on configuration between both sides: issuer, audience, signatures, keys, redirect URIs, claims, groups, roles, and account lifecycle. A single misconfiguration or compromised IdP can impact numerous applications and organizations simultaneously.

## 1. Components of a federation model

A federation model typically consists of these components:

- **Identity Provider (IdP):** authenticates users or workloads, manages identities, and issues assertions or tokens.
- **Service Provider / Relying Party (SP/RP):** application receiving info from the IdP, verifying it, and creating sessions or access decisions.
- **Subject:** the entity described in the assertion or token, usually a user or workload.
- **Federation trust:** trust configuration between IdP and SP/RP defining issuer, endpoints, keys, protocols, and acceptance criteria.
- **Assertion / token:** structured data issued by the IdP proving attributes or entitlements of the subject.
- **Claims / attributes:** attributes about the subject, such as stable identifier, email, groups, tenant, or authentication level.
- **Metadata / discovery document:** configuration data helping parties locate endpoints, algorithms, and required public keys.
- **Provisioning:** workflow creating, updating, locking, or deleting accounts and permissions at target applications.
- **Session:** login state created by the application after accepting federation results.

Federation verifies identity based on a trusted source. It does not automatically decide that a user is authorized to read all data or perform every action in an application. Applications must still check permissions, tenant, account status, and per-request context.

### 1.1. IdP and SP/RP

The IdP is responsible for verifying identity under organizational policy, such as password, MFA, device posture, or other methods. After authenticating, the IdP issues an assertion or token intended for a specific recipient.

The SP/RP must verify that received info was genuinely issued by a trusted IdP, intended for the exact application, still valid, and meets authentication requirements. The application then maps subject and claims to internal accounts, roles, or permissions.

An organization can act as an IdP toward SaaS applications while acting as an SP when accepting partner identities. Each relationship must be managed as a distinct trust relationship.

### 1.2. SSO and federation

Single Sign-On (SSO) lets users authenticate once and access multiple applications under the organization's session and authentication policies. Federation is commonly the mechanism exchanging identity assertions across administrative domains to enable SSO.

SSO does not mean every application shares a single session or identical privilege tier. Each application may create its own session, require step-up authentication, or enforce distinct expiration timeouts.

### 1.3. Federation differs from provisioning

Federation answers "Which subject does the IdP confirm is logging in?" Provisioning answers "Do the corresponding account and permissions exist in the target application, and what is their status?"

A user can log in successfully via the IdP yet lack permissions in an application. Conversely, if an application account is not disabled after a user leaves the organization, desynchronized provisioning can leave residual access even after the IdP stops permitting logins.

## 2. Common protocols

Federation protocols differ in representation and exchange flows. Understand each protocol's role so authentication is not confused with authorization.

### 2.1. SAML 2.0

Security Assertion Markup Language (SAML) 2.0 is an XML-based standard for exchanging assertions, commonly used for SSO between organizations and enterprise applications.

Key concepts:

- **Identity Provider (IdP):** authenticates the subject and issues SAML assertions.
- **Service Provider (SP):** requests or receives assertions and establishes app sessions.
- **Assertion:** contains the subject, validity conditions, and statements such as authentication or attribute statements.
- **Issuer:** identifier of the IdP issuing the assertion.
- **Audience:** identifies the intended recipient SP for which the assertion was issued.
- **Destination / Recipient:** indicates the receiving endpoint for the message or response per flow.
- **Signature:** digital signature enabling the receiver to verify origin and integrity.
- **RelayState:** state data used to preserve navigation continuity; must be controlled to prevent unsafe redirects.

The SP must verify signature against trusted keys, issuer, audience, recipient, validity period, response status, and assertion conditions. Never accept an assertion simply because XML parsed cleanly or contains a signature element.

### 2.2. OpenID Connect (OIDC)

OpenID Connect is an identity authentication layer built atop OAuth 2.0. OIDC allows clients to verify users via ID Tokens and OpenID Provider endpoints.

Key components:

- **OpenID Provider (OP):** the IdP role in OIDC.
- **Relying Party (RP):** application relying on the OP to verify users.
- **ID Token:** JWT containing claims about authentication and the subject.
- **Issuer (iss):** OP issuing the token.
- **Subject (sub):** subject identifier within the issuer's scope.
- **Audience (aud):** client allowed to receive the token.
- **Expiry (exp) and Issued At (iat):** expiration and issuance timestamps.
- **Nonce:** value binding an auth request to an ID Token, helping prevent replay in applicable flows.
- **State:** value binding client request and callback, helping prevent forged requests and session mix-ups.
- **JWKS:** JSON Web Key Set allowing the RP to verify token signatures.

The RP must check signature, issuer, audience, expiration, nonce when applicable, and flow conditions. Never treat any decodable JWT as a valid token.

### 2.3. OAuth 2.0

OAuth 2.0 is an authorization framework letting clients obtain access to resources on behalf of a resource owner or under client authority. OAuth itself is not an end-user authentication protocol.

In OIDC architectures, OAuth 2.0 provides the authorization flow while OIDC adds the ID Token and authentication rules. Distinguish:

- **Access Token:** used to call resource servers within granted permission scopes.
- **ID Token:** provides authentication info about the subject to the OIDC client.
- **Refresh Token:** used to request fresh access tokens per authorization server policy.
- **Scope:** constrains the types of permissions requested or granted.
- **Authorization Code Flow with PKCE:** widely recommended flow for user-facing apps; PKCE binds code exchange to the client that initiated the request.

Never use an access token as proof of login unless explicitly defined by design. Resource servers must validate tokens by token type, issuer, audience, signature or applied introspection, expiration, and required permissions.

### 2.4. Protocol comparison

| Protocol | Primary objective | Data format | Elements to verify |
|---|---|---|---|
| SAML 2.0 | Federation and SSO, common in enterprise apps | XML assertion | Signature, issuer, audience, recipient, validity period, and request correlation |
| OIDC | User authentication on top of OAuth 2.0 | JWT ID Token and claims | Signature, issuer, audience, expiry, nonce, and state |
| OAuth 2.0 | Resource access authorization | Access token and auth response | Client, redirect URI, scope, token audience, expiry, and flow protections |

Protocol selection depends on app ecosystem, IdP capabilities, partner requirements, and client model. Regardless of protocol, trust configuration and in-app authorization require separate review.

## 3. Typical federation flows

### 3.1. Application-initiated SSO (SP/RP-initiated)

In an app-initiated flow:

1. User visits the application without a valid session.
2. Application creates an authentication request and stores needed state.
3. Browser redirects to the IdP per configured endpoint and parameters.
4. IdP authenticates the user per policy, potentially requiring MFA.
5. IdP issues an assertion or authorization response.
6. Browser delivers the result to the application's callback or ACS endpoint.
7. Application validates the result, maps subject and claims, and creates a session.
8. Application enforces authorization on the requested resource.

Overview diagram:

~~~mermaid
sequenceDiagram
  participant U as User / Browser
  participant RP as RP/SP Application
  participant IdP as Identity Provider
  U->>RP: Access application
  RP-->>U: Redirect to IdP
  U->>IdP: Authentication request
  IdP->>U: Authenticate and MFA per policy
  IdP-->>U: Assertion or authorization response
  U->>RP: Callback / ACS
  RP->>RP: Verify issuer, audience, signature, validity
  RP->>RP: Map subject and claims, create session
  RP-->>U: Return access result
~~~

The application must bind callbacks to initiated requests, verify state or request correlation, and accept responses only at registered endpoints.

### 3.2. IdP-initiated SSO

In some SAML systems, users select an application from an IdP portal and the IdP sends an assertion to the SP without a preceding SP-initiated auth request.

While convenient, this flow requires careful evaluation of binding the assertion to user login intent, login CSRF protection, and replay prevention. If supporting IdP-initiated SSO, the SP must apply controls suited to protocol characteristics and app risks.

### 3.3. Workload federation

Workload federation allows VMs, containers, pipelines, or services to use identities from their source environment to obtain scoped credentials in a target environment, avoiding static long-term keys.

For instance, a workload on cloud A can exchange its platform A identity token to access a bucket or secret in cloud B. The target system must verify issuer, subject, audience, and trust conditions, then map the exact workload to a least-privilege role.

Workload federation also demands lifecycle governance, as an overly broad trust policy can let unintended workloads gain permissions in the target account.

## 4. Trust relationships and trust boundaries

Federation creates an intentional trust relationship. The SP/RP accepts assertions issued by an IdP, but only under agreed conditions.

A trust relationship must define:

- Which IdPs or issuers are trusted.
- Which SPs/RPs or audiences may receive assertions/tokens.
- Which authorization, token, metadata, and callback endpoints are used.
- Which public keys or certificates verify signatures.
- Which attribute identifies the subject.
- Which claims are accepted and how they map to privileges.
- Signing algorithms and message protection requirements.
- Token/assertion lifetimes and clock synchronization rules.
- Procedures to add, update, rotate, and revoke trust.
- Owners on both sides and incident response procedures if one side is compromised.

### 4.1. Scoped trust

Do not accept every issuer, audience, or subject merely because it originates from a familiar IdP vendor. Trust must be scoped to specific applications, tenants, workloads, and purposes.

For example, a workload needing only to read a specific group of objects in one bucket should not map to an account-wide cloud admin role. A partner app needing only identities from a specific employee group must not blindly trust all claims or groups sent by the IdP.

### 4.2. Trust boundaries across multiple components

Federation flows traverse browsers, IdPs, DNS, CDNs, reverse proxies, gateways, callback endpoints, auth libraries, session stores, and provisioning systems. Any component can affect request or response integrity.

Identify:

- Where assertions/tokens are received and verified.
- Where subjects are linked to internal accounts.
- Where claims are translated into roles or permissions.
- Where sessions are created, renewed, and revoked.
- Where provisioning updates accounts and groups.
- Which logs and monitoring systems store federation evidence.

## 5. Claims, subjects, and identity mapping

Claims are attributes provided by the IdP about the subject or authentication context, such as user ID, email, display name, groups, roles, tenant, auth timestamp, or assurance level.

### 5.1. Use stable identifiers

Do not assume email is unique and immutable. Emails can change, be recycled, or collide across administrative domains. Whenever possible, use a stable issuer and subject pair, or an explicitly managed federation identifier.

In OIDC, `sub` is scoped to the issuer. Identical `sub` values from two different issuers do not necessarily represent the same person. Account mapping must evaluate both issuer and subject.

### 5.2. Accept only necessary claims

Every accepted claim expands the data and authority the application relies on. You should:

- Request and store only claims needed for functionality.
- Identify the authoritative source for each attribute.
- Validate type, format, and value domain.
- Never use display name or email to decide privileges.
- Define handling when claims are missing or altered.
- Avoid putting unnecessary personal data into logs.

### 5.3. Mapping groups and roles

An IdP may transmit a group list, yet group names are not automatically application permissions. Define explicit mappings between permitted groups and internal roles.

For example, group `finance-readers` can map to read-only access for financial reports; groups outside the allowlist must grant no privileges simply by appearing in a token. Control group modifications, group claim counts, nested groups, and truncation behavior when claims exceed size limits.

Never directly map a user-editable claim to administrative roles. Granting privileged roles must rely on authoritative governance sources and approval workflows.

### 5.4. Tenants and organizations

For multi-tenant applications, specify which claim represents the tenant and which source is authorized to issue it. Users belonging to multiple organizations may hold differing memberships; never infer tenants from email domains or display names without trusted rules.

On every session creation or request, verify membership and permissions within the tenant context. A tenant claim inside a token holds validity only under configured trust mappings and does not replace resource-level authorization checks.

## 6. Federation and account provisioning

Federation and provisioning must be designed together while retaining distinct state and evidence.

### 6.1. Just-in-Time provisioning

Just-in-Time (JIT) provisioning creates application accounts upon first federated login. This eliminates manual account creation but requires defining:

- Which issuers and tenants are allowed to create accounts.
- Which domains or groups are eligible to join.
- Which claims are mandatory to create a profile.
- Default roles and least-privilege access.
- Handling when an email or subject already exists.
- Who approves privileged accounts.
- What happens when the user leaves the organization.

Never auto-grant admin roles or broad permissions solely because a user authenticated successfully via an IdP.

### 6.2. SCIM provisioning

System for Cross-domain Identity Management (SCIM) is a standard automating identity creation, updates, and deactivation between identity systems and applications.

SCIM commonly synchronizes:

- Users and profile attributes.
- Groups and membership links.
- Active/inactive status.
- Attribute or membership modifications.
- Deactivation or deletion per policy.

SCIM is a provisioning channel; it does not replace federated login protocols. Because SCIM endpoints typically wield power to modify many accounts, enforce strong authentication, dedicated tokens, least privilege, network restrictions where suitable, audit logging, and anti-abuse controls.

### 6.3. Deprovisioning and access revocation

When employees depart or partner contracts end, synchronize cleanup:

- Disable identity at the authoritative source.
- Revoke or invalidate sessions and refresh tokens per system capabilities.
- Disable app accounts and memberships.
- Revoke API keys, machine certificates, and related credentials.
- Delete or transfer user-owned resources.
- Check access across apps, VPNs, cloud, and support tools.
- Retain completion evidence and handle exceptions.

The IdP ceasing to issue new tokens does not automatically terminate all existing application sessions. Implement session lifetimes, token revocation, back-channel logout, or architecturally appropriate revocation measures.

## 7. Common risks in identity federation

### 7.1. Unverified issuer or audience

If an app accepts tokens from unauthorized issuers or tokens intended for other clients, a token valid elsewhere can be misused. Verify exact issuers and require audience to include the exact receiving application.

### 7.2. Insecure signatures and verification keys

Applications might verify signatures improperly, allow forbidden algorithms, trust keys embedded inside the token itself, or rely on stale metadata/keys. Pin algorithm policies, retrieve keys from trusted sources, and manage key rotation safely.

### 7.3. Misconfigured redirect URIs and callbacks

Overly broad redirect URIs, unneeded wildcards, or unbound callbacks allow authorization responses to be sent to unintended destinations. Register exact redirect URIs, enforce strict matching, and avoid redirecting to arbitrary client-supplied URLs.

### 7.4. Missing state, nonce, and request correlation

If a client fails to bind callbacks to original requests, attackers may confuse sessions or trick browsers into accepting mismatched responses. Generate unpredictable state bound to browser sessions and verify nonce in applicable OIDC flows.

### 7.5. Assertion or token replay

An exposed assertion/token can be replayed during its validity window if applications omit required checks. For SAML, verify timestamps, recipient, audience, request correlation, and replay protections. For OIDC/OAuth, manage state, nonce, authorization codes, PKCE, lifetimes, and single-use consumption.

### 7.6. Confusing ID Tokens and Access Tokens

ID Tokens let clients verify login; access tokens let resource servers enforce resource access control. Misusing token types or skipping audience checks can allow tokens to be accepted in the wrong context.

### 7.7. Overly broad claim mapping

If every group claim maps to roles or email acts as the sole identifier, IdP changes can misassign privileges or link wrong accounts. Mappings require allowlists, owners, and testing upon claim modifications.

### 7.8. Insecure account linking

When users link internal accounts to external identities, matching solely on email risks account takeover if emails are unverified or recycled. Use stable issuer and subject pairs, verify ownership of existing accounts, and require appropriate authentication before merging.

### 7.9. Stale metadata or keys

SAML metadata, JWKS, or certificates change over time. Failing to update keys properly can lock out legitimate users or keep trusting revoked keys. Establish rotation workflows, transition windows, and update-source verification.

### 7.10. Compromised IdP or IdP admin accounts

The IdP is a high-blast-radius trust point. Attackers controlling IdP admin accounts can alter MFA policies, add applications, tweak claims, register credentials, or grant access to other subjects.

Thus, IdP admin accounts require strong authentication, least privilege, change approvals, monitoring, and dedicated response playbooks. Centralizing on an IdP does not eliminate identity risk; it shifts authority concentration and blast radius.

### 7.11. Abused or desynchronized provisioning

Exposed SCIM tokens or excessive provisioning privileges enable unauthorized account creation, group additions, attribute tampering, or user lockouts. Conversely, lagging provisioning upon departures leaves orphaned accounts active.

## 8. Designing secure trust configurations

Trust relationships must follow least privilege and explicit verification principles.

### 8.1. IdP-side configuration

- Register only necessary SPs/RPs, client IDs, and redirect URIs.
- Select proper signing keys and supported algorithms.
- Release only claims needed by the application.
- Restrict which groups or tenants can access the app.
- Require MFA or elevated authentication for sensitive actions.
- Protect admin accounts, recovery, and policy modification workflows.
- Log app additions, credential updates, claim changes, and policy changes.

### 8.2. SP/RP-side configuration

- Trust only explicitly configured issuers.
- Verify signatures against keys fetched from trusted sources.
- Validate audience, recipient, validity period, and request correlation.
- Accept only approved algorithms and token types.
- Bind redirect URIs and callbacks.
- Enforce state, nonce, and PKCE per applicable flow.
- Map subjects using stable identifiers.
- Map claims to privileges via allowlists.
- Create sessions with suitable lifetimes and cookie flags.
- Never log tokens, assertions, or secrets.

### 8.3. Workload federation configuration

- Bind issuer, subject, and audience to specific workloads.
- Avoid broad subject wildcards without approved justification.
- Map to roles possessing only required privileges.
- Limit credential lifetimes and token exchange capabilities.
- Monitor new workloads, trust policy edits, and role usage.
- Revoke trust when repositories, pipelines, namespaces, or workloads are retired.

## 9. Managing keys, certificates, and metadata

Federation relies on verification keys and metadata. Manage them as security assets.

Required practices:

- Store metadata and IdP/SP configurations in version-controlled repositories.
- Verify metadata download sources and discovery endpoints.
- Track certificate and key expiration dates.
- Plan rotations prior to expiration.
- Support transition periods where both old and new keys are valid per design.
- Retire old keys once dependencies are confirmed cleared.
- Maintain emergency playbooks when keys or IdP accounts are compromised.
- Record who approved and executed modifications.

Never fetch verification keys from URLs or headers self-declared by untrusted tokens. Fetch keys from metadata or JWKS of verified issuers under proper endpoint and TLS policies.

## 10. Inventorying federation

Organizations must catalog trust relationships to track which apps trust which IdPs, which privileges map across, and who is accountable.

### 10.1. Recommended fields

| Field | Purpose |
|---|---|
| Federation ID | Trust relationship identifier |
| IdP / issuer | Identity-issuing system |
| SP / RP / audience | Receiving application or service |
| Protocol | SAML 2.0, OIDC, or workload federation |
| Client ID / SP entity ID | Application identifier in the relationship |
| Endpoints | Authorization, token, metadata, ACS, or callback |
| Signing keys / certificates | Key reference and rotation status |
| Redirect URI / recipient | Permitted callback addresses |
| Subject mapping | User or workload identification rule |
| Claims / attributes | Accepted attributes and mapping rules |
| Group / role mapping | Rules translating groups to privileges |
| Provisioning | JIT, SCIM, or manual workflow |
| Session policy | Lifetime, logout, and revocation |
| Scope / trust condition | Permission scope and acceptance criteria |
| Owner | Responsible teams on both sides |
| Lifecycle | Active, review, deprecated, or revoked |
| Last reviewed | Review date and evidence |

### 10.2. Example federation record

Illustrative YAML example:

~~~yaml
federation_id: FED-CUSTOMER-PORTAL-01
protocol: oidc
issuer: https://idp.example.com
relying_party:
  client_id: customer-portal
  audience: customer-portal
  redirect_uris:
    - https://portal.example.com/auth/callback
subject_mapping:
  key: issuer_and_sub
claims:
  accepted:
    - sub
    - email
    - groups
  role_mapping:
    customer-readers: customer:read
provisioning:
  method: scim
  default_role: customer:limited
session:
  max_age_minutes: 60
owner: identity-platform-team
status: active
last_reviewed: 2026-11-20
~~~

Values are illustrative only. Never store client secrets, private keys, access tokens, or refresh tokens in the inventory.

### 10.3. Trust matrix

With many apps and IdPs, use a matrix to spot unneeded trust relationships:

| IdP / source | Receiving application | Permitted subjects | Mapped privileges | Owner |
|---|---|---|---|---|
| Corporate IdP | Employee portal | Active employees | Employee roles per group | Identity team |
| Partner IdP A | Partner workspace | Partner A members | Workspace A privileges | Partner platform |
| Cloud workload issuer | Reporting service | Verified workloads | Read-only access to designated datasets | Data platform |

Cross-check the matrix against actual configurations rather than relying solely on design documents.

## 11. Process for deploying new federations

A controlled rollout can follow these steps:

### Step 1: Define purpose and subjects

Document the app or workload needing federation, user types, data, and allowed actions. Identify which organization or system serves as the authoritative IdP.

### Step 2: Assess trustworthiness

Verify the organization's identity, IdP owner, governance workflows, MFA, key protection, monitoring, and response capability. For partners, define responsibilities if their accounts or IdP are compromised.

### Step 3: Select protocol and flow

Choose SAML, OIDC, or workload federation as appropriate. Define initiation, callback, audience, issuer, scopes, and authentication requirements.

### Step 4: Configure minimal trust

Register exact endpoints, keys, redirect URIs, subject conditions, and audiences. Limit accepted claims, groups, and roles.

### Step 5: Design provisioning and deprovisioning

Define account creation, group updates, account locking, and session revocation. Specify behavior when the IdP or provisioning channel is unavailable.

### Step 6: Execute security and functional testing

Test valid and invalid tokens/assertions, wrong issuer/audience, replay, missing claims, role mapping, tenant isolation, logout, and account revocation.

### Step 7: Monitored rollout

Start with a limited user or workload cohort. Monitor authentication errors, privilege mappings, and administrative events before expanding.

### Step 8: Update inventory and confirm owners

Record trust configuration, approvers, test evidence, review schedule, and rotation procedures.

## 12. Testing federation

Testing must validate both success paths and rejection conditions. Use approved test tenants, accounts, and workloads.

### 12.1. Core test matrix

| Item | Scenario | Expected result |
|---|---|---|
| Issuer | Token/assertion from untrusted issuer | Rejected |
| Audience | Token intended for another app | Rejected |
| Signature | Invalid signature or untrusted key | Rejected |
| Algorithm | Disallowed algorithm | Rejected |
| Expiry | Expired token/assertion | Rejected |
| Not-before / clock | Future validity or drift past threshold | Rejected per policy |
| Nonce / state | Values mismatch initiated request | Rejected |
| Redirect URI | Callback absent from registered list | Do not forward response there |
| Replay | Previously used assertion or auth code | Rejected |
| Subject mapping | Subject from different issuer sharing email | Do not auto-merge accounts |
| Claims | Disallowed claim or wrong type | Ignored or rejected per policy |
| Group mapping | Group outside allowlist | No privileges granted |
| Provisioning | User disabled at source | Target account revoked within SLA |
| Session | Logout or revocation triggered | Session invalidated per policy |
| Workload trust | Out-of-scope subject or audience | No credential issued |

### 12.2. Account linking tests

Test these scenarios:

- User with an existing internal account logs in via IdP for the first time.
- Email changes while subject remains stable.
- Same email appears across two different issuers.
- Internal account is locked while IdP still authenticates successfully.
- User is deleted and recreated with a different identifier.
- A user holds memberships across multiple tenants.

Expected behavior: accounts link strictly by authoritative identifiers and rules, never auto-merging on email string alone.

### 12.3. Provisioning tests

Test creating, updating, moving groups, disabling, and deleting users via the provisioning channel. Verify SCIM tokens hold least privilege, modifications are logged, and revocation completes across apps, sessions, API keys, and related resources.

## 13. Monitoring and federation incident response

Federation requires logs on both IdP and SP/RP sides to correlate authentication events with in-app access decisions.

Useful log fields:

- Issuer and client/application ID.
- Masked or policy-compliant subject identifier.
- Authentication timestamp and assurance level.
- Verification results for signature, audience, and validity.
- Mapped claims or groups in non-sensitive form.
- Provisioning outcomes and membership changes.
- Sessions created, renewed, logged out, or revoked.
- Actor modifying trust configurations.

Never log full XML assertions, tokens, authorization codes, client secrets, private keys, or unneeded personal data. Protect logs from tampering and restrict access to authorized personnel.

### 13.1. Anomaly indicators

- High volumes of failed logins or invalid issuers.
- A client ID appearing from an unusual location or behavior pattern.
- Unexpected changes to redirect URIs, signing keys, issuers, or claims.
- A subject granted privileged roles without approved changes.
- Bulk account creations, group updates, or deactivations via SCIM.
- New workloads receiving broad cloud roles.
- Repeated token or assertion usage outside normal patterns.
- Deprecated app versions or legacy IdPs continuing to issue credentials.

### 13.2. When an IdP or trust is compromised

When signs point to a compromised IdP, admin account, or signing key:

1. Identify affected issuers, apps, tenants, and workloads within the trust.
2. Coordinate with the IdP owner to lock accounts, revoke sessions, or halt credential issuance as needed.
3. Revoke or rotate keys via emergency procedures.
4. Suspend trust or restrict impacted privileges if safely feasible.
5. Identify assertions/tokens issued during the exposure window.
6. Revoke sessions, refresh tokens, API keys, and federated permissions per system capabilities.
7. Review changes to claims, group mappings, provisioning, and roles.
8. Investigate data access or privileged actions.
9. Restore trust from verified configurations and test before reopening.
10. Update inventory, evidence, and post-incident lessons learned.

Prepare response plans beforehand because a single IdP may serve many applications. Revoking on one side does not guarantee sessions or credentials across all other apps automatically expire.

## 14. Maintaining the federation lifecycle

Trust relationships must be reviewed upon changes and periodically:

- Adding or removing applications, tenants, partners, or workloads.
- Changing issuers, endpoints, redirect URIs, audiences, or client IDs.
- Rotating keys, certificates, algorithms, or metadata.
- Modifying claims, group mappings, roles, and provisioning.
- Changing MFA policies, session lifetimes, or logout behavior.
- Changing vendors, owning orgs, or contracts.
- Decommissioning applications or deleting workloads.

When retiring federation:

- Block login and provisioning flows.
- Revoke dedicated credentials, keys, or certificates for that relationship.
- Invalidate sessions and accounts created via that trust per policy.
- Remove unneeded group mappings, roles, and endpoints.
- Verify no remaining routes or workloads depend on the retired trust.
- Archive closure evidence and update inventory status.

Metrics to track:

- Percentage of trust relationships with owners and review dates.
- Count of apps accepting unneeded issuers or audiences.
- Count of trusts using subject wildcards or overly broad redirect URIs.
- Percentage of users deprovisioned within SLA.
- Count of overdue credentials or keys.
- Count of privileged roles granted via federation mappings.
- Time to revoke sessions after account disablement.

## 15. Common mistakes

- **Trusting an IdP by vendor name:** failing to verify exact issuer, audience, and application configuration.
- **Confusing OAuth with authentication:** using access tokens in place of ID Tokens or ignoring token purpose.
- **Validating signatures only:** omitting audience, issuer, expiration, nonce, or request correlation.
- **Using email as the unique identifier:** risking misbinding or takeover when emails change or get recycled.
- **Mapping all group claims to permissions:** granting excessive or unintended administrative access.
- **Overly broad redirect URIs:** enabling authorization responses to leak to unintended destinations.
- **Neglecting key rotation:** trusting stale keys or failing to propagate new ones.
- **Treating SSO as authorization:** successful login still requires resource-level permission checks.
- **Desynchronized deprovisioning:** app accounts and sessions stay active after departures.
- **Over-privileged SCIM tokens:** turning provisioning channels into full account-admin vectors.
- **Ownerless trusts:** configurations persist with nobody accountable for review.
- **No IdP incident plan:** compromise at the identity source cascades across apps without coordinated revocation.

## 16. Federation review checklist

Before launching or continuing support for a trust relationship, check:

- [ ] IdP, SP/RP, and owners on both sides are identified.
- [ ] Protocol and initiation flows are documented.
- [ ] Issuer, audience, recipient, and endpoints are accurately configured.
- [ ] Signatures, algorithms, keys, and metadata are verified from trusted sources.
- [ ] Redirect URIs and callbacks are strictly constrained.
- [ ] State, nonce, PKCE, or request correlation are used per applicable flow.
- [ ] Subjects map using stable identifiers incorporating the issuer.
- [ ] Claims are minimized and validated; group mappings use allowlists.
- [ ] Authentication is separated from authorization and tenant checks.
- [ ] JIT/SCIM provisioning holds least privilege and deprovisioning is tested.
- [ ] Sessions, logout, token lifetimes, and revocation are defined.
- [ ] Keys and certificates have rotation schedules and emergency procedures.
- [ ] Safe logging and alerts exist for trust/role/provisioning changes.
- [ ] Testing covers issuer, audience, signature, replay, claims, and account linking.
- [ ] Inventory records owner, status, review date, and evidence.
- [ ] Response plans exist for IdP or trust compromise.

## 17. Self-check

1. How does identity federation differ from SSO and provisioning?
2. Why must applications verify both issuer and audience?
3. What does OIDC add on top of OAuth 2.0?
4. Why should email not serve as the sole key for account linking?
5. How can claims and group mappings introduce privilege-assignment risks?
6. What must happen when a user is disabled at the IdP?
7. Why can a compromised IdP impact multiple applications simultaneously?

Identity federation establishes trust relationships across identity domains. Secure management requires verifying exact issuers, audiences, signatures, and flows; restricting claims and privileges; synchronizing provisioning and revocation; protecting keys, sessions, and admin accounts; and maintaining inventory alongside change monitoring. When every trust relationship has a clear scope and accountable owners, organizations can leverage SSO and federation while keeping the identity attack surface under control.
