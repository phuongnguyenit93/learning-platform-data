# Identity Provider in Federation and the IAM Identity Lifecycle

An **Identity Provider (IdP)** is a system that performs or coordinates identity authentication and provides **authentication proof** to a trusting application or service. In **identity federation**, an IdP and a **Relying Party (RP)** or **Service Provider (SP)** establish a trust relationship so users sign in at one place while accessing federated services. Through protocols such as **OpenID Connect (OIDC)** or **SAML 2.0**, applications consume information issued by the IdP without having to collect user passwords directly.

In an **Identity and Access Management (IAM)** system, the IdP is a central component of **Joiner–Mover–Leaver (JML)** lifecycle management, though not the entire IAM system. **Joiner** requires identity verification, account creation, authenticator enrollment, and timely access provisioning; **Mover** requires updating attributes, groups, and permissions; **Leaver** requires blocking logins, terminating sessions/tokens, and revoking permissions at target applications. **IdP/SSO**, **SCIM**, **RBAC/ABAC**, service account governance, and auditing work together to achieve these goals.

## 1. Role of the Identity Provider in Federation

| Component | Primary Responsibility | Example |
| --- | --- | --- |
| **Identity Provider (IdP)** | Authenticates users, manages login sessions, issues assertions or tokens | Enterprise IdP authenticating employees |
| **Relying Party / Service Provider** | Trusts valid authentication results from the IdP, creates app sessions, enforces permissions | CRM, ERP, internal portal |
| **User / Subject** | Principal requesting access; may hold multiple accounts across systems | Employee, partner |
| **Identity governance / lifecycle** | Manages status, grant/revoke policies, and approvals | IAM/IGA handling JML |
| **Provisioning connector / SCIM** | Creates/updates/deactivates accounts or groups at target apps | Syncing accounts into SaaS |
| **Policy enforcement point** | Checks operation permissions at actual resources | API verifying roles, groups, attributes |

**The IdP verifies who the user is or which authentication method the user controls; the application decides what the user is permitted to do.** The IdP may supply groups or claims as inputs to authorization, but effective permissions still depend on the application, resource data, and **RBAC/ABAC** policies.

An organization may operate multiple IdPs—for example, an employee IdP, a customer IdP, and a partner IdP. Applications must know precisely **which issuer is trusted**, and not accept every token solely because it bears a valid signature.

## 2. How Does an IdP Differ from Directory, IAM, SSO, and SCIM?

| Concept | Purpose | Do Not Confuse With |
| --- | --- | --- |
| **Directory** | Stores and looks up accounts, groups, and attributes | Having a directory does not equate to having federation |
| **IdP** | Authenticates and issues authentication data to relying parties | An IdP does not automatically manage all in-app permissions |
| **SSO** | Experience of using one sign-in result to access multiple services | SSO does not guarantee account synchronization or revoking all sessions |
| **Federation** | Establishes trust across identity domains and applications | Federation does not mean parties share a common password database |
| **SCIM** | Protocol for managing users/groups between systems when supported | SCIM is not a login protocol replacing OIDC/SAML |
| **IGA/JML** | Governs who is eligible for accounts/permissions and when to revoke them | Governance workflows do not replace runtime authentication |

An application supporting OIDC may allow SSO sign-in while still requiring an admin to create local users manually. Conversely, an application supporting SCIM may synchronize accounts without inherently accepting federated logins from the same IdP. Designs must separate the **authentication flow** from the **account lifecycle management flow**.

## 3. How Federation Works with an IdP

Conceptual **OIDC Authorization Code Flow** example:

```mermaid
sequenceDiagram
    participant U as User
    participant RP as Application / RP
    participant IdP as Identity Provider
    U->>RP: Open application requiring sign-in
    RP-->>U: Redirect to IdP with request and state
    U->>IdP: Authenticate via passkey / MFA per policy
    IdP-->>U: Return authorization code to redirect URI
    U->>RP: Forward code and state to application
    RP->>IdP: Exchange code at token endpoint, with PKCE when applicable
    IdP-->>RP: Return valid tokens
    RP->>RP: Verify issuer, audience, nonce, and signature per protocol
    RP-->>U: Create app session and check permissions
```

