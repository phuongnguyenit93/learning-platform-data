# Identity Provider

## 1. Which actor is an Identity Provider in IAM?

An **Identity Provider (IdP)** is a system that provides authentication results and information about a subject for use by a trusting party. In federated login, an application relies on evidence issued by the IdP to recognize who is logging in under an established trust relationship.

For example, an employee opens an invoice application. The application redirects the user to the organization’s login system. After the user satisfies authentication requirements, that system returns a result per protocol. The application verifies the result, maps the subject to its account, and establishes a session.

An IdP is an **architectural role**, not necessarily a separate product or a single server. One platform may simultaneously manage accounts, perform authentication, and provide identity federation services. An organization may also use multiple IdPs for employees, customers, partners, or different administrative domains.

In the “Actors and roles” chapter, an IdP is viewed as a system actor with explicit responsibilities and trust boundaries. IdP administrators, IdP operators, users, and applications receiving authentication results are distinct actors.

After this lesson, you will be able to explain IdP responsibilities, distinguish it from identity stores and authorization servers, describe its relationship with applications, and recognize limits of SSO and access revocation.

## 2. Components commonly confused with an IdP

| Component | Primary responsibility | Relationship to IdP |
|---|---|---|
| Authoritative identity source | Establishes information such as employment relationships and HR status | May supply lifecycle data to the IdP |
| Directory or user store | Stores accounts, attributes, and group relationships | May be the source the IdP uses when authenticating or issuing claims |
| IdP | Provides authentication results and subject info under trust relationships | The party issuing identity evidence for consumers |
| Relying Party or Service Provider | Receives and verifies identity evidence | Application trusting the IdP per specific configuration |
| OAuth authorization server | Issues tokens in authorization flows | May be the same product as the IdP, yet roles are not identical |
| Resource server | Protects APIs or resources via access policies | Validates access tokens and corresponding permissions per design |
| Provisioning service | Creates, updates, or disables accounts in target systems | Handles account lifecycle, distinct from login |
| Authorization decision service | Evaluates policy for an access request | May use identity attributes, yet cannot be replaced by authentication alone |

A directory containing users does not automatically become an IdP without mechanisms to deliver authentication results per protocol and trust relationships. Similarly, an authorization server that only issues access tokens for applications does not implicitly provide user login functionality.

In OpenID Connect (OIDC), the role providing authentication services is called an **OpenID Provider (OP)**, and the consuming application is the **Relying Party (RP)**. In SAML, the roles are typically called **Identity Provider (IdP)** and **Service Provider (SP)**.

## 3. What is an IdP responsible for?

### 3.1. Handling authentication within managed scope

An IdP may directly authenticate local accounts or forward authentication to another trusted identity source. Mechanisms may include passwords, passkeys, MFA, or policy-appropriate methods.

If the IdP manages authentication methods, it must also manage registering, changing, disabling, and recovering those methods. A strong login step can be weakened if recovery procedures allow others to easily take over the account.

Successful authentication shows the subject satisfied the applied mechanism in that context. It does not by itself prove every real-world detail about the user. For example, proving control of an email address does not confirm that person’s job title or approval authority.

### 3.2. Issuing evidence to authorized recipients

The IdP supplies protocol-compliant evidence bound to the subject, issuer, recipient, and required validity conditions. Recipients must verify the evidence before using it.

Do not treat an IdP merely as something returning a JSON containing a username. If an application accepts self-declared data without checking source, context, and integrity, the trust relationship has been bypassed.

### 3.3. Managing authentication sessions at the IdP

An IdP typically maintains its own login session. This session supports SSO: when a user visits another application, the IdP can reuse the existing authentication context if policy permits.

Applications can still require fresh authentication or an appropriate assurance level for sensitive operations. Having an SSO session does not mean every subsequent request is permitted to bypass additional authentication conditions.

### 3.4. Providing relevant attributes and audit trails

An IdP may supply identifiers, select profile attributes, or authentication context details the application is authorized to receive. A claim is a statement about a subject or context, not proof the application can bypass its own permission policies.

The IdP also records events such as logins, authentication failures, method changes, and evidence issuance according to system capabilities. However, the IdP usually cannot observe every business action occurring inside an application after login. Complete auditing requires data from both sides.

## 4. Trust relationships between applications and IdPs

