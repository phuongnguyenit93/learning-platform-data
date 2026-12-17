# Consent, Organizational Policy, and Pre-Authorized Admin Permissions

In OAuth 2.0, the client requests access permissions using `scope`. The authorization server (AS) decides whether to grant permissions based on the resource owner's authorization and applicable policies. For enterprise-serving applications, that decision may also be governed by an organization or tenant administrator. OpenID Connect (OIDC) adds standardized user authentication; consent in OIDC is typically handled alongside the OAuth 2.0 authorize flow.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, it is necessary to distinguish user consent, administrator approval, and policy-based pre-authorized permissions. These are the factors influencing how the AS issues tokens for web, mobile, and service applications. The concepts in this lesson apply generally across all platforms, independent of Java or frameworks.

## 1. Where Does Consent Sit in the OAuth 2.0/OIDC Flow?

Consent is the decision allowing a client to access a set of resources or perform a group of actions within a defined boundary. When a client requests scopes, the AS checks whether that request is valid for the client, resource server, user, and policies. Depending on the system, the AS may require user approval, require administrator approval, apply a previously granted permission, or reject the request.

Consent usually occurs after the user is authenticated and before the AS issues an authorization code or token. However, OAuth 2.0 does not mandate a single consent UI, nor does it require every request to display a confirmation screen. The AS may persist prior decisions or apply administrative policies.

```mermaid
flowchart TD
    A[Client requests scopes] --> B[AS checks client, redirect URI, and scopes]
    B --> C{Organizational policy allows?}
    C -->|No| X[Deny or require admin review]
    C -->|Yes| D{Valid grant already exists?}
    D -->|Yes| G[Apply stored grant]
    D -->|No| E{Who has authority to approve?}
    E -->|User| F[Display consent to user]
    E -->|Administrator| H[Administrator approves]
    F --> I{Approved?}
    H --> I
    I -->|No| X
    I -->|Yes| J[Store grant per policy]
    G --> K[AS issues code or token within granted scope]
    J --> K
    K --> L[Resource server verifies token and resource permissions]
```

The diagram shows common decisions, not a mandatory state machine for all providers. A system may combine user consent with administrator approval or skip the screen when a valid grant already exists.

## 2. User Consent: The User Approves Permissions for the Application

User consent is the user's agreement to the permissions requested by the client. For example, a calendar management application requests:

```text
scope=openid profile calendar.read
```

The AS can show the user that the application wants to read profile info and view the calendar. If the user approves, the AS records the corresponding grant and continues the flow. If the user declines, the AS must not issue a token with the denied permissions; the client needs to handle the denial response or corresponding error.

A useful consent screen needs to help the user understand:

- **Which application is requesting permissions:** the client's name and identity must be clear, preventing applications from spoofing the name of a trusted service.
- **Which permissions are requested:** explain scopes in understandable language, e.g., read calendar, view email, or create files.
- **What purpose the permissions serve:** briefly explain the feature needing that permission and the related data scope.
- **Who is granting permissions:** the user needs to know whether they are allowing the application to access their own data or an organizational resource.
- **How to review or revoke:** provide a link to where granted applications are managed if supported by the platform.

The user may approve only a subset of permissions if the AS and UI support that choice. The client must check the actually granted permissions rather than assuming all requested scopes were approved. If a feature depends on a denied scope, the application should explain which feature cannot operate and only re-request permission when there is a clear need.

### Prior Consent and Interaction Prompts

The AS can store grants by user, client, resource, and scope. When the user returns to the application, the AS can recognize that the grant is still valid and skip displaying the consent screen again. This reduces friction, yet stale grants need to be managed when permissions change or the application is no longer used.

In OIDC, the `prompt` parameter controls certain interactive behaviors at the authorization endpoint:

| Value | Meaning |
| --- | --- |
| `prompt=consent` | Requests the OP to display the consent step, even if a prior decision may be stored, subject to the OP's capabilities and rules. |
| `prompt=none` | Requests non-interactive processing. If login or consent is required and cannot complete silently, the OP returns an appropriate error such as `login_required` or `consent_required`. |
| `prompt=login` | Requests the OP to re-authenticate the user. |