The diagram omits protocol details. In real implementations, applications must adhere to client configuration, protect redirect URIs, use **state**, **PKCE** according to client type, and validate tokens/nonce in the OIDC context. **An access token used to call APIs must not automatically be treated as valid login proof for every RP**; in OIDC, the **ID token** serves to confirm the authentication event for the intended client.

With **SAML 2.0**, the IdP issues a **SAML assertion** to the SP via a configured binding. The SP must validate the appropriate signature, issuer, audience, recipient, time conditions, `InResponseTo` when applicable, and replay protection. Merely parsing XML or checking an email inside an assertion while skipping trust checks is insufficient.

## 4. Establishing Trust Between IdP and Application

A secure federation integration must manage:

1. **Issuer/entity ID:** exact identifier of the accepted IdP.
2. **Client ID or SP entity ID:** application receiving authentication data.
3. **Audience/recipient:** assertion/token is valid only for the exact application or API.
4. **Redirect URI / ACS endpoint:** registered and tightly controlled response-receiving endpoint.
5. **Signing keys and metadata:** processes for key distribution, verification, rotation, and revocation.
6. **Claim/attribute mapping:** rules mapping subject, email, groups, department, and roles.
7. **Authentication policy:** assurance level, MFA, sessions, and step-up conditions.
8. **Logout and lifecycle events:** scope of revoking sessions, tokens, accounts, and entitlements.

**Trust is scoped**, not a blanket allow flag. A valid token from IdP A must not be accepted by an application that trusts only IdP B. An assertion meant for SP X must not be accepted at SP Y. When rotating signing keys or changing metadata, a safe transition procedure is needed to avoid both breaking logins and inadvertently trusting keys that are no longer valid.

## 5. Subjects, Claims, and Account Linking

One person may have multiple accounts across different applications. After federated sign-in, the application must associate information from the IdP with the exact **local account**. It should not rely solely on display name or email address because emails can change, go unverified, or be recycled.

In OIDC, the **`iss` + `sub` pair** is typically the starting point to identify a subject per issuer; in SAML, choose **NameID** or a stable identifier attribute suited to the design. For certain configurations, subject IDs can differ across RPs; therefore, linking must rely on governed contracts and policies.

Illustrative mapping example:

```json
{
  "identityId": "EMP-5021",
  "idpIssuer": "https://login.example.org",
  "federatedSubject": "a7f83c2",
  "targetApplication": "customer-crm",
  "targetAccountId": "crm-1942",
  "mappingVersion": "2026-11"
}
```

The data above is illustrative only, not a protocol schema. **Do not automatically link a new account to an existing account solely because emails match.** If there are signs of duplication or uncertainty, a verified identity correlation workflow is required to avoid signing into someone else's account.

## 6. IdP and MFA: Strong Authentication Does Not Mean Elevated Privileges

An IdP may require passwords, TOTP, FIDO2 security keys, or passkeys. Applications handling sensitive data may require **step-up authentication** or higher assurance rather than relying solely on a prior login session.

| Control at IdP | Objective | Limitations |
| --- | --- | --- |
| **MFA** | Reduces attacker ability to use compromised passwords | Weak methods still face phishing or recovery abuse risks |
| **Passkey/FIDO2** | Resists phishing via cryptographic auth bound to origin/RP | Requires secure enrollment, sync, and recovery |
| **Conditional access** | Evaluates device posture, location, and risk level | Attributes may be inaccurate or delayed |
| **Step-up** | Demands stronger authentication for sensitive actions | Application must know how to request and validate appropriate proof |
| **Session policy** | Controls login duration and reauthentication | Does not automatically revoke all independent app sessions |

