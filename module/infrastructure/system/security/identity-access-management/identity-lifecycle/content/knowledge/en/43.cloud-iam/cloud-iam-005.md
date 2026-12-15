# Federated cloud access

**Chapter:** Cloud IAM  
**Lesson:** Federated cloud access  
**Context:** Identity lifecycle management in Identity and Access Management (IAM) under the **Joiner–Mover–Leaver (JML)** model; connecting IdP, SSO, SCIM, RBAC/ABAC, workload identities, auditing, and reducing residual access.

## 1. What is federated cloud access?

**Federated cloud access** allows a cloud system to **trust identity or credential evidence issued by another system**, and then use that trust relationship to identify a subject and enforce access permissions. Users or workloads can obtain cloud access sessions through an **Identity Provider (IdP)** or trusted issuer, instead of storing separate passwords or long-lived access keys in every location.

Examples:

- An employee uses a corporate account and multi-factor authentication at the IdP to sign in to the AWS console, receiving the exact approved role in a production account.
- An operations team signs in to Microsoft Entra ID and is authorized by Azure RBAC on a subscription or resource group.
- A partner uses an external IdP to access a Google Cloud project through an appropriate workforce federation mechanism.
- A CI/CD pipeline presents an OIDC token describing the workload and execution context; the cloud validates the token, checks trust, and issues short-lived credentials for staging deployment.

All these examples involve a trust relationship between identity domains, yet **subject identification, permission mapping, token types, and access session lifecycles differ**.

**Core objective:** Authenticate identities at a trusted source, grant permissions strictly where used, and verifiably revoke access when humans or workloads change status.

### 1.1. Distinguishing federation, SSO, provisioning, and authorization

| Concept | Problem solved | What it does not guarantee on its own |
| --- | --- | --- |
| **Federation** | Establishes trust between an IdP/issuer and a cloud relying party/service | Does not guarantee permissions are least-privilege or revoked |
| **Single Sign-On (SSO)** | User signs in once and accesses multiple applications per policy | Does not mean all applications share a single account lifecycle |
| **SAML/OIDC** | Protocols and structures for identity/sign-in proof in federation | Does not define all IAM resource permissions on its own |
| **OAuth 2.0** | Authorization framework for a client to obtain access tokens for a resource server | OAuth 2.0 by itself is not a complete identity sign-in protocol |
| **SCIM/provisioning API** | Creates, updates, and disables users/groups in supported systems | Does not automatically terminate sessions and is not a universal API to assign every cloud role |
| **RBAC/ABAC and cloud IAM** | Evaluates which actions a principal may perform on which resources | Does not automatically know HR status without appropriate integration and controls |
| **JML/IGA** | Orchestrates permissions across lifecycle, approvals, reconciliation, evidence | Does not replace cloud authentication or authorization engines |

Common pitfall: **successful sign-in does not guarantee resource access**, and **locking an account in the IdP does not guarantee every issued token, session, or cloud key is immediately invalidated**.

## 2. Roles and trust boundaries in the architecture

| Component | Function | Example |
| --- | --- | --- |
| **Authoritative data source** | Decides whether an identity is valid, its unit, and when it expires | HRIS, contractor management system, workload registry |
| **Identity Provider (IdP)** | Authenticates identities, manages attributes, groups, and authentication factors | Corporate IdP |
| **Issuer** | Signs and issues tokens/assertions verified by target systems | OIDC issuer of an IdP or CI/CD |
| **Relying Party (RP)/Service Provider (SP)** | Consumes identity proof, establishes sessions, or selects principals | Cloud console application or federation service |
| **Cloud IAM / Security Token Service** | Maps identities, enforces trust, issues temporary sessions, and evaluates permissions | AWS IAM/STS, Azure identity/RBAC, Google Cloud IAM |
| **Principal / Role** | Represents the subject or permissions assigned/assumed in the cloud | Federated user, role session, service account |
| **IGA/lifecycle workflow** | Executes Joiner–Mover–Leaver and reconciles entitlements | Permission approval/revocation workflows |
| **Audit/SIEM** | Collects authentication, token exchange, grant, and API usage logs | IdP logs, cloud audit logs, SIEM |

A single user identity does not necessarily equal a single cloud principal: one person may hold permissions across multiple accounts/subscriptions/projects, while a federated session may map them to a role session. Hence, JML records must link **a stable source identifier** to each principal, role, and entitlement at target clouds.

### 2.1. Overall federated access architecture

~~~mermaid
flowchart TD
    HR["HRIS / HR source<br/>Joiner - Mover - Leaver"] --> IGA["IGA / Identity Lifecycle<br/>Desired access + approval"]
    IGA --> IDP["IdP / Directory<br/>Users, groups, MFA"]
    IGA --> PROV["SCIM / provisioning API<br/>Update supported targets"]
    IDP -->|"SAML / OIDC"| RP["Cloud federation / relying party<br/>Verify issuer, audience, signature"]
    RP --> MAP["Principal and role mapping<br/>Trust + scope + policy"]
    MAP --> CLOUD["Cloud APIs / Console<br/>Resources and data"]
    REG["Workload registry<br/>Owner + repo + environment"] --> CI["Workload issuer / CI-CD<br/>Short-lived OIDC token"]
    CI --> RP
    PROV --> CLOUD
    IGA -.-> AUD["Logs / SIEM / reconciliation"]
    IDP -.-> AUD
    RP -.-> AUD
    CLOUD -.-> AUD
~~~

This is a logical diagram: a provider may combine multiple layers or support distinct flows for workforce and workloads. **SCIM is not a protocol for issuing cloud credentials**, and federation does not automatically create or delete every target account.

### 2.2. Establishing trust relationships

A trust configuration must answer:

1. **Who is trusted?** Which issuer/IdP/tenant, which signing keys, and how keys are rotated?
2. **Trusted for what purpose?** Does the token carry the right audience/recipient for the consuming service?
3. **Which subject is trusted?** Which stable identifier and which groups/attributes/claims are accepted?
4. **Exchanged for what permissions?** What are the actual roles, scopes, and entitlements at the target cloud?
5. **Trusted for how long?** When do the token/assertion, cloud session, and temporary credentials expire?
6. **Who is accountable?** Owners on both sides, configuration change workflows, revocation, and incident response?