### 4.1. Trusting an IdP must be scoped

An application should not accept any token with a valid signature from anywhere. It must know who issued the evidence, who it is intended for, and which flow it is used in.

Elements commonly needing definition include:

| Element | Question to answer |
|---|---|
| Issuer | Exactly which identity domain does the application accept? |
| Trusted keys or metadata | From which source is integrity-verification data fetched and updated? |
| Recipient / audience | Was the evidence actually issued for this client or resource? |
| Flow and callback endpoint | Was the result returned to the registered destination and matching the pending request? |
| Subject | Within what scope is the identifier meaningful and stable? |
| Lifetime | Is the evidence still valid and meeting time conditions? |
| Authentication context | Is there sufficient info to evaluate level or recency of authentication when needed? |
| Tenant and account type | Does the subject belong to a domain permitted to access the resource? |
| Used attributes | Does the issuer have authority to establish those attributes? |

Source info and trusted keys must be managed via configuration or protocol-verified discovery mechanisms. Do not take an arbitrary key URL from caller-sent data and treat any token verified by that key as trustworthy.

### 4.2. A valid signature is not enough to accept

A token may have a valid signature yet be issued for another application, from an unaccepted domain, or already expired. Verification must follow the token type and protocol in use.

Similarly, tokens from a test environment should not be accepted in production merely because the same operator runs both. Trust relationships must preserve environment and resource boundaries.

### 4.3. User identifiers must have a source

In OIDC, the pair of issuer and `sub` is critical data to identify a subject within the context of a verified token. A `sub` value standing alone is not a global identifier across all IdPs.

Some configurations use different identifiers per client or client group. You should not assume the same person always has the same `sub` across all applications, nor automatically merge accounts by email to compensate for that difference.

Applications should store an explicit mapping between external identities and stable internal accounts. Creating or modifying mappings is a security operation because it can determine who receives an existing account’s data and permissions.

## 5. Example OIDC flow with Authorization Code and PKCE

A common pattern is an application using the Authorization Code flow with PKCE. The diagram below depicts conceptual responsibilities and does not replace detailed protocol implementation requirements.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant RP as RP application
    participant OP as IdP or OpenID Provider
    participant API as Protected API
    User->>Browser: Open application
    Browser->>RP: Request login
    RP->>RP: Prepare request and flow-protection context
    RP-->>Browser: Redirect to OP
    Browser->>OP: Request authentication per protocol
    User->>OP: Satisfy authentication method and MFA if required
    OP-->>Browser: Redirect back to RP with authorization code
    Browser->>RP: Send response to registered endpoint
    RP->>OP: Exchange code with PKCE verifier and client auth if applicable
    OP-->>RP: ID token and tokens issued per valid request
    RP->>RP: Verify response, tokens, and map subject
    RP-->>Browser: Establish application session
    RP->>API: Call API with appropriate access token if issued
    API->>API: Verify token and resource permissions
    API-->>RP: Result within permitted scope