`prompt=none` is not a way to bypass consent or organizational policies. If a grant is missing or user interaction is needed, the client must transition to an appropriate interactive flow and handle errors properly. `prompt=consent` also does not mean the user is forced to approve.

## 3. Admin Consent: Administrator Approval for the Organization

In an enterprise environment, an application may request access to data across many users or organizational resources. Organizations often restrict users from self-approving applications, especially when scopes allow reading sensitive data, accessing multiple accounts, or performing write operations.

**Admin consent** is a common term in enterprise identity platforms for an administrator's approval decision. This is not a mandatory universal endpoint or parameter in OAuth 2.0 core. How it is performed, which roles are allowed to approve, and the blast radius depend on the provider and tenant policies.

An administrator can:

- Approve an application to be permitted for use within a tenant.
- Approve a set of delegated permissions so users can sign in and the application acts within their permissions.
- Grant application permissions to a service operating under the application's own identity, typically with no end user in the request.
- Restrict an application to an assigned group of users or permit it under organizational conditions.
- Deny, revoke, or require re-review of granted permissions when the application changes or shows signs of risk.

Admin consent permissions can have broad reach, such as approving reading data across an entire tenant. Therefore, approval needs to be based on verified application identity, publisher, business purpose, actual scopes, affected data, and revocability. Admin permissions should not be granted merely to make the user consent screen disappear.

## 4. Delegated Permissions and Application Permissions

Many enterprise platforms use the following two permission groups. Naming may vary across providers; this is a common implementation model, not two mandatory OAuth keywords in every system.

| Permission group | Who is the acting principal? | Decision boundary | Example |
| --- | --- | --- | --- |
| **Delegated permission** | Application acting on behalf of a signed-in user. | Application permissions combined with the user's permissions and policies. | A calendar app reading the signed-in user's calendar. |
| **Application permission** | Service acting under the application's own identity, without an end user present. | Permissions granted to a service principal or workload identity per organizational policy. | A backup service reading data within an approved tenant scope. |

Delegated permissions are typically tied to the authorization code flow and a user session. Application permissions are typically tied to the Client Credentials Grant or an equivalent workload identity mechanism. Application permissions can grant broader access because there is no user's permission acting as an additional boundary; thus, they usually require administrator approval and should be kept minimal.

For example, a reporting application might request the delegated scope `reports.read` so users view reports they are allowed to view. A nightly data aggregation job might need an application permission to read a dataset designated by the organization. The two cases should not share a single broad permission merely to simplify configuration.

**Admin consent does not automatically turn a delegated permission into an application permission.** An administrator can pre-approve delegated permissions for a tenant, yet the application still acts on behalf of the user when using a delegated flow. Application permission is a different kind of permission, with its own principal and controls.

## 5. Pre-Authorized Permissions

Pre-authorized permissions are permissions that an organization, administrator, or trusted workflow has approved before a user starts a specific usage session. When the client requests the exact pre-granted set of scopes, the AS can skip the corresponding consent screen or apply the existing grant.

The term `pre-authorized` and how grants are stored vary across platforms. In a general model, pre-authorized permissions can come from:

- **Administrator approval for a tenant:** the organization has reviewed the application and approved a set of permitted scopes.
- **Internal authorization workflows:** IT or data owners register the application on an allowlist for a defined purpose.
- **Previously user-approved grants:** the user granted permissions during prior use and that decision remains valid.
- **Policy-trusted applications or clients:** the platform may mark certain vetted internal clients to reduce interactive steps, within permitted limits.

Pre-authorized permissions provide a consistent experience and reduce consent fatigue. However, they are not tokens, do not make a client trustworthy in every context, and do not bypass checks for redirect URI, client identity, grant type, token validation, or resource server authorization.

### What Pre-Authorized Permissions Do Not Guarantee

- They do not guarantee every user in the tenant is allowed to use the application; the organization may still require user or group assignment.
- They do not grant scopes the client has not registered or the AS does not support.
- They do not turn scopes into permission to access every record; the resource server still checks permissions on each resource.
- They do not extend grant validity indefinitely. The organization or user can revoke, modify, or restrict grants per policy.
- They do not replace reviewing the publisher, application code, administrative permissions, and intended purpose.

