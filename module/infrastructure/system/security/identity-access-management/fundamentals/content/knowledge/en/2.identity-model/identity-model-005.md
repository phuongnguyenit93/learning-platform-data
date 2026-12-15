# Federated identity

## Lesson objectives

In the **Identity model** chapter, this lesson explains how one system uses identities managed in another system. After studying it, you can:

- Describe federated identity and the trust relationship between an identity provider and a relying application.
- Distinguish federation, SSO, OAuth, local authentication, and account provisioning.
- Identify an external identity using an appropriately scoped identifier, rather than relying on email.
- Explain how claim mapping, account linking, session establishment, and authorization enforcement work at the application.
- Recognize issues around MFA, access lifecycle, workload identity, auditing, and risks when an identity provider suffers an incident.

## 1. What is federated identity?

**Federated identity** is a model in which one system accepts identity information or authentication results provided by another system, based on an established trust relationship and rules.

For example, company A uses an identity provider to manage employees. When employee Lan opens an invoicing application from a service provider, the application can redirect Lan to company A's identity system to sign in. The application verifies the returned result, determines which account in the application Lan corresponds to, and decides which data Lan can access.

The application does not need to hold a copy of Lan's corporate password to execute this flow. However, the application still must have a way to identify the internal principal, establish a session, check permissions, and terminate access when it is no longer valid.

Federation can be viewed as a three-step chain:

```text
Trusted party confirms identity
    -> application verifies and maps identity
    -> application enforces its own access policy
```

The core idea is **delegating a portion of identity confirmation responsibility across system boundaries**. Federation does not automatically transfer all security responsibility or every external permission to the application.

### When is this model useful?

- Employees use corporate accounts to access multiple internal applications or external services.
- Customers of a SaaS application use each organization's own identity provider.
- Partners access a collaboration portal using accounts managed by their own organization.
- Users sign in with accounts from an external identity service accepted by the application.
- Workloads use identity evidence issued by the platform running them to request access in another system.

The scenarios above do not share the same assurance level. A self-registered account on a public service and an enterprise-managed employee identity can differ in enrollment process, authentication, attributes, and lifecycle. An application must understand what it is trusting from each party.

## 2. Roles and entities in the model

| Concept | Meaning | Example |
| --- | --- | --- |
| Subject | Entity that identity information refers to | Employee Lan or a workload |
| Identity Provider (IdP) | Party that authenticates or provides identity information per protocol | Company A's identity system |
| Relying Party (RP) | Party relying on verified results to identify the subject | The invoicing application when using OIDC |
| Service Provider (SP) | Common name for the identity-consuming application in SAML | SAML-integrated service portal |
| Issuer | Party identified as the source issuing a token or assertion | Issuer identifier configured as trusted by the application |
| Claim or attribute | Piece of information supplied by the issuer about the subject or authentication process | Subject identifier, display name, authentication timestamp |
| Assertion | Message asserting information under a protocol, commonly seen in SAML | Assertion carrying authentication and attribute information |
| Internal principal | Object the application uses for its sessions, permissions, and auditing | `user-781` in the invoicing application |
| Identity broker | Intermediary component receiving identities from multiple sources and re-issuing them to downstream applications | Shared identity gateway serving multiple customer IdPs |

One system can play multiple roles. A broker can be an RP or SP when connecting upstream to a source IdP, while acting as an IdP toward downstream applications. Roles must be examined per relationship, not merely by product name.

### Trust boundaries in an example

```mermaid
sequenceDiagram
    actor Lan as Lan
    participant App as Invoicing app: RP or SP
    participant IdP as Company A IdP
    participant Local as Internal accounts and permissions
    Lan->>App: Start sign-in
    App-->>Lan: Initiate transaction and redirect to configured IdP
    Lan->>IdP: Authenticate, possibly including MFA
    IdP-->>Lan: Protocol response
    Lan->>App: Deliver response to application endpoint
    App->>App: Verify transaction, source, and identity evidence
    App->>Local: Map external identity to internal principal
    Local-->>App: Account, status, and permission scope
    App-->>Lan: Establish session if policy satisfied
    Lan->>App: Request to view invoice
    App->>App: Check permissions on specific invoice
```

The diagram depicts conceptual responsibilities. An actual flow may involve direct exchanges between the application backend and the IdP, such as exchanging an authorization code in OIDC. Not everything returned via the browser should be treated as valid evidence; the application must verify per protocol and trust configuration.