```

Points to understand accurately:

- An authorization code is an intermediate result, not evidence for the application to decode into an identity on its own.
- PKCE binds exchanging the code to data prepared for that flow initiation; it does not replace other protocol checks.
- The application must protect and check flow context, including values like `state` or `nonce` when used per protocol design.
- Client authentication depends on client type. A secret embedded in public browser code cannot be treated as a secret known only to the client.
- The RP must verify the ID token per OIDC, including relevant conditions such as issuer, audience, lifetime, and request context.
- An application session is established only after necessary checks succeed.

Use proven, properly configured protocol components rather than hand-rolling token handling based on string decoding. Being able to read token contents does not prove the token is valid.

### Distinguishing ID token and access token

| Artifact | Purpose | Primary consumer |
|---|---|---|
| ID token in OIDC | Conveys authentication result and subject info per protocol | RP receiving login result |
| Access token | Grants access to resources within granted scope | Resource server protecting APIs or resources |
| Refresh token if issued | Requests new tokens per authorization server conditions | Client permitted to use it |
| Application session cookie or ID | Links requests to a session at the application | Application managing that session |

Do not default to using an ID token as an access token for every API. An API must receive the type of evidence it was designed to verify, with the right audience and permissions.

An access token also does not have to be in JWT format. A system may use opaque tokens with online introspection, or self-contained tokens verified against trusted configurations. Handling must not be inferred merely because a token looks like a decodable string.

## 6. IdPs in SAML and cross-domain federation

### 6.1. IdP and Service Provider in SAML

In SAML, the IdP provides assertions to the SP per federation configuration. The SP must verify messages and assertions per protocol, including relevant conditions such as issuer, integrity, recipient, lifetime, and request context.

Do not merely read a username field in a SAML message and create a session. Processing must use appropriate protocol-supporting components, because verification correctness matters more than extracting an attribute.

After receiving a valid assertion, the SP still maps accounts, establishes sessions, and applies its own permissions. SAML does not automatically solve creating or disabling every account in the application.

### 6.2. An IdP can also rely on another IdP

An organization may operate an intermediary layer receiving identities from partners and issuing results to internal applications. This layer is often called an identity broker or federation broker depending on architecture.

The application receives results from the direct issuer it trusts. The intermediary is responsible for verifying incoming evidence, mapping subjects, and passing attributes or assurance levels consistent with policy.

Do not assume all attributes from external sources carry the same trustworthiness as organization-managed data. For example, a partner being allowed to authenticate their own employees does not mean they can assign internal administrative roles on the receiving organization’s resources.

## 7. SSO and independent session lifecycles

**SSO — Single Sign-On** helps users access multiple applications based on a reusable session or authentication context at the IdP. Applications still have their own sessions and their own access conditions.

A system can simultaneously have:

| State or object | Managed by whom? | What to watch out for |
|---|---|---|
| Account at IdP | IdP and related lifecycle processes | Disabling the account can prevent new authentications |
| SSO session | IdP | Ending this session does not implicitly end all application sessions |
| Application session | Application or session service | Has its own lifetime, conditions, and revocation mechanisms |
| Grants and refresh tokens | Authorization server and client per protocol | Continued usability depends on policy and revocation mechanisms |
| Issued access tokens | Issuer and resource server per design | May continue being accepted for their remaining lifetime |
| Application accounts and permissions | Application and provisioning process | Do not disappear automatically when the user can no longer log in at the IdP |

Therefore, application logout, IdP logout, token revocation, and account disabling must be distinguished. Federated logout mechanisms can aid coordination, yet take effect only within the scope of parties that implemented and configured them.

Changing a password or resetting MFA also does not prove all old sessions and tokens have lost validity. When urgent revocation is needed, you must know which access paths are blocked immediately, which have latency, and which mechanisms support additional blocking.

## 8. IdP and identity lifecycle management

### 8.1. Data sources and responsibilities must be clear

An IdP may receive data from HR systems, directories, partner workflows, or customer registration sources. It must be determined which source is authoritative for each piece of information.

For example, HR confirms employment relationships; application teams decide business permissions; the IdP uses permitted info to apply login policies and issue claims. A user-editable department field should not become a source automatically granting sensitive permissions.

### 8.2. Login and provisioning are two different flows

An application may create an account upon a user’s first login if designed that way. This is commonly called just-in-time provisioning. It still needs policy defining who may have an account created, which initial permissions are received, and how mapping occurs.

In another architecture, a provisioning workflow creates accounts beforehand and syncs status afterward. SCIM is a protocol that can be used for provisioning and updating accounts and groups when supported by the parties.

Regardless of the approach, post-registration lifecycle must be checked: role transfers, contract endings, account closures, and lingering permissions. Enabling SSO does not automatically complete these tasks.

### 8.3. Permission changes and revocation can have latency

A group or role claim placed inside a token reflects data at issuance time according to how the system builds tokens. If groups change later, old tokens do not necessarily change their contents automatically.

Applications and APIs must decide how to update permissions: read live status, use appropriately bounded session or token lifetimes, process change notifications, or apply supported revocation mechanisms. The choice must reflect the risk and operational requirements of each resource.

## 9. IdP supports authorization but does not replace it

An IdP can supply attributes and role info, yet the application still must decide permitted actions on specific resources.

Suppose a valid ID token indicates the user belongs to group `finance`. That alone is not enough to conclude the user can read every invoice of every customer. The application also needs to check tenant, work relationships, data scope, and resource state per policy.

| Received information | What can it support? | What not to infer automatically |
|---|---|---|
| Subject identifier | Mapping to the right account | The subject holds all permissions in the application |
| Managed groups or roles | Evaluating part of an RBAC policy | Role names share the same meaning across every application |
| Organizational attributes | Evaluating ABAC conditions when source is authoritative | User can access every tenant with the same organization name |
| Authentication context info | Checking requirements on authentication level or recency | Every sensitive operation is permitted |
| Verified email | Supporting profile or communication within verification scope | User owns a historical account with matching email or holds a claimed title |

RBAC organizes permissions by roles; ABAC additionally evaluates attributes and context. Both require clear definitions of data sources and enforcement. Do not trust a client-sent claim without a valid verification mechanism.

Values representing authentication levels also need agreed meaning across parties. A string named “MFA” does not carry the same assurance across every identity source.

## 10. Scope with workload identities

Not only humans need identity evidence. A workload such as a service, pipeline, or job can obtain evidence from its execution environment and exchange it for temporary credentials at a target system.

In these architectures, the term workload identity provider may be used for the party issuing evidence accepted by the target service. Specific protocols, evidence types, and trust conditions must be examined; do not assume this is an interactive human OIDC login session.

Important questions include:

- What does the issuer prove about the workload and where it runs?
- Which audience is the evidence intended for?
- Which repository, environment, namespace, or attributes are actually guaranteed and verified?
- Which workloads may assume which roles and for what duration?
- Are permissions at the target resource restricted by duty?

Simply trusting evidence coming from a familiar CI platform is too broad if many unrelated projects can obtain evidence from that same platform. Trust relationships must restrict exact permitted sources and contexts.

Interactive MFA suits humans managing configurations or initiating sensitive operations; workloads need appropriate automated credential-acquisition mechanisms. Do not use an operator’s personal account as the identity running a service merely because that account already has SSO.

## 11. Operating an IdP as a critical component

### 11.1. Protecting administrative permissions

IdP administration can alter authentication methods, account bindings, accepted issuers, or data used to grant permissions. A compromised admin account can affect many applications that trust that IdP.

Permissions must be separated by duty, administrator authentication protected, sensitive changes controlled, and activities logged. User support, MFA reset, client editing, and key management do not necessarily belong to the same role.

Permissions to deploy code or control workloads operating the IdP must also be treated as privileged paths. Do not audit only accounts labeled admin in the UI.

### 11.2. Managing keys and trust metadata

Signing keys or related cryptographic material must be protected, with lifecycles and change procedures. Recipients must have ways to update verification data from trusted sources.

During routine key rotation, issued tokens or evidence and how recipients cache them must be considered. Changing a key at the IdP does not guarantee all applications have updated immediately. Conversely, removing verification keys too early can cause still-valid evidence to stop working unexpectedly.

When key compromise is suspected, handling may differ from scheduled rotation. You must know the capability to stop accepting affected evidence at recipients and the limits of each mechanism. Do not assume every resource server reflects changes instantaneously.

### 11.3. Availability and failure behavior

An IdP outage can block new logins or cause new token acquisitions to fail. Some existing application sessions or valid access tokens may continue working, depending on design.

APIs verifying self-contained tokens can keep operating if they already hold required trust data. APIs depending on online token introspection have an added dependency on the introspection service. Each choice affects availability and speed of reflecting status changes differently.

Failure behaviors must be predefined for login, step-up authentication, token refresh, and sensitive operations. Do not drop authentication or authorization checks merely because the IdP is temporarily unavailable.

If an emergency administrative plan exists, it must limit purpose, protect credentials, record usage, and test recovery capability. An emergency path should not become a normal login method to bypass policy.

### 11.4. Auditing and personal data

It should be possible to link events at the IdP with application sessions and actions at resources using appropriate identifiers. Do not log full tokens, passwords, or recovery codes to facilitate event correlation.

Applications should receive only attributes needed for defined purposes. Releasing full profiles and group lists to every client can increase shared sensitive data and create unnecessary dependencies.

An IdP can observe a person’s login activities across multiple applications. Therefore, log access rights, intended usage, and retention periods must be governed, not focusing solely on protecting credentials.

## 12. Example: departed employee still has an application session

Suppose a company has an IdP for employees and an invoice application using OIDC. Provisioning maintains application accounts; the invoice API checks access tokens under its own design.

### 12.1. Before departure

The employee logs in via the IdP and satisfies MFA. The application verifies the ID token, maps to an internal account, creates a session, and applies permissions on invoices. The API verifies access tokens intended for it alongside resource permissions.

### 12.2. When the authoritative source records departure

Lifecycle workflows request disabling the account at the IdP and the application. However, the connector updating the application fails. The application session remains; an issued access token still has remaining lifetime.

If concluding merely “locked at IdP so access is no longer possible”, the organization can miss active paths. Separate actions are needed:

1. Confirm the account at the IdP cannot perform new authentications as required.
2. Handle related sessions, grants, and refresh tokens per supported mechanisms.
3. Complete disabling or restricting the account at the application.
4. Terminate the application session within the needed scope.
5. Determine until when old access tokens are accepted by APIs and any additional blocking options.
6. Verify outcomes at target systems, clearly noting incomplete parts.

Specific actions depend on system capabilities and designed policies. The goal is understanding all access paths, rather than assuming one account change automatically propagates everywhere instantly.

### 12.3. Responsibilities of the actors

HR establishes the lifecycle event. IAM administrators manage policies and integrations. Operators handle failures and verify results within their permission scope. The application team is responsible for application sessions and access checks. The IdP executes authentication and issues evidence within its scope.

If the employee previously owned a workload that is still needed, ownership must be transferred and personal management permissions revoked. Workloads should have dedicated identities; they should not depend on that person’s login account.

## 13. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| “An IdP is a users database.” | Identity stores and services providing authentication results are distinct responsibilities, though they may sit in the same product. |
| “Every OAuth server is a user IdP.” | Issuing access tokens does not automatically mean providing user login or authentication results. |
| “A token with a valid signature works for any application.” | Issuer, audience, lifetime, and protocol conditions must be checked. |
| “ID tokens are used to call every API.” | APIs require evidence types, audiences, and permissions matching resource protection design. |
| “With SSO, managing application accounts is unnecessary.” | Accounts, permissions, and sessions at applications still have their own lifecycles. |
| “IdP authentication succeeding means having all permissions.” | Applications and APIs still must authorize actions and resources. |
| “Locking an IdP account immediately ends all access.” | Sessions and tokens at related parties may remain valid per design. |
| “Same email means same account.” | Verified mappings and evidence within the right scope are required. |
| “IdP redundancy means skipping checks during outages.” | Availability must come with designed failure behavior that still protects access. |
| “An IdP logs all user activities.” | Business actions require logs from applications and resources, with appropriate correlation mechanisms. |

## 14. Questions to answer before integration

An IdP integration can be evaluated using these questions:

1. Exactly which issuers, tenants, and subject types does the application accept?
2. Have protocols, token or assertion types, and verification methods been defined?
3. How are clients, callback endpoints, and flow-protection requirements configured?
4. How are external identifiers mapped to internal accounts?
5. Which attributes are trusted for profiles, and which are used for granting permissions?
6. Who creates, updates, and disables application accounts?
7. What are the lifetimes, refresh conditions, and revocation mechanisms for sessions and tokens?
8. When a user changes duties or leaves, where does revocation take effect and after how long?
9. When the IdP or sync channel fails, what behavior will each access type have?
10. Can authentication events be correlated with application actions without exposing credentials?
11. Who may modify trust configurations, clients, recovery methods, and keys?
12. How are remaining local login paths or exceptions managed?

This list clarifies responsibilities and design. A user logging in successfully once proves only a small part of integration, not covering authorization, lifecycles, and incidents.

## 15. Key takeaways

- An IdP supplies authentication results and subject info to trusting parties under specific protocols and scopes.
- Directories, IdPs, authorization servers, provisioning services, and authorization systems may share one product yet hold distinct responsibilities.
- Recipients must verify evidence; a valid signature or readable content is insufficient for acceptance.
- ID tokens, access tokens, refresh tokens, and application sessions serve different purposes.
- SSO supports login experience; accounts, permissions, sessions, and tokens still require lifecycle management.
- Claims only hold value per trusted source and semantics; applications still enforce permissions on resources.
- IdP administration, keys, recovery, availability, and auditing must be protected commensurately with blast radius.
- Access revocation must be verified across relevant paths, rather than relying solely on account status at the IdP.