Trust broader than needed creates risk even when the rest of SSO works properly. For example, a trust allowing any repository within a CI/CD organization to obtain a deployment role expands the set of workloads able to use that role beyond intent.

## 3. Identifiers, claims, and mapping mechanisms

Federation requires a way to identify the source identity and correlate it with a target identity or role:

- **Issuer:** System issuing the token/assertion; must be precisely identified.
- **Subject:** Subject identifier managed by the issuer; usually the pair **issuer + subject** must be evaluated together.
- **Audience / Recipient:** Intended target receiving and consuming the proof.
- **Groups/roles/attributes:** Data used to select entitlements if trusted.
- **Expiration/issued-at:** Validity window of the proof.
- **Authentication context:** Assurance level and authentication method confirmed per protocol/system.

**Do not match identities solely by display name or email address.** Emails can change or be recycled; records from different issuers can carry the same email without representing the same person. Correlation requires a durable, properly namespaced identifier and a verification workflow.

### 3.1. Identity map from source to target permissions

Sample governance record:

| Field | Fictional value | Purpose |
| --- | --- | --- |
| Source identity ID | EMP-5172 | Links to HRIS and JML events |
| Issuer | idp.company.example | Distinguishes trusted identity source |
| Subject | directory-object-8c2 | Identifies the user within the issuer |
| Federation target | production-read-access | Governed trust relationship |
| Cloud scope | One production AWS account | Restricts boundary |
| Entitlement | IncidentReadOnly | Approved permission |
| Approver/owner | Platform Security / Service Owner | Accountability for granting and revoking |
| Effective dates | Per contract and event | Validity window of the permission |
| Last verified | Per reconciliation record | Evidence of state at target system |

For **external users**, additionally record the internal sponsor, partner organization, access purpose, and expiration date; do not depend on the partner self-reporting when personnel depart.

## 4. SAML 2.0 in user federation

**Security Assertion Markup Language (SAML) 2.0** is commonly used for SSO between a corporate IdP and cloud consoles/applications. After authenticating the user, the IdP issues a **SAML assertion** containing the subject and relevant attributes/conditions. The Service Provider (SP) verifies the assertion and establishes a session or maps to an appropriate role.

### 4.1. Conceptual SAML flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant SP as Cloud Service Provider
    participant ID as Corporate IdP
    participant IAM as Cloud IAM / Role mapping
    U->>SP: Open console
    SP-->>U: Redirect to IdP
    U->>ID: Authenticate + MFA per policy
    ID-->>U: SAML response/assertion
    U->>SP: Submit assertion via browser
    SP->>SP: Verify signature, issuer, recipient, audience, lifetime
    SP->>IAM: Map subject/groups to approved permissions
    IAM-->>SP: Appropriate principal/role/session
    SP-->>U: Access cloud console per permissions
~~~

The diagram shows an **SP-initiated** flow; systems may also support **IdP-initiated** or other exchanges. Exact support and steps must follow documentation of the IdP and target cloud.

### 4.2. Critical SAML checks

**Signature:** Verify the XML signature against the trusted IdP configuration; ensure the verified data is the exact data used for authentication/role mapping. Do not merely check that the document "contains" a signature.

**Issuer:** The assertion must originate from the IdP configured for that trust relationship.

**Audience, Destination, Recipient:** Proof may only be accepted at the intended SP/service; prevent misuse of assertions issued for another application.

**Timing:** Check validity conditions, `NotBefore` and `NotOnOrAfter` (where present), reasonable clock skew, and appropriately short lifetimes.

**InResponseTo and replay protection:** When using request/response correlation, the SP must verify correlation; where appropriate, detect stale or replayed assertions.

**Subject and role mapping:** `NameID`/attributes must be governed; never grant privileged roles solely based on an attribute string supplied by an untrusted source.

**Certificate rollover:** When the IdP rotates signing certificates, update metadata/trust via an approved workflow to avoid sign-in outages or trusting an invalid issuer.

### 4.3. SAML does not solve deprovisioning by itself

An IdP can refuse to issue new assertions after an account is disabled, yet previously created cloud sessions may continue until expiration or revocation via target mechanisms. Therefore, **Leaver** must check assigned permissions, cloud-local accounts, credentials, and active sessions.

## 5. OIDC and OAuth 2.0 in federation

**OpenID Connect (OIDC)** is an identity layer built on top of OAuth 2.0. OIDC gives a client a way to confirm a sign-in event and receive an **ID token**, typically a JWT, from an issuer. An **OAuth 2.0 access token**, by contrast, authorizes requests to a resource server per granted permissions.

Never substitute an **ID token for an access token** on an API requiring an access token. Validate tokens according to their intended purpose, verifying **issuer, audience, expiration, signature, subject, and flow/protocol requirements**.

### 5.1. Common JWT components

Illustrative payload example (not a real token, unsigned):

~~~json
{
  "iss": "https://issuer.example.org",
  "sub": "repo:example-org/learning-api:environment:staging",
  "aud": "cloud-token-exchange",
  "iat": 1795420800,
  "exp": 1795421400,
  "repository": "example-org/learning-api",
  "environment": "staging"
}
~~~

Custom claim names outside standard claims depend on the issuer. **A JSON payload is trivial to read or forge; only a validly signed token issued by a trusted issuer, intended for the right audience, unexpired, and satisfying all conditions may be accepted.** Never validate by base64-decoding the payload and blindly trusting claim contents.

### 5.2. Validating OIDC tokens properly

- Configure issuer/metadata and JWKS (public signing keys) from the authoritative source, and manage key rotation.
- Verify signatures using configured/allowed algorithms; reject unexpected algorithms.
- Verify issuer and audience match the exact receiving service.
- Verify expiration, `nbf` (not-before) where applicable, and reasonable clock skew.
- Verify subject/claims match exact format and values required by trust policy.
- Enforce CSRF, replay, and flow-specific correlation checks such as `state`/`nonce` for appropriate OIDC sign-in flows.
- Protect tokens in transit, storage, and logs; avoid logging raw bearer tokens in telemetry.