## 3. How does federation differ from SSO, OAuth, and provisioning?

| Concept | Main problem solved | What must not be automatically inferred |
| --- | --- | --- |
| Local authentication | Application or its system directly verifies login evidence | Does not imply a trust relationship with another organization |
| Federation | Accepting identity information across system boundaries under a trust relationship | Does not automatically grant all permissions or create all needed accounts |
| SSO — Single Sign-On | Allows multiple applications to reuse an existing authentication context | Does not guarantee all applications share the same sessions, permissions, or sign-out behavior |
| OAuth 2.0 | Authorization framework for resource access using access tokens | OAuth 2.0 by itself does not define a complete user sign-in workflow |
| OIDC — OpenID Connect | Identity layer built on OAuth 2.0, delivering authentication results to applications | Does not replace permission checks on business data |
| Provisioning | Creating, updating, and deactivating accounts or related configurations in target systems | Does not by itself prove the person signing in is the account owner |

Federation is often used to deliver SSO. Once Lan has an active session at the IdP, a second application may complete sign-in without prompting for the password again, depending on policy. Still, federation can require fresh authentication or additional MFA when conditions change.

Nor does federation require users to experience identical behavior across every application. Applications can have separate permissions, separate session lifetimes, and different authentication requirements.

Regarding account lifecycle, an application can use federation for sign-in while still needing separate provisioning to pre-create accounts, update roles, and deactivate accounts. Synchronization mechanisms like SCIM can handle part of this work; they do not replace federated authentication protocols.

## 4. Trust relationships must have clear scope

The statement "the application trusts the IdP" must be broken down into concrete decisions.

### 4.1. Whom to trust and for what purpose?

The application must know which sources are accepted, the corresponding protocol configuration, how to verify messages, and the applicable organizational scope. A valid signature from just any key is not enough; the key or key source must belong to the trust relationship the application established.

You must also distinguish trusting an IdP from trusting every customer or organizational domain hosted on that IdP's infrastructure. For a multi-tenant provider, the application must bind the exact permitted organization or connection according to the provider's design and integration configuration.

### 4.2. Which claims to trust?

An application may accept an IdP confirming a subject identifier, yet reject arbitrary `role` or `department` values from that source for granting permissions. Attributes need explicit authoritative sources and agreed-upon semantics.

For example, company A's IdP is authorized to supply company A's employee groups. That does not give the IdP authority to assign platform-wide SaaS admin roles or claim a user belongs to company B.

### 4.3. At what assurance level to trust?

You must understand how the IdP enrolls users, authenticates them, manages MFA, and handles account recovery. Having a valid signature does not prove how strong the upstream authentication process was.

If an operation requires recent authentication or a specific assurance level, the application needs rules for accepting authentication information from the IdP and for requesting step-up when missing. You should not infer "MFA was used" merely from the provider's name or because the user arrived via federation.

### 4.4. For how long to trust and how does it end?

A trust relationship has a lifecycle: initialization, endpoint changes, key rotation, attribute additions, and termination of collaboration. Each change can impact sign-in, existing sessions, and linked account permissions.

A federation configuration is a sensitive security asset. Anyone able to alter issuers, trusted keys, or role mappings can influence which accounts the application accepts.

## 5. Two common protocol families: OIDC and SAML

### 5.1. OIDC

In OIDC, the application is usually called the RP or client; the IdP may be called the OpenID Provider. An authorization code flow may include:

1. The application creates a sign-in transaction and sends a request to the configured provider.
2. The provider authenticates the user per policy and returns an authorization code to the registered endpoint.
3. The application exchanges the code according to the flow's rules and validates the received result.
4. After verifying the ID token and related transaction bindings, the application maps the subject and creates an internal session.

The ID token serves the application receiving the authentication result. The access token serves resource access according to its purpose and intended audience. You must not arbitrarily substitute one token type for the other.

Constraints such as issuer, audience, lifetime, sign-in transaction, `state`, `nonce`, and PKCE serve different roles depending on the flow used. One mechanism does not automatically substitute for all others. Implementation should rely on an appropriate protocol library and complete configuration rather than hand-rolling cryptographic verification.

### 5.2. SAML

In SAML federation for web applications, the SP can send an authentication request to the IdP. The IdP returns a response containing an assertion according to the trust relationship configuration. The SP validates the message, identifies the subject, and maps it to an application account.