## 6. Organizational and Tenant Policies Governing Consent

Organizational policy determines who is allowed to grant permissions and under what conditions. A tenant can enforce multiple layers of control:

| Policy layer | Question to answer | Common controls |
| --- | --- | --- |
| Who can consent? | Can regular users self-grant permissions? | Allow, restrict, or disable user consent; require admin approval for sensitive scopes. |
| Which applications are allowed? | Is the client trusted and permitted by the organization? | Allowlist, publisher verification, app assignment, source publisher review. |
| Which scopes are granted? | Do permissions exceed business need? | Scope classification, blocking high-risk permissions, requiring separate approval. |
| Who can approve? | Which role has authority over this data type? | Least-privilege admin roles, multi-step approval for broad permissions. |
| Who does it apply to? | Entire tenant or specific user/service groups? | Assign apps to groups, restrict to specific tenants or resources. |
| Tracking and review? | Who granted permissions, when, and why? | Audit logs, periodic grant reviews, revoking unneeded permissions. |

Some platforms refer to routing a user's consent request into an administrative queue as an **admin consent workflow** or **admin approval workflow**. This is a provider feature, not a universal core protocol standard. Clients need to handle pending-approval states as defined by the platform and must not assume a submitted request means permissions have been granted.

Policies can vary by data type, risk level, and user group. For example, a scope to read display names might be permitted via user consent, while scopes to read mailboxes or write organization-wide data require admin approval. Specific rules belong to the organization and provider; there is no single universal scope threshold for all enterprises.

## 7. From Requested Scopes to Actually Enforced Permissions

To analyze a request, distinguish four permission sets:

1. **Client-requested scopes:** values sent by the client in the authorization request.
2. **AS-permitted scopes:** the subset passing client registration, consent, and organizational policy checks.
3. **Token-represented scopes:** the actual permissions represented by the token per the issuer's contract; may be fewer than requested scopes.
4. **Resource-server-allowed action:** the outcome after the RS verifies the token, checks scopes, roles, tenant, ownership, and business rules.

```mermaid
flowchart LR
    A[Requested scopes] --> B[AS policy and consent]
    B --> C[Granted scopes]
    C --> D[Scopes represented by token]
    D --> E[RS validates token]
    E --> F[Resource-level authorization]
    F --> G[Allow or deny action]
```

For example, a client requests `orders.read orders.write`. The user approves only `orders.read`, or organizational policy permits only the read scope. The AS may issue a token with `orders.read`. When the client calls the API to read an order, the RS checks the token and permissions on the specific order. When the client calls an update operation, the RS rejects it because the token lacks `orders.write`. Even when the token has `orders.read`, the RS must still verify that the order belongs to a user or tenant allowed access.

Therefore, consent is one input to the authorization grant decision. It does not replace token verification and authorization at the resource server. The AS cannot know all business conditions of every record managed by the API.

## 8. Grant Lifecycle and Consent Revocation

Grants must be managed from issuance until expiration or revocation. A common lifecycle includes:

- **Request:** client asks for scopes serving a specific feature.
- **Evaluation:** AS checks client registration, existing consent, organizational policy, and approval authority.
- **Issuance and storage:** AS records the grant by client, subject or tenant, resource, and associated scope set.
- **Usage:** client receives tokens; RS verifies tokens and enforces permissions.
- **Review:** user or administrator reviews applications, scopes, last usage, and whether the purpose remains valid.
- **Revocation or modification:** grant may be narrowed or deleted; refresh tokens may be revoked; client must handle token refresh failure.

Revoking consent and revoking tokens are related, yet not always simultaneous or instantaneous. If the AS revokes a grant, subsequent refresh attempts can be rejected. Already-issued JWT access tokens may still be accepted by an RS until expiration if the RS only validates signatures locally without a status or revocation check mechanism. Systems requiring rapid revocation need to consider short-lived access tokens, introspection, revocation lists, or appropriate session control mechanisms.