**OIDC federation for workloads** typically uses a JWT asserting workload identity to exchange for **temporary cloud credentials**; this flow differs in nature from interactive user sign-in to a web app.

### 5.3. Workload token exchange example

~~~mermaid
sequenceDiagram
    participant P as CI/CD Pipeline
    participant I as CI OIDC Issuer
    participant STS as Cloud Federation / STS
    participant IAM as Cloud IAM
    participant API as Cloud API
    P->>I: Request OIDC token for job
    I-->>P: Signed token with subject/audience/expiry
    P->>STS: Send token to exchange for permissions
    STS->>STS: Verify issuer, signature, aud, sub, exp
    STS->>IAM: Check trust and role/principal permissions
    IAM-->>STS: Permitted per conditions
    STS-->>P: Temporary credentials
    P->>API: Call staging deployment API
    API->>IAM: Evaluate permissions on resource
    IAM-->>API: Allow or Deny
    API-->>P: Operation result
~~~

Proving a token belongs to a pipeline does not mean the pipeline is allowed to call every API: **trust permits identity exchange, while permissions determine subsequent execution capability**.

## 6. How do workforce and workload federation differ?

| Comparison dimension | Workforce federation | Workload federation |
| --- | --- | --- |
| Subject | Employees, partners, contractors, administrators | Applications, containers, VMs, jobs, CI/CD |
| Identity source | HRIS/partner system, IdP, directory | Workload registry, runtime platform, CI issuer |
| Primary proof | SAML assertion, OIDC token, interactive sign-in session | Platform OIDC token, workload attestation, or supported federation mechanism |
| Authentication controls | MFA, device management, risk policies | Constrain issuer, repository, branch, environment, runtime identity |
| Authorization | Groups, roles, assignments, permission sets | Managed identities, roles, service accounts, workload principals |
| Lifecycle | Onboarding, team/role change, offboarding | Service creation, environment/owner change, pipeline/workload retirement |
| Risks | Stale sessions, guest accounts, direct grants | Broad trust, static keys, ownerless jobs, tampered pipelines |
| Evidence | IdP events, JML events, roles/scopes, audit logs | Build/job IDs, token exchange events, workload owner, IAM logs |

In both cases, avoid depending on **long-lived credentials** when the provider supports federation/managed identity and short-lived credentials. However, short lifetimes do not compensate for an overly broad trust policy: anyone able to obtain a valid token can repeatedly exchange it for new sessions until the trust is fixed.

## 7. AWS: federated cloud access

AWS offers several federation mechanisms for users and workloads; do not treat them as a single identical flow.

### 7.1. Workforce: AWS IAM Identity Center

**AWS IAM Identity Center** can integrate with a corporate identity source and provision access across multiple AWS accounts via **permission sets** and **assignments**. Users typically authenticate via configured SSO; IAM Identity Center manages the necessary permission resources in target accounts.

Logical flow:

1. IdP authenticates the employee and enforces MFA/sign-in policies.
2. Employee accesses the corporate-configured portal or access endpoint.
3. System identifies assigned accounts and permission sets.
4. Employee selects an authorized role; the AWS session receives corresponding credentials/role access.
5. AWS IAM evaluates resource operations against roles, policies, and applicable boundaries.

**A permission set is not another name for an arbitrary IAM role manageable independently in every account.** IAM Identity Center orchestrates deploying required roles and assignments; when JML modifies access, verify permissions at both the IAM Identity Center layer and the target account.

### 7.2. Workforce: direct SAML federation

AWS also supports direct **SAML 2.0 federation** configurations allowing users to receive AWS role sessions via an IAM role, using operations such as **AssumeRoleWithSAML**. Control the trusted IdP, SAML assertions, role mapping, trust policies, permission policies, and session duration.

### 7.3. Workload: OIDC and AssumeRoleWithWebIdentity

For workloads outside AWS, configure an **IAM OIDC identity provider**, trust policy, and role to receive temporary credentials via **AssumeRoleWithWebIdentity** where supported. The pipeline presents a token signed by the issuer, AWS verifies the trust relationship and conditions, and issues a role session.

Illustrative business requirement:

~~~yaml
# Pseudocode, NOT deployable AWS trust policy JSON
provider: AWS
role: learning-staging-deployer
trustedIssuer: approved-ci-issuer
expectedAudience: cloud-sts-audience
subjectConstraints:
  repository: example-org/learning-api
  environment: staging
permissionScope:
  account: learning-staging
  allowedActions:
    - deploy-approved-service
    - read-deployment-artifacts
sessionDuration: short
owner: learning-platform-team
~~~

Claim values and trust condition attachments must match the issuer and AWS-supported IAM condition keys. This pseudocode illustrates security requirements only and **cannot be copied verbatim to grant permissions**.

### 7.4. Post-federation policy controls

- **Trust policy:** Who is allowed to assume the role?
- **Permissions policy:** Which actions on which resources can the role session execute?
- **Session policy/conditions:** Is the session further constrained?
- **SCP/permission boundary and other constraints:** Which account/organization/principal limits apply?
- **Resource policy:** Does the resource carry additional grant paths or specific conditions?

A valid assertion does not bypass IAM boundaries. When revocation occurs, understand **AWS STS credential lifetimes and appropriate session-blocking/revocation mechanisms**, never assuming locking the IdP makes already-issued STS tokens vanish.

## 8. Azure and Microsoft Entra: workforce, workload, and RBAC

**Microsoft Entra ID** commonly acts as the organization's IdP and identity system. In Azure, principals receive **Azure RBAC role assignments** at a management group, subscription, resource group, or resource to perform permitted resource operations.

### 8.1. Workforce: sign-in and resource authorization