Items that must be verified according to the profile and configuration include the issuer, signature over the required object, recipient and intended audience, time conditions, correlation to the original request when present, and replay protection. The data used for sign-in must be the exact data verified by the library, not another unprotected part of the same document.

Some systems support IdP-initiated sign-in. This case has different transaction-binding characteristics from SP-initiated flows, so it must be handled as a flow with its own policy rather than arbitrarily skipping checks from the other flow.

Signatures ensure origin and integrity within the signed scope; encryption protects confidentiality. These two properties are distinct. Nor does an HTTPS channel automatically replace the protocol checks that the RP or SP must perform.

### 5.3. Choosing a protocol and data model are related tasks

| Perspective | OIDC | SAML |
| --- | --- | --- |
| Common identity carrier | ID token and claims | Assertion and attributes |
| Common application role name | RP or client | SP |
| Subject identifier | `sub` within the issuer scope, with behavior per provider configuration | NameID or mutually agreed identifying attribute, scoped per profile and configuration |
| Common ground | Verify source, purpose, validity, and account mapping | Verify source, purpose, validity, and account mapping |

Both systems supporting a protocol is not enough to confirm an integration will meet business requirements. You must agree on identifiers, claims, account creation or linking rules, authentication assurance requirements, and revocation behavior.

## 6. Modeling external identities and internal principals

### 6.1. One principal can have multiple ways to sign in

Lan can have one internal principal in the application yet use multiple permitted sign-in methods: a federated corporate account, a recovery method, or another validly linked provider.

Do not build a model enforcing "every email is one person" or "every provider always corresponds to a new person." Internal accounts, external links, and organization memberships should be clearly represented as distinct entities.

```mermaid
erDiagram
    LOCAL_PRINCIPAL ||--o{ EXTERNAL_IDENTITY_LINK : has
    FEDERATION_CONNECTION ||--o{ EXTERNAL_IDENTITY_LINK : accepts
    LOCAL_PRINCIPAL ||--o{ ORGANIZATION_MEMBERSHIP : joins
    ORGANIZATION ||--o{ ORGANIZATION_MEMBERSHIP : contains
```

The entities in the diagram are a logical model and do not necessarily correspond to four specific tables. A membership can hold status, expiration, and organization-scoped permissions. An external identity link does not by itself represent all of a principal's memberships.

### 6.2. Identifiers must be bound to the issuing scope

In OIDC, the `issuer` and `sub` pair is the basis for distinguishing subjects within the issuer's scope. Identical `sub` values from two different issuers must not be treated as the same person.

For example:

| Issuer | Subject | Interpretation |
| --- | --- | --- |
| `https://idp.company-a.example` | `person-482` | A subject identified by company A's IdP |
| `https://idp.company-b.example` | `person-482` | A different subject, despite the identical subject string |

In some OIDC configurations, the subject can differ across applications or application groups to limit user correlation. Therefore, the same person does not necessarily have the same `sub` at every client. Applications should not infer relationships or merge accounts based on the opposite assumption.

With SAML, do not take any NameID as a long-term key without understanding its format and stability guarantees. A transient identifier may be unsuitable for durable linking. Subject identification and issuer scope must be agreed upon for each specific integration.

### 6.3. Example linking data

```text
LocalPrincipal
    principalId: user-781
    status: ACTIVE

FederationConnection
    connectionId: company-a-workforce
    allowedOrganization: company-a
    protocol: OIDC
    trustedIssuer: https://idp.company-a.example

ExternalIdentityLink
    connectionId: company-a-workforce
    issuer: https://idp.company-a.example
    subject: person-482
    principalId: user-781

OrganizationMembership
    principalId: user-781
    organizationId: company-a
    status: ACTIVE
    role: ACCOUNTANT
```

This is illustrative data, not a specific product's configuration. The system must prevent an external identity from being simultaneously linked to multiple principals in violation of policy. Creating or updating links must also handle concurrent sign-in requests.

Security identifier strings must be stored and compared according to protocol rules. Do not arbitrarily lowercase, trim, or normalize issuers and subjects like display names if doing so causes two distinct values to be treated as one.

## 7. Why email is insufficient for automatic account linking

Email is convenient for communication and display, yet it can change, be reassigned, or be managed at varying assurance levels across sources. Having an email claim in a response also does not mean the application has identified the owner of the corresponding internal account.

### Account takeover scenario from email merging