For example, Lan completes SSO login using a passkey. The CRM must still check whether Lan holds the `ticket-reader` permission and whether the resource belongs to an assigned group. **Successful MFA does not grant administrative roles** and must not replace **RBAC/ABAC** checks.

## 7. Identity Provider in the Joiner Lifecycle

When a new employee joins:

1. HRIS or relationship source confirms identity, effective date, and Joiner status.
2. Identity proofing/enrollment workflows bind the right person to the root identity.
3. IAM/IGA creates the IdP account or prepares the appropriate login profile.
4. The user registers authenticators through a protected workflow.
5. Baseline group/role assignment policies and sensitive access approval requirements are applied.
6. Target apps receive accounts via SCIM/connectors or self-link per design; IAM reconciles entitlements.
7. Access becomes effective strictly on the policy-permitted date/time.

**Creating an account prior to the start date does not mean permitting access prior to the start date.** Separating technical staging state from activation state helps prevent premature access provisioning.

## 8. Identity Provider in the Mover Lifecycle

When someone changes departments, the IdP may update `department` attributes, groups, or authentication policies. However, one must distinguish **new claims issued by the IdP** from **effective permissions currently held in applications**:

- New roles must be granted under RBAC policies and approvals.
- Legacy roles no longer appropriate must be revoked, including local roles not originating from the IdP.
- ABAC conditions such as project, branch, and data scope must reflect the new state.
- Sessions/tokens issued prior to Mover may still hold old claims; revocation capability or access-time permission checks must be evaluated.
- Results must be reconciled at target systems, not merely by reading attributes at the IdP.

For example, Ha transfers from Finance to Analytics. HR confirms the Mover; the IdP removes the `finance` group and adds `analytics`. If the ERP still retains a directly assigned `invoice-approver` role, Ha can still perform operations that are no longer appropriate. **Changing IdP groups alone does not complete a Mover.**

## 9. Identity Provider in the Leaver Lifecycle

When an employee, partner, or contractor terminates their relationship, the IdP is typically where a primary login path is blocked, but **Leaver does not end with disabling the IdP account**.

| Target | Action to Consider | Completion Evidence |
| --- | --- | --- |
| IdP account | Disable and block new authentication | Account can no longer sign in |
| SSO session | Terminate session per IdP capabilities | IdP session is no longer usable |
| Application session | Revoke or block via status/roles at the app | Old sessions are denied upon access |
| Refresh/access tokens | Revoke where supported or bound remaining lifetime | API no longer accepts invalid access |
| App accounts and entitlements | SCIM/connector/API removes groups, roles, local rights | Readback at the application |
| Credentials and privileged accounts | Revoke standalone credentials, admin accounts | No alternate access paths remain |

**Single logout does not guarantee every application automatically terminates sessions.** Applications with independent sessions or self-contained JWTs can continue accepting tokens until expiration without additional status checks. Effective access-revocation latency must be tracked and exceptions handled according to risk.

## 10. Federation with Partners and Multiple Organizations

Federation is valuable when employees of a partner enterprise need access to a B2B portal without the service-providing organization directly managing individual passwords.

For example, **Organization A** operates an IdP for partner employees and **Organization B** operates a service delivery portal. B trusts authentication results from A under a federation contract. Nevertheless, B still needs to:

- Identify **who the sponsor/owner is** for B2B access.
- Bind subjects from IdP A to the exact partner accounts at B.
- Maintain account and permission lists based on valid contracts/projects.
- Never grant permissions solely because a subject authenticated successfully at A.
- Revoke accounts, sessions, and entitlements at B when the contract ends or the sponsor withdraws access.
- Agree on notification procedures for user departures or relationship terminations at A.

Trusting federation does not mean B can delegate all responsibility for **authorization**, auditing, and permission revocation to A. If A disables an account while B preserves an already-established session, B must have appropriate controls.