Users authenticate against Microsoft Entra ID; sign-in conditions such as MFA, Conditional Access, or device management apply per organizational configuration. After sign-in, resource permissions are evaluated via **Azure RBAC** and related service authorization mechanisms.

**Entra directory roles** and **Azure RBAC roles** serve different purposes. Someone with identity administration rights in the directory does not implicitly hold every Azure resource role; conversely, a subscription owner does not implicitly hold tenant-wide identity administration rights.

### 8.2. Workforce from external organizations

Microsoft Entra provides mechanisms for external identities, such as **B2B collaboration/guest access**, depending on architecture and policy. The organization must define:

- Which partner organizations are allowed?
- Are guest accounts or another federation mechanism needed in the target tenant?
- Who is the internal sponsor, and when does access expire?
- Are strong authentication, sign-in conditions, or special access reviews required?
- When the contract ends, who revokes guests, groups, RBAC assignments, and active sessions?

Do not assume that when a partner locks an employee in their own IdP, all permissions attached in your enterprise tenant are automatically removed.

### 8.3. Workload identity federation

**Workload identity federation** enables an external workload to present an OIDC token to obtain access using a configured Entra/Azure identity (e.g., an application/service principal or managed identity in supported scenarios), avoiding reliance on long-lived client secrets.

Trust relationships must constrain fields such as **issuer, subject, and audience** per the corresponding federated identity credential configuration. After obtaining an appropriate token, Azure resource access still requires assignment via Azure RBAC or service authorization.

For example, a deployment workflow may only use the staging deployment identity. Federation configuration must restrict to the exact supported workflow/repository/branch or environment; that identity should hold only the appropriate deploy role in staging scope, never Contributor/Owner across the entire tenant or production subscription.

### 8.4. Checks required during Mover/Leaver

Simultaneously review **group memberships, direct/inherited Azure RBAC assignments, guest accounts, service principals, federated identity credentials, app credentials, and in-service permissions**. Issued sessions and tokens have revocation limits depending on Entra/service capabilities; identity-lock events must be paired with actual-access reconciliation.

## 9. Google Cloud: Workforce Identity Federation and Workload Identity Federation

Google Cloud provides separate federation mechanisms for **external users** and **external workloads**. Neither implies every app signs in using the same protocol or every workload must generate a service account key.

### 9.1. Workforce Identity Federation

**Workforce Identity Federation** enables users from external identity systems to access Google Cloud under a configured trust relationship. Organizations establish a **workforce pool/provider**, map attributes, and grant IAM permissions to eligible principals.

When implementing, you must:

1. Identify the trusted issuer/IdP and supported protocols in the specific configuration.
2. Govern subjects/attributes and conditions restricting eligible user cohorts.
3. Assign IAM roles at the appropriate organization, folder, project, or resource.
4. Establish owners, sponsors, expiration dates, and review mechanisms for external workforce users.
5. Inspect access logs, token exchanges, and actual inherited/assigned permissions.

### 9.2. Workload Identity Federation

**Workload Identity Federation** lets workloads outside Google Cloud use credentials from a supported issuer to receive Google Cloud permissions under configured conditions. Execution can **grant IAM access directly to the federated principal** or work **through service account impersonation**, depending on service and integration requirements.

Typical components:

- **Workload identity pool/provider:** Configures the identity source and credential verification rules.
- **Attribute mapping/conditions:** Translates claims into attributes for authorization and restricts eligibility.
- **Principal identifiers:** Identifies a federated principal or principal set.
- **IAM binding:** Grants required roles at a resource scope.
- **Service account impersonation (if used):** Grants appropriate permissions for a principal to use a service account; task permissions then depend on the service account's permissions.

If a pipeline can impersonate a broadly privileged service account, restricting direct roles on the workload alone may not mitigate the risk. Review **both impersonation permissions and the target service account's permissions**.

### 9.3. IAM Conditions, allow, and deny

Google Cloud IAM typically expresses permissions via **role bindings** on resources. Where supported, **IAM Conditions** can constrain bindings; **IAM deny policies** and organizational restrictions can affect permissions or configuration.

Federation only authenticates/maps the incoming principal; allow/deny decisions on resources still rely on **effective IAM policies**, scopes, and applicable constraints.

## 10. Comparison table across cloud models

| Need | AWS | Azure / Entra | Google Cloud |
| --- | --- | --- | --- |
| Centralized workforce SSO | IAM Identity Center or suitable SAML federation | Microsoft Entra ID; configured IdP and SSO integration | Google identity or Workforce Identity Federation depending on source |
| User resource permissions | IAM roles, permissions, permission-set assignments | Scoped Azure RBAC role assignments | Scoped IAM role bindings |
| External cloud workloads | OIDC federation and STS role sessions where supported | Federated identity credentials and target app/identity permissions | Workload identity pool/provider, direct principal, or service account impersonation |
| Source constraints | Trust policy, issuer/audience/claims per provider | Issuer, subject, audience in federation config | Provider, attribute mapping/condition, principal, and IAM binding |
| Additional permission limits | SCP, permission boundary, session policy, resource policy | Scope, RBAC conditions/denies, service permissions | IAM Conditions, deny policies, and organization constraints |
| Monitoring | CloudTrail and IAM Identity Center/IdP audits | Entra sign-in/audit, Azure Activity, and resource logs | Cloud Audit Logs and relevant identity events |

This table identifies **architectural roles**, not claims of exact product equivalence. Identically named permissions across two clouds may cover different actions and resources; evaluate each provider and service individually.

## 11. Role mapping, RBAC, ABAC, and least privilege

Secure federation requires **verifying the right source** and **selecting the right target permissions**. Focusing solely on sign-in leads organizations to grant overly broad roles or retain stale permissions when staff switch duties.

### 11.1. Group-based role mapping

Business example:

| Source group | Additional condition | Target | Desired role |
| --- | --- | --- | --- |
| platform-developers | Active employee, dev environment | A dev project | DevLogReader |
| sre-oncall | On-call and approved | A production account | IncidentViewer |
| sre-elevated | Incident with approval and time limit | A production service | ScopedOperator |
| external-auditors | Active sponsor | Approved audit scope | ReadOnlyAuditor |
| cicd-staging | Valid repository + environment | A staging account | StagingDeployer |