Suppose the application already has an internal administrator account with address `admin@company-a.example`. A provider outside company A's management workflow returns the same email string. If the application looks up the account by email and signs the user right in, it has granted admin account privileges based on a claim from an unauthoritative source for that link.

Even when a provider indicates the email is verified, the application still must examine which provider verified it, what verification means, and which linking rules are permitted. Verified email status does not automatically prove two identities in two trust domains belong to the same business account.

### Well-founded ways to link accounts

- A user already signed in to an internal account runs a dedicated linking flow, re-authenticating when appropriate, and proves control over the external identity to be added.
- An authorized administrator prepares the link using a stable identifier from a trusted management source, following an approved provisioning process.
- An invitation or enrollment workflow bound to an organization and a verified identity under an explicit policy, before granting membership and permissions.

Account linking requires transaction binding to avoid accidentally attaching to another session or user. Unlinking also requires control: who is permitted to do it, whether it removes the last sign-in method, and which sessions must be handled after the change.

## 8. Mapping claims to attributes and permissions

A protocol-valid claim still must be interpreted according to application policy. The process should separate two steps:

1. **Ingest information from a verified source:** extract the identifier and attributes that the connection is permitted to provide.
2. **Apply internal rules:** decide which attributes are updated, which memberships are accepted, and which permissions take effect within which scope.

For example, company A's IdP sends a group named `Finance`. The application can map that group to an accountant role in company A. This does not mean every group named `Finance` from every provider receives the same permissions, or that the user gains access to every company's data.

| Received information | Clearly scoped handling | What to avoid |
| --- | --- | --- |
| Subject identifier | Look up by issuer and connection identifier rules | Using subject alone without checking source |
| Display name | Update permitted profile fields | Treating name as a key to find accounts |
| Email | Use per dedicated contact, verification, and linking policies | Automatically merging privileged accounts merely on email match |
| Group or department | Map per organization- and connection-specific configuration | Accepting the string `admin` as system-wide admin privilege |
| Authentication info | Evaluate against mutually agreed assurance levels | Assuming every federated session used MFA or just authenticated |
| Organization code | Match against trusted configuration and membership | Allowing an IdP to self-assert authority over another organization |

### RBAC and ABAC after federation

Federation helps the application identify the subject; RBAC and ABAC help the application decide that subject's permissions.

- With **RBAC**, the application organizes permissions into roles and assigns roles based on internal data or approved mapping rules.
- With **ABAC**, the application additionally evaluates attributes of the user, resource, and context, such as the company owning the invoice, account status, and assignment duration.

A conceptual expression might be:

```text
Allow reading invoice when:
    internal principal is active
    AND membership in target company is active
    AND holds invoice:read permission in that company
    AND invoice is within permitted scope
```

A role claim at sign-in should not be treated as an immutable lifetime permission for the account. You must know when permissions are re-evaluated, which data is authoritative, and how changes reflect in sessions.

### Avoid turning profile edit rights into self-privilege escalation

If users can self-edit their department or group in a data source, the application cannot use that field to grant sensitive permissions without additional controls. Attributes used for authorization must be evaluated regarding both the issuing source and who can modify them.

This applies even when the message is properly signed: a signature proves the message came from an accepted source and was not altered within the protected scope; it does not make a weak attribute-management workflow trustworthy for every purpose.

## 9. Account creation: pre-provisioning or at sign-in?

### 9.1. Pre-provisioning

In a pre-provisioning model, accounts or memberships are created via administrative workflows, HR sources, invitations, or provisioning synchronization. Federated sign-in simply links to an account prepared according to policy.

This approach helps control who can join before any access session exists. However, you must address sync drift, linking external identifiers, and cases where the IdP allows sign-in yet the application has not granted corresponding usage rights.

### 9.2. Just-in-Time provisioning — JIT

**JIT provisioning** creates an account or part of a profile when a user completes their first accepted federated sign-in, if policy allows. Successful authentication is an input condition, not an entitlement to create accounts in every organization.

For example, company A's connection may allow employees from the right identity source to create accounts with basic permissions in company A. Invoice-approval or admin roles require separate workflows. For restricted partners, the application might allow JIT only when a valid invitation exists.

It must be clearly defined:

- Which connections are permitted to create accounts and in which organizations.
- Which identifiers prevent duplicate creation and relink on subsequent sign-ins.
- Which attributes are updated automatically and which are owned by the application.
- What the initial permissions are, whether they expire, and who is accountable.
- When login data is insufficient or conflicting, whether the system denies or routes to a specific resolution flow.