## 11. Service Accounts and Workload Federation

Not every authenticating principal is human. **Workload identity federation** allows a service or job to obtain short-lived credentials from a trust relationship between a deployment environment and a token-issuing system. This approach can reduce the need to store long-lived **client secrets** in source code or pipelines.

For example, a job running in an attested environment uses its workload identity to obtain a token scoped strictly to reading reports. IAM must manage **owner, execution environment, audience, scope, and lifetime**, without confusing the workload identity with the engineer who created the job. When an engineer leaves the organization, their access to pipelines and secrets must be revoked, and workload ownership transferred via workflow before altering business dependencies.

Workload tokens must be constrained to the exact recipient and purpose; **federation does not implicitly grant admin rights**. Target APIs still enforce access according to scopes, roles, or appropriate policies.

## 12. Common Risks and Controls

| Risk | Consequence | Control |
| --- | --- | --- |
| Accepting tokens from untrusted issuers | Login spoofing | Issuer allowlist, metadata and signature validation |
| Skipping audience/recipient checks | Reusing tokens from another application | Verify exact intended recipient |
| Uncontrolled redirect URIs | Code or token leakage | Exact URI registration, state/PKCE per protocol |
| Linking accounts by insufficiently trusted email | Account takeover from mis-mapping | Stable subject and correlation workflow |
| Claims/groups cached too long | Using old permissions after Mover/Leaver | Update policies and check effective entitlements |
| Only disabling IdP on Leaver | App sessions and roles remain active | Revoke at apps, tokens, and readback |
| Unmanaged signing key rotation | Authentication outage or trusting wrong keys | Metadata lifecycle and rotation testing |
| Ignoring service accounts | Workloads retain residual secrets or roles | Owner, audience/scope, expiry, workload identity |

## 13. Auditing and Quality Metrics

A sound federation design retains evidence of trust configuration, metadata versions, app registrations, claim mapping changes, authenticator enrollments, sign-ins, authentication failures, account provisioning/revocation, session/token states, and reconciliation outcomes.

Metrics to monitor include **federated login success rate**, issuer/audience validation failures, ambiguous account mappings, leftover entitlements after Mover, apps lacking deprovisioning, time to block access after Leaver, and partners/workloads lacking valid owners.

Do not record passwords, access tokens, refresh tokens, authorization codes, or private keys in audit logs. Identity data must be minimized, access-controlled, and retained per organizational policy.

## 14. Self-Check Scenarios

**Scenario A:** An application receives a validly signed JWT, but `aud` targets a different application. Should login be permitted? **No.** Audience/issuer and all other protocol conditions must be verified accurately.

**Scenario B:** SSO is enabled, yet the application has no record for a new user. Does SSO automatically create accounts? **Not by default.** SCIM, connectors, or governed just-in-time provisioning are needed if supported.

**Scenario C:** An employee changes groups; the IdP emits new claims, but the CRM still retains the old role. Is the Mover complete? **No.** Entitlements must be reconciled at the CRM.

**Scenario D:** A partner user leaves their job, yet a session at the B2B portal remains usable. Can B simply wait for the partner IdP to lock the account? **No.** B must manage and verify permissions, sessions, and revocation procedures within its own responsibility.

**Scenario E:** A backend service wants to use an engineer's long-lived personal token. Is there a better option? **Yes.** Consider workload identity federation and short-lived tokens with appropriate scopes, owners, and audiences.

## Key Takeaways

An **Identity Provider** is the component that authenticates and issues trusted proof in **federation**; **SSO** lets users access multiple apps without automatically managing every account or entitlement. **OIDC/SAML** require strict checks on issuer, audience, signature, time conditions, and subject linking. In **IAM Joiner–Mover–Leaver**, coordinating **IdP/SSO, SCIM/connectors, RBAC/ABAC, workload federation, and auditing** enables verifiable creation, modification, and revocation of access while reducing residual accounts and sessions.