These are illustrative group/role names, not built-in cloud provider roles. For high-risk privileges, IdP group membership alone should not suffice when approvals, MFA, expirations, or separation of duties are required.

### 11.2. Attribute-Based Access Control

**RBAC** organizes permissions by role. **ABAC** evaluates identity, resource, and context attributes in access decisions where supported by the platform—for example, restricting data-read roles to users whose team matches the resource label and only in dev.

~~~yaml
# Pseudocode illustrating ABAC: do not apply directly to a provider
identity:
  status: active
  team: learning
resource:
  environment: dev
  team: learning
request:
  action: logs.read
allowWhen:
  - identity.status == active
  - identity.team == resource.team
  - resource.environment == dev
~~~

Claims/attributes influencing permissions require an **authoritative source**. Users must never edit attributes themselves to obtain higher roles; nor should you assume every cloud natively understands HRIS attributes directly.

### 11.3. Separation of Duties and privileges

Anyone authorized to alter IAM roles, trust policies, service account impersonation, secrets, or production pipelines can **indirectly escalate privileges**. Therefore:

- Separate requester and approver for sensitive permissions where needed.
- Constrain scope and lifetime of administrative roles.
- Enforce phishing-resistant MFA, controlled admin workstations, and JIT/PIM/PAM where suitable.
- Log both **trust modifications** and **trust usage**.
- Review escalation paths via service accounts, IAM administrators, secrets, and CI/CD.

## 12. Federation lifecycle under Joiner–Mover–Leaver

**JML** keeps identity status and entitlements aligned with current duties. For federation, manage the authentication source, identity linking, and target cloud permissions together.

| Phase | Trigger | Actions to perform | Verification criteria |
| --- | --- | --- | --- |
| **Joiner** | Onboarding, approved partner, workload launch | Verify identity/issuer; create account/groups if needed; map minimal role; configure trust and MFA; approve | Principal receives exact permissions at exact scope with no excess rights |
| **Mover** | Change of team, role, project, issuer/repository, environment | Recompute role mapping; revoke old entitlements/trusts; grant new permissions; check sessions and credentials | No permissions from old role or unapproved exceptions remain |
| **Leaver** | Offboarding, contract end, workload retirement | Disable IdP/source; revoke accounts/roles/bindings/trusts/keys; handle sessions; transfer ownership | No unintended valid access paths remain, with target readback |

### 12.1. Joiner: right identity, right permissions, right time

Suppose employee **Ha** has source ID **EMP-5172** and joins Platform. HRIS confirms status and start date. The IdP creates an SSO identity, enables strong authentication policies, and links the Platform Developers group to a read-only role in dev.

Explicitly record:

1. Source identity ID, matched issuer, and subject.
2. Approved cloud scope (account/subscription/project/resource) and role.
3. Business role, owner, approver, and justification.
4. Effective date and expiration where applicable.
5. Verification results showing sign-in succeeds, required actions succeed, and out-of-scope permissions are denied.

Do not activate production privileges merely because the IdP account was created.

### 12.2. Mover: severing old access paths

Ha transfers to Analytics. IdP groups are updated, yet a direct IAM assignment in production remains. If the workflow only adds Analytics permissions, Ha retains excess Platform privileges.

Workflow:

1. Receive the Mover event from an authoritative source and determine the effective date.
2. Compute **desired access** from new duties and approved exceptions.
3. Query **actual access** covering groups, roles, assignments, resource policies, trusts, service-account impersonation, and related credentials.
4. Revoke old permissions; sequence revocations and new grants to minimize **Separation of Duties** conflicts.
5. Inspect active sessions/credentials and equivalent grant paths.
6. Read back state at each target cloud; record an exception if not fully remediated.

### 12.3. Leaver: separating new grants from issued sessions

When Ha leaves the company, the IdP disables the account and stops issuing new assertions/tokens. Still, the system must address:

- Direct IAM bindings/assignments and group-derived permissions.
- Local cloud users, guest accounts, external principals, and lingering mappings.
- API keys, access keys, refresh tokens, or secrets independent of the IdP.
- Role sessions, temporary credentials, and issued access tokens, per each service's revocation/expiry capabilities.
- Role trusts that might allow another principal access under overly broad conditions.
- Pipelines/service accounts owned by that person, requiring ownership transfer or credential rotation.

**Do not delete an entire shared cloud role just because one person leaves.** Typically revoke permissions tied to that individual while keeping the role definition intact if others or workloads still validly use it.

### 12.4. Partner Leaver and external federation

A partner engagement may end while the account in the partner's IdP remains active. The enterprise needs **internal source events**—such as contract end date, sponsor confirmation, or access review cycles—to proactively expire guests, roles, and trusts.

Establish rules:

- Every external principal has an internal sponsor and expiration/re-evaluation date.
- Access is restricted to the exact resources and collaboration purpose.
- Revoke when the contract expires, the sponsor changes, or the partner no longer qualifies.
- Check direct grants and independent sessions/credentials after disabling federation.

## 13. Access sessions and the revocation challenge

**Federation authentication** and **cloud authorization sessions** can have different lifetimes. An IdP may issue a short-lived OIDC/SAML assertion, while the cloud RP/STS grants a session or temporary credentials with a separate lifetime.

### 13.1. Milestones to track

~~~mermaid
flowchart LR
    A["IdP authenticates user<br/>T0"] --> B["Issues assertion/token<br/>T1"]
    B --> C["Cloud accepts federation<br/>T2"]
    C --> D["Cloud session / credential<br/>Separate lifetime"]
    E["Leaver event<br/>T3"] --> F["IdP disabled"]
    E --> G["Revoke grants / trusts / sessions if supported"]
    D --> H["Session revoked or naturally expires"]
    G --> I["Read back permissions + verify effectiveness"]
    H --> I
    I --> J["VERIFIED or EXCEPTION"]
~~~