### 9.3. JIT does not replace lifecycle management

Someone who does not sign in again might not trigger login-time attribute updates. If an application updates permissions only via JIT, department transfers or offboarding may not be reflected promptly in existing sessions and permissions.

Therefore, you must coordinate lifecycle sources, synchronization or appropriate notification mechanisms, runtime permission checks, and session policies. Federation, provisioning, and access revocation are related parts, not interchangeable.

## 10. Safe identification flow at the application

The flow below focuses on the identity model after receiving an OIDC response. This is pseudocode for responsibilities, not a guide to implementing the protocol from scratch:

```text
function finishFederatedLogin(callbackRequest):
    transaction = loadAndValidateLoginTransaction(callbackRequest)
    connection = loadApprovedConnection(transaction.connectionId)
    require(connection.status == "ACTIVE")

    result = protocolLibrary.verifyAndCompleteLogin(
        callbackRequest,
        transaction,
        connection.protocolConfiguration
    )

    externalKey = (result.verifiedIssuer, result.verifiedSubject)
    link = findExternalIdentityLink(connection.id, externalKey)

    if link does not exist:
        link = runApprovedEnrollmentOrLinkingPolicy(
            connection,
            result,
            transaction
        )

    principal = loadLocalPrincipal(link.principalId)
    require(principal.status == "ACTIVE")

    membership = loadMembership(principal.id, connection.organizationId)
    require(membership.status == "ACTIVE")

    applyPermittedAttributeMappings(connection, result, principal)
    enforceAuthenticationAssurancePolicy(result, connection)
    recordFederatedLogin(principal.id, connection.id, "SUCCESS")

    return createProtectedApplicationSession(principal.id, connection.id)
```

Several critical responsibilities sit inside the abstract functions:

- The login transaction must be bound to the right initiating session, provider, and operation type. Sign-in and account linking must not be conflated.
- The library must verify the response per protocol and trust configuration; do not merely decode the token and read claims.
- The enrollment or linking workflow must verify its preconditions, rather than defaulting to finding an account by email and attaching the link.
- If the result fails conditions, the system stops or transitions to an appropriate additional verification step before creating a session.
- The new session must be created under the application's session protection policy. Subsequent data endpoints must still check resource permissions.

The example ties one connection to one organization for clarity. If a connection is designed to serve multiple organizations, the step selecting and verifying membership must be explicitly expanded; do not take an arbitrary target organization from input and treat it as approved.

## 11. Multi-organization federation and login routing

A SaaS application may support multiple customers, each connecting to its own IdP. In that situation, **selecting the connection** is a security step, not merely a UI convenience.

### 11.1. Selecting the identity source

The application can use an organization-specific path, UI selection, or email-domain hint to route to a configured connection. However, routing data only helps locate where to begin sign-in.

```text
User enters email with domain company-a.example
    -> suggest company A's connection
    -> authenticate and verify against configured connection
    -> verify internal account and membership
```

A user entering a corporate email does not prove they belong to that company. Similarly, verifying domain ownership for setting up a connection does not automatically verify every human account or business permission within the organization.

### 11.2. Do not let callers pick arbitrary trusted sources

An application should not accept an arbitrary issuer URL from a user and automatically treat it as an authorized login source. Endpoints, metadata, and key-retrieval mechanisms must originate from a controlled trust-configuration workflow.

If dynamic discovery is needed, that capability itself must have clear limits and an acceptance policy. Discovering a syntactically valid endpoint does not mean the organization authorized that endpoint to vouch for its employees.

### 11.3. One person belonging to multiple organizations

Lan can hold memberships in company A and company B with different roles. The application must track the active context clearly and check permissions within each organization. All roles should not be merged into one global permission set applied to all data.

In addition, the login source itself can be a condition of membership. For example, company A allows access to its data only when Lan signs in via the enterprise connection managed by company A. A personal login method linked to the same principal does not necessarily satisfy that policy.

## 12. Federation through a broker or identity hub

Instead of each application connecting directly to every IdP, an organization can use a broker as an intermediary:

```mermaid
flowchart LR
    IdPA["Company A IdP"] --> Broker["Identity Broker"]
    IdPB["Company B IdP"] --> Broker
    IdPC["Partner Identity Source"] --> Broker
    Broker --> App1["Invoicing App"]
    Broker --> App2["Support Portal"]
```