When an employee leaves the organization, changes teams, or an application is retired, the organization needs to consider revoking user grants, application permissions, and related workload credentials. Simply removing an app from a user's screen does not guarantee all server-side tokens or permissions are invalidated.

## 9. Consent Risks and Defenses

### Consent Phishing and Malicious Applications

An attacker can create an application resembling a familiar service and ask users to grant permissions to read data or send mail. Users may trust the provider's sign-in screen without realizing they are delegating authority to a different client. This is a form of consent phishing.

Risk mitigations:

- Clearly display application name, publisher, and identity; users need to verify which application is requesting permissions.
- Restrict user consent, especially for sensitive scopes or broad data access permissions.
- Prefer publisher-verified and organizationally permitted applications; publisher verification aids in assessing origin but does not by itself prove an app is safe.
- Require admin approval for high-risk permissions and review scopes before approving.
- Train users to recognize permission requests unrelated to the feature they are using.

### Over-Broad Grants or Uncontrolled Pre-Authorization

A client requesting more scopes than needed can access sensitive data if a user or administrator approves. Broad pre-authorized grants reduce the user's visibility into permissions being granted.

Risk mitigations:

- Apply least privilege: request only minimal scopes for the current feature.
- Separate clients by purpose or risk level so all permissions are not concentrated in a single application.
- Record business justification, application owner, accessed data, and approver.
- Set review dates or expiration conditions for pre-authorized permissions if supported by the platform.
- Revoke unneeded scopes and inspect tokens/refresh tokens after changes.

### Abuse of Administrative Privileges

Administrator accounts can approve permissions affecting many users or organization-wide data. If such an account is compromised or grants permissions carelessly, the impact can be massive.

Risk mitigations include using dedicated administrator accounts, strong authentication, least-privilege administrative roles, independent approval for sensitive permissions, comprehensive logging, and periodic reviews. Do not use a global administrator account for routine tasks when a narrower role can perform the duty.

## 10. Example: Deploying a Calendar Application in an Enterprise

A company wants to deploy a calendar application for employees. The application requests `openid profile calendar.read` so users can sign in and view personal calendars.

1. The development team registers the client with an appropriate redirect URI, client type, and grant. The client requests only scopes needed for the feature.
2. Tenant policy allows user consent for basic profile scopes but requires admin approval for the calendar scope.
3. The administrator inspects the publisher, purpose, permissions, and data scope. If approved, the tenant may store a delegated grant for the application.
4. Users sign in and the application obtains tokens via Authorization Code + PKCE. Depending on configuration, the AS may skip re-prompting consent for scopes pre-approved by the admin.
5. The calendar API verifies the access token, checks the `calendar.read` scope, and enforces permissions on calendars the user is allowed to view.
6. When the company retires the application, the administrator revokes grants, disables or unassigns the application, and reviews active tokens/sessions per system mechanisms.

If the application needs a background job to aggregate calendars without a signed-in user, that is a different requirement. The organization must evaluate an application permission separately, limit which resources the job is allowed to read, and approve under appropriate authority. One should not convert delegated permissions into broad application permissions merely for background job convenience.

## 11. Checklist for Designers and Administrators

- [ ] Each requested scope maps to a specific feature and purpose.
- [ ] User consent is enabled only within the risk boundaries accepted by the organization.
- [ ] Sensitive scopes require a clear admin approval workflow.
- [ ] Delegated permissions and application permissions are evaluated separately.
- [ ] Pre-authorized permissions are restricted to the required client, tenant, resource, and scopes.
- [ ] Approvers hold appropriate roles and least-privilege administrative rights.
- [ ] Grants are recorded, audited, and reviewed periodically.
- [ ] The client handles denied consent, pending admin approval, or partial scope grants.
- [ ] The resource server still verifies tokens and checks permissions on each resource.
- [ ] Processes exist to revoke grants, refresh tokens, and sessions when an application or user no longer needs permissions.

Consent indicates who authorized an application to request a set of permissions in a given context. Organizational policy determines who has authority to grant permissions and which applications are permitted to operate. Pre-authorized permissions reduce repetitive interaction, yet are only safe when tightly bounded, monitored, and properly revocable. Ultimately, the resource server must still verify the token and decide specific actions on resources.