**T3 does not automatically erase T2.** If a token/session survives until T4 and the service does not support immediate revocation, the workflow must document the exposure window, apply supported mitigations, and verify upon expiration.

### 13.2. Risk mitigation measures

- Use session/credential lifetimes suited to task sensitivity; administrative sessions usually need tighter limits.
- Require re-authentication or revoke sessions where supported by tooling.
- Revoke assignments, role trusts, or API call permissions as actually evaluated by the provider.
- Rotate credentials that were shared or suspected exposed.
- Block sessions/users via high-risk controls where appropriate, paired with anomaly monitoring.
- Ensure emergency Leaver has priority channels when account compromise is detected.

Never claim "disabling SSO logs out all services immediately" without verifying session propagation across actual systems.

## 14. JML for workload and CI/CD federation

A workload can be created, change owners, switch repositories, or be retired; those events correspond to a JML lifecycle even though they do not originate from HRIS.

### 14.1. Workload Joiner

When creating a deployment pipeline:

1. Register workload ID and primary/backup owners.
2. Define trusted issuer, repository, branch, environment, and execution conditions.
3. Create trust policy and least-privilege role/service account.
4. Prefer temporary credentials/federation over static secrets.
5. Attach logging and verify a valid token is permitted within exact scope.
6. Verify tokens from invalid workloads are rejected.

### 14.2. Workload Mover

When an application switches repositories or promotes from staging to production, **replace trust with the new details** and revoke old trust; do not simply append new conditions with overly broad OR logic. Production privileges should undergo independent approval.

### 14.3. Workload Leaver

When a pipeline is deleted, revoke related federated identity credentials/provider bindings/role assignments; check for remaining secrets or keys and transfer resource ownership if needed. An overly broad trusted issuer can let another workload continue obtaining credentials even after the original pipeline stops.

### 14.4. Example CI/CD trust

~~~yaml
# Business pseudocode, do not deploy verbatim to cloud
workload:
  id: deploy-learning-staging
  owner: platform-team
  issuer: https://ci.example.org
  subject: repo:example-org/learning-api:environment:staging
  audience: cloud-token-exchange
destination:
  environment: staging
  role: deploy-learning-service
permissions:
  - deploy-approved-version
  - read-staging-artifacts
restrictions:
  productionAccess: denied
  staticSecret: none
governance:
  approval: deployment-policy
  reviewCadence: monthly
~~~

To provide security value, attributes such as environment, repository, or branch must carry **semantics guaranteed by the issuer**, and the cloud provider must support matching validation conditions. Also protect workflows/repositories against unauthorized users editing pipelines to gain privileges.

## 15. Security architecture for multi-cloud federation

An enterprise can use one central IdP to federate across multiple clouds, yet target permissions remain governed per platform. One employee might use the same source identity to receive:

- Read permissions in an AWS account.
- Time-bound operational permissions in an Azure resource group.
- Analytics permissions in a Google Cloud project.

**Do not map identical role names directly across clouds** as if permissions were strictly equivalent. Role capabilities and scopes differ; each target requires its own policy mapping, owner, and review evidence.

### 15.1. Account/tenant boundaries

Federation frequently crosses tenant and account boundaries. Determine accurately:

- Which IdP is trusted by which account/subscription/project?
- Does the target cloud accept an organization-wide issuer or a group-restricted issuer?
- Are roles granted at a narrow scope or organization-wide?
- Are there emergency accounts or cloud-local principals outside federation?
- During organizational restructuring or tenant migration, what happens to source identifiers and trusts?

For workload federation, further distinguish **pipeline identity**, **cloud application identity**, and **the role used by that session**, ensuring test workloads never unlock production privileges.

### 15.2. IdP outages and emergency access

If the IdP or federation provider suffers an outage, staff may be locked out of the cloud while infrastructure continues running. Organizations should maintain a **break-glass** procedure for severe incidents per policy:

- Emergency identities/privileges protected independently in line with architecture.
- Clear custodians, credential storage locations, and activation criteria.
- Usage alerts and complete audit logging.
- Periodic testing confirming usability during centralized authentication outages.
- Post-incident review and termination of emergency sessions.

Emergency access must never become a routine administrative shortcut to bypass approvals or MFA.

## 16. Operations: verification, monitoring, and policy-as-code

Federation commonly breaks at boundaries such as certificate rollover, issuer changes, wrong token audience, altered subject claim formats, metadata drift, or out-of-sync role trust configurations.

### 16.1. Trust change workflow

~~~mermaid
flowchart TD
    R["Federation / trust change request"] --> S["Define owner, issuer, subject, audience, scope"]
    S --> D["Update configuration under version control"]
    D --> L["Lint + syntax / security rule checks"]
    L --> T["Test valid and invalid paths"]
    T --> A["Risk-based approval"]
    A --> P["Controlled deployment"]
    P --> V["Config readback + verify effective permissions"]
    V --> M["Monitor token exchange, IAM events, drift"]
    V -->|Failed| F["Remediate and handle exception"]
    F --> D
~~~

For production privileges and cross-tenant federation, testing that "valid tokens are accepted" **is not enough**; verify tokens with the wrong issuer, wrong audience, unapproved subject, or missing critical claims **are rejected**. You do not need forged tokens against live production when simulators or approved test environments are available.

### 16.2. Operational statuses to distinguish

~~~text
REQUESTED   Federation or permission change request received
APPROVED    Approved per policy
APPLIED     API/config change reported applied successfully
VERIFIED    Target read back and desired state confirmed
FAILED      Execution or verification failed
EXCEPTION   Exception persists with owner, reason, and remediation deadline
~~~

**APPLIED is not VERIFIED.** A workflow whose role-deletion API call succeeded can still leave behind another direct grant or an active session.

### 16.3. Which logs should be retained?