A broker can unify protocols, map attributes, and reduce direct integrations. However, it adds a trust boundary and becomes a high-impact component.

### What must remain clear when going through an intermediary

- Downstream applications directly trust the broker, according to the issuer and identifier rules the broker provides.
- The broker must properly verify each upstream IdP and prevent claims from one organization from being interpreted as permissions in another organization.
- If permissions depend on the upstream login source or authentication level, the broker must pass appropriate information per the trust contract, and applications must know how to evaluate it.
- A strategy is needed to preserve account mappings when adding, changing, or removing upstream IdPs; subjects must not accidentally change, breaking links or merging the wrong people.
- Logs must support connecting the internal principal, the broker-issued identity, and the original identity source within the needed scope.

Trust is not automatically transitive. Just because an application trusts a broker and the broker adds a new connection does not mean that new connection is authorized to supply every user type or permission to the application. The scope of accepted sources must be explicitly decided and enforced.

## 13. Workload identity federation

Federation does not apply only to humans. A workload can use identity evidence from its execution platform to request short-lived credentials in a target system, instead of storing a long-lived access key.

For example, a deployment job or report-processing job is issued a workload-identifying token by the platform. The target system verifies the issuer, subject, intended audience, and accepted conditions, then grants scoped access according to policy.

```text
Workload execution platform
    -> issues scoped identity evidence
    -> target party or token-exchange service verifies
    -> grants permissions or short-lived credentials
    -> workload accesses exact permitted resources
```

Constraints must precisely describe which workloads are trusted: environment, application, job, namespace, or platform-appropriate attributes. You should not trust every workload simply because they share a common issuer.

Workload federation reduces the need to distribute long-lived secrets in appropriate designs, yet does not automatically guarantee least privilege. If policy grants an admin role to every subject from the platform, the blast radius remains very wide.

MFA is a mechanism tied to human authentication across corresponding factors; you cannot literally force a human to enter an MFA code for every machine job. For workloads, focus on execution-origin evidence, permission scope, lifetime, owner, and revocation capability.

## 14. Access lifecycle, sessions, and sign-out

A federated sign-in typically produces multiple objects with distinct lifecycles: the IdP account, the identity link, internal membership, the IdP session, the application session, and issued tokens.

| Change | Impact to define |
| --- | --- |
| User changes email | Are contact details updated or are links affected? Durable links should not depend on email staying constant |
| Employee transfers groups | Which permission sources update, when do old permissions end, and do active sessions still use stale data? |
| IdP account is locked | How are new sign-ins, token refreshes, application sessions, and issued tokens affected? |
| Internal membership is revoked | Does the application block access in that organization even if the user still authenticates at the IdP? |
| An external link is deleted | Does it terminate sessions spawned from that link, and which permitted login methods remain? |
| Connection is terminated | Stop accepting new sign-ins and how are related accounts, sessions, keys, and permissions handled? |

### 14.1. Sign-out has multiple scopes

Signing out at an application may terminate only the application session. The session at the IdP may remain, so a subsequent sign-in can complete quickly under SSO policy.

Conversely, signing out or disabling an account at the IdP does not automatically end sessions in every application immediately. Sign-out synchronization depends on protocols, notification mechanisms, configuration, and how each application handles them. Tabs, devices, and jobs holding tokens can also differ in remaining validity.

Therefore, concrete requirements must be set for sign-out and revocation scope, rather than simply providing a button labeled "sign out everywhere" without a corresponding mechanism.

### 14.2. Key rotation and identity-source incident handling

When an IdP rotates signing keys, the application must fetch and use keys via the configured trust mechanism, with appropriate update and error-handling policies. A key supplied inside a message itself must not be accepted without a trust basis.

If a key or IdP is suspected of compromise, merely stopping new sign-ins may not be enough. You must evaluate sessions already created, still-valid tokens, and accounts or roles JIT-provisioned or mapped during the affected window. Rotating a key does not automatically undo changes that already occurred in the application.

If the IdP is unavailable, new sign-ins may fail. Whether existing sessions may continue must follow design and policy, not bypassing verification to keep running. For sensitive operations, missing mandatory evidence must lead to stopping or requiring appropriate additional handling.

## 15. Common risks and control points