| Data | Purpose |
| --- | --- |
| IdP sign-in/authentication events | Know principal, authentication method, and outcome |
| Federation/trust configuration changes | Track who changed issuer, certificates, attribute mappings, or role trust |
| Token exchange/role assumption events | Know which source principal exchanged for a session/role at the target |
| Cloud IAM role, policy, assignment changes | Prove entitlements were granted or revoked |
| Resource/API audit events | Determine what actions permissions were used to perform |
| JML source events and approvals | Link HR/business decisions to IAM changes |
| Reconciliation/readback results | Distinguish requested operations from actual permissions |

Do not write **raw SAML assertions, bearer tokens, private keys, or secrets** into logs merely for troubleshooting convenience. Retain identity metadata, timestamps, correlation IDs, and change evidence sufficient for traceability without creating a new credential store.

## 17. Permission reconciliation and detecting residual access

JML aims to align **approved permissions** with **actual permissions** across all target clouds. In federation, an identity can obtain permissions via many paths:

- Group mappings in the IdP or federation provider.
- IAM Identity Center permission-set assignments, Azure RBAC assignments, Google IAM bindings.
- IAM role trusts, resource policies, or cross-account privileges.
- Service account impersonation or workload principal usage.
- Guest accounts, cloud-local identities, or independent credentials.
- Issued sessions and temporary tokens.

### 17.1. Desired/actual/effective access model

~~~text
event = getAuthoritativeLifecycleEvent(identityId)
targets = discoverCloudTargetsAndTrustRelationships(identityId)

for target in targets:
    desired = approvedEntitlements(identityId, target, event.effectiveTime)
    actual = enumerateGroupsRolesBindingsTrustAndCredentials(identityId, target)
    stale = compareNormalizedGrants(actual, desired)

    for entitlement in stale:
        revokeEntitlement(entitlement)

    verify = evaluateEffectiveAccessAndSessions(identityId, target)
    if verify.satisfiesDesiredState:
        recordVerified(event, target)
    else:
        escalateException(event, target, verify)
~~~

This is operational pseudocode. Comparisons must normalize across **issuer, subject, principal, role, scope, conditions, duration, inheritance paths, and deny policies**, otherwise permissions will be missed or false discrepancies reported. Certain effective permissions require IAM analysis tools and controlled access testing rather than a single list API.

### 17.2. Permission conflict scenario

Suppose a user was removed from the SRE group in the IdP yet still holds a direct Azure RBAC assignment in production. New sign-ins may be restricted, yet configuration permissions persist and an eligible session may still exist.

**Conclusion:** The Mover/Leaver event has not reached `VERIFIED`. The system must revoke the assignment, check alternate paths, address sessions as supported, and record the owner and actual evidence.

## 18. End-to-end scenario: from employee to pipeline

An organization runs the Learning application on AWS staging, Azure development, and Google Cloud analytics. Employee **Ha**, identity ID **EMP-5172**, authenticates via the corporate IdP.

### 18.1. User Joiner

Ha joins Platform. HRIS emits a Joiner event; the IdP creates the account and group; IAM assigns telemetry-read access in development at the proper scope. The user authenticates via SSO, obtains a cloud session, and holds role-appropriate permissions. The organization verifies Ha **cannot read secrets or modify production policies**.

### 18.2. User Mover

Ha transfers to Analytics. The system updates IdP groups and grants analytics permissions. However, an old AWS permission-set assignment and a direct Azure role assignment remain. Reconciliation detects both residual entitlements; only after revoking and successfully reading back the target clouds is the Mover marked `VERIFIED`.

### 18.3. User Leaver

Ha leaves the company. The IdP account is disabled; the system revokes groups/assignments/bindings and handles guests/local accounts and keys/tokens/sessions per provider. Any pipeline Ha owned transfers ownership to the Platform team. Ownership transfer **does not imply preserving Ha's personal access**.

### 18.4. Pipeline Joiner and Leaver

A new pipeline is registered, using OIDC federation from CI/CD to obtain AWS staging deploy permissions restricted to the exact repository and environment. When the repository is permanently archived, the workflow deletes related trusts and assignments and verifies no permitted API calls remain from the old workload.

### 18.5. Illustrative audit record

~~~json
{
  "eventId": "FED-JML-5172",
  "identityId": "EMP-5172",
  "eventType": "mover",
  "source": "HRIS",
  "issuer": "https://idp.company.example",
  "target": "aws-staging",
  "previousEntitlement": "LearningDeveloper",
  "desiredEntitlements": [],
  "operation": "revoke_assignment",
  "status": "verification_pending",
  "approvalRef": "ACCESS-MOVE-5172",
  "occurredAt": "2026-11-23T07:00:00Z"
}
~~~

The **verification_pending** status means **incomplete**. The record transitions to `verified` only once the old permission is confirmed invalidated at the target within the verification scope, or an `exception` is explicitly documented if a live session cannot be blocked immediately.

## 19. Common anti-patterns

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Validating only token signature | Accepts tokens with wrong issuer/audience/subject | Validate full trust and claims |
| Matching principals by display email | Misidentifies people when email changes or is recycled | Use issuer + stable subject and source identity ID |
| OIDC trust for all repositories/branches | Unintended workloads can assume roles | Constrain claims to allowed repo, branch/environment |
| SAML federation skipping audience/recipient verification | Assertions for another SP can be misused | Verify all assertion conditions |
| Mapping everyone who signs in to Admin | A single compromised IdP account has massive blast radius | Map roles by business duty, scope, and approval |
| Using ID tokens as API access tokens | Wrong token purpose and audience | Separate OIDC authentication from OAuth API authorization |
| Only disabling IdP user on Leaver | Cloud-local keys, assignments, and sessions may persist | Revoke entitlements/credentials and verify at targets |
| Assuming SCIM revokes all IAM roles | Bindings/trusts outside SCIM objects remain | Use dedicated authorization APIs and reconciliation |
| Leaving impersonation unrestricted | Principals gain indirect access via service accounts | Review both impersonation rights and target service account permissions |
| Failing to manage partner sponsors | Guests/partners retain access after contract ends | Enforce internal owner, expiry, access reviews, and Leaver triggers |
| Storing static access keys instead of federation | Long-lived credentials leaked or left residual | Use OIDC/managed identity and short-lived tokens where suitable |
| Ignoring signing certificate/key tracking | SSO outages or misconfigured trust updates | Rollover procedures, alerting, and metadata validation |
| Believing revoking an assignment kills all sessions immediately | Temporary sessions continue until blocked or expired | Understand TTLs, use supported revocation, monitor |
| Logging raw tokens | Creates an exploitable credential store | Log metadata/correlation IDs and protect data |
| Managing trust manually without review | Drift, scope errors, and hard auditing | Policy-as-code, diffs, approvals, readback |