| Risk | Why it happens | Control point in the model |
| --- | --- | --- |
| Accepting responses from unauthorized sources | Application takes arbitrary issuer or key from input | Approved connections, verifying source and keys per trust config |
| Using token for wrong audience | Skipping audience checks or confusing ID token with access token | Check evidence type, audience, and purpose per protocol |
| Binding response to wrong transaction | Missing binding between login initiation and completion | Manage transactions and properly use flow binding mechanisms |
| Message replay | Still-valid evidence reused outside permitted transaction or scope | Check time bounds, transaction binding, and replay protection per protocol |
| Account takeover via email collision | Auto-linking to existing account based on an insufficient attribute | Link via proof-of-control workflow and stable source identifier |
| Crossing organizational boundaries | Company claim or external role applied globally | Bind connection, claim source, membership, and resource scope |
| Privilege escalation via group mapping | IdP or user adjusts overly broadly mapped attributes | Limit mapping authority, separate admin privileges, and audit changes |
| Stale permissions remain valid | Sessions, tokens, or caches have not reflected changes | Clear update policies, lifetimes, and effective revocation |
| Compromised identity source | Trusted party can issue false evidence | Limit trust scope, manage privileges, and plan session/permission remediation |

Federation can reduce the number of places holding passwords and centralize authentication policies, yet also increases the impact if an identity source or trust configuration is compromised. IdP admin accounts, connection administration, and recovery flows must be protected commensurately with the permissions they can influence.

## 16. Auditing and accountability

The system must be able to answer: who signed in, from which source, which principal they mapped to, and where permissions were derived from.

Useful events include:

- Creating, modifying, and disabling connections; changing key sources or attribute/role mappings.
- Starting and completing sign-ins, rejections due to wrong source, insufficient authentication level, or locked internal account.
- Creating or unlinking identity links, JIT account creation, and membership changes.
- Granting, modifying, revoking permissions; performing privileged federation-related operations.
- Resource access actions after sign-in, tied to principal and context needed for investigation.

For example, a sign-in completion event may include correlation ID, connection, internal principal, necessary external identifier, outcome, and reason code. Personal data in logs must be controlled, and avoid logging full assertions, tokens, cookies, or secrets.

Logs must also distinguish **authentication failure** from **authentication succeeded but application denied access**. These two states have different causes and responsible components. The IdP may authenticate Lan accurately, while the application denies access because Lan's membership expired; that is valid authorization behavior.

## 17. Comprehensive example: enterprise customer accessing SaaS

Company A subscribes to the invoicing platform. Authorized administrators establish a connection to the company's IdP; the SaaS operator controls authority to modify configuration and trust scope.

The flow is designed as follows:

1. The connection is bound to company A, issuer, and accepted claim rules.
2. When Lan signs in, the application verifies the protocol and looks up the link using the source-scoped external identifier.
3. If no link exists, the enrollment process checks company A's conditions before creating an account or membership; it does not merge with an existing account merely because of a matching email.
4. The finance employee group can map to the accountant role in company A. Approval and administrative permissions use separate approval workflows.
5. When Lan reads an invoice, the API checks principal, membership, read permission, and the company owning the invoice. Successful federated sign-in does not permit reading company B's data.
6. When Lan changes roles or leaves, the lifecycle source triggers updates and revocation; the system handles active sessions or still-valid access tokens per established requirements.
7. When changing IdPs or terminating contracts, migrating links, preserving principals, and handling permissions are managed as controlled security changes.

In this model, the IdP is responsible for the identity and authentication portion delegated to it. The application retains responsibility for internal accounts, memberships, resource permissions, and enforcing its own policies.

## 18. Questions to describe a complete identity federation

Before proposing a federation integration, find concrete answers to:

1. Who is the IdP, who is the RP or SP, is there a broker, and which source does each party directly trust?
2. Which protocol and flow are used; what evidence must be verified, for which party, and bound to which transaction?
3. What is the scope and stability of the subject identifier; how does the application map it to an internal principal?
4. When emails collide, links are missing, or an identity is found already attached to another account, what is the handling workflow?
5. Which claims may update profiles, which are used for permissions, and who can alter the source of those claims?
6. Who is permitted to create accounts or memberships, is JIT enabled, and how are initial permissions restricted?
7. When do role changes, offboarding, sign-out, key loss, or loss of trust affect sessions and permissions?
8. Can logs trace from the identity source, internal principal, and permission changes to resource actions without leaking secrets?

These answers turn a login connection into a federated identity model with clear trust boundaries, lifecycle, and accountability across the entire IAM system.