## 20. Operational and audit metrics for identity federation

| Metric | Interpretation |
| --- | --- |
| **Percentage of federation trusts with clear owner and scope** | Trusts having issuer/subject/audience/scope, owner, and review cadence |
| **Expired external principal federations count** | Guests/contractors/workloads retaining access paths past expiration |
| **P95 revocation time after Leaver** | From effective time until target clouds are VERIFIED |
| **Percentage of JML events completed VERIFIED** | Verified via readback across all relevant targets, not merely API request success |
| **Active sessions/credentials after Leaver** | Tracks revocation limits and exposure windows |
| **Percentage of workloads using federation/short-lived credentials** | Reduces automation reliance on static secrets |
| **Trusts permitting overly broad principals** | Prioritizes tightening issuer, subject, and audience |
| **Excessive impersonation/role-assumption cases** | Detects indirect privilege escalation paths |
| **Out-of-pipeline federation config changes** | Monitors configuration drift and unapproved edits |
| **Negative test pass rate** | Proves out-of-scope tokens/principals are rejected |

Segment metrics by **workforce/workload, standard/privileged permissions, production/non-production, and provider**. A production role with broad trust takes priority over a tightly scoped sandbox read role.

### 20.1. Audit evidence

The system should retain:

1. Source events and stable identity/workload IDs.
2. Issuer, subject, audience/trust references, and relevant mapping versions.
3. Target account/subscription/project, role/scope, and approver.
4. Change trails for groups, policies, assignments, impersonation, and credentials.
5. Deployment timestamps, API responses, and cloud readbacks.
6. Evidence of effective-access verification and relevant session limitations.
7. Owners and expiration dates for all open exceptions.

Never store passwords, private keys, or raw bearer tokens as audit evidence.

## 21. Self-check exercises

### Exercise 1. Is SAML SSO enough for Leaver?

**Scenario:** A user is disabled in the IdP; the engineering team concludes they lost all cloud access.

**Answer:** Insufficient to conclude. Review issued sessions, direct IAM grants, cloud-local users, keys, trusts, and non-SSO target systems; verify per provider.

### Exercise 2. Pipeline has a valid OIDC token yet is rejected

**Scenario:** A pipeline runs in repository A with a validly signed token, yet trust permits only repository B.

**Answer:** Rejection is the correct outcome. A valid signature only proves the token came from the issuer; subject and trust conditions must also match.

### Exercise 3. Employee switches teams but retains direct access

**Scenario:** IdP groups were updated, yet a direct Azure RBAC role assignment persists.

**Answer:** Mover is not yet VERIFIED. Determine whether the permission remains valid, revoke residual access, and inspect inherited scopes and applicable sessions.

### Exercise 4. Partner employee leaves before contract end

**Scenario:** The external IdP still permits sign-in, yet the internal sponsor learns the partner's employee resigned.

**Answer:** The enterprise must trigger Leaver on its authorization side, revoke guests/assignments/trusts, and verify target state. Do not wait for the partner to update their IdP when active access risk exists.

### Exercise 5. Service account with broad permissions

**Scenario:** Workload federation uses a service account holding project-wide admin rights despite only needing to read a single bucket.

**Answer:** Narrow the service account's IAM roles/bindings and impersonation rights, inspect trust, and test both permitted actions and out-of-scope denied actions.

## 22. Federated cloud access implementation checklist

1. **Right source:** Know the issuer/IdP, HRIS or workload registry, and owner.
2. **Right identifiers:** Use issuer-scoped stable subjects; map via an authoritative system.
3. **Right proof checks:** Validate signature, issuer, audience, expiry, and protocol replay/correlation checks.
4. **Right trust:** Constrain principal, issuer, claims, repository/branch/environment per actual provider support.
5. **Right roles:** Least-privilege RBAC/ABAC by action, scope, and duration; prevent indirect escalation.
6. **Strong authentication:** Workforce follows MFA, device, and risk policies; workloads use dedicated identities.
7. **Clear provisioning:** SCIM updates users/groups where suitable; IAM APIs govern other entitlements.
8. **Complete JML:** Joiner grants right permissions; Mover revokes old access; Leaver handles tokens/sessions/credentials.
9. **Understood sessions:** Define TTL policies, supported revocation, and plans when immediate termination is impossible.
10. **Governed partners:** Specific sponsors, expirations, scopes, and access reviews.
11. **Workload lifecycles:** Owners, trusts, roles, rotation, and decommissioning workflows.
12. **Controlled trust changes:** Policy-as-code, reviews, allow/deny testing, certificate/key rollovers.
13. **Mandatory readbacks:** Never mark complete solely because an API returned success.
14. **Safe auditing:** Retain metadata and evidence; never log raw credentials.
15. **Operational resilience:** Protected, tested break-glass procedures if the IdP fails.

## 23. Summary

**Federated cloud access** connects identities from an IdP or workload issuer to cloud systems through controlled trust relationships. **SAML** commonly serves federated user sign-in; **OIDC/OAuth** supports identity and token/authorization flows; and **cloud IAM** enforces effective permissions by principal, role, policy, scope, and conditions.

In identity lifecycle management, federation is safe only when linking **identity source – authentication – permission mapping – cloud entitlements – JML – auditing**. Organizations must address both workforce and workloads, service accounts, indirect permissions, broad trusts, and issued sessions and credentials. A **Joiner–Mover–Leaver** event is complete only when invalid permissions are revoked at target clouds, **actual permissions are verified**, and any remaining exceptions have accountable owners and audit evidence.
