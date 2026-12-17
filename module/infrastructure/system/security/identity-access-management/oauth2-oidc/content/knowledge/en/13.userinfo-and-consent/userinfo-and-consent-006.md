# Per-Session, Per-Client, and Organization-Wide Consent

In OAuth 2.0 and OpenID Connect (OIDC), **consent** is the approval by a user or an authorized party for a client to request data access or perform a group of actions. Consent helps the approver understand which application is requesting which permissions and make a contextual decision. How this decision is stored and applied can vary: only for one time or one session, remembered for a specific client, or granted by an administrator at the organization/tenant level.

These three common consent scopes solve three different questions:

- **Per-session:** the decision is valid only for the current transaction or login session. The application may need to ask again when starting a new session.
- **Per-client:** the decision is remembered for a specific user and a specific application, typically tied to approved scopes/resources. When the application requests new permissions, the user may be asked again.
- **Organization-wide:** an organization administrator approves an application or permission group for a tenant. This decision may apply to multiple members, while remaining constrained by policies and each person's permissions.

OAuth 2.0 does not mandate that every authorization server share the same consent screen or consent storage model. This is a product and policy choice of the provider, implemented around grants, scopes, client registration, and governance rules. Therefore, when integrating, it is essential to understand the scope of each decision and not infer access permissions merely because a user clicked "Agree."

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, consent is part of the authorization process. OAuth 2.0 handles authorization; OIDC adds identity authentication. The principles below apply to web, mobile, and service applications in general, independent of Java, Spring, or any specific framework.

## What Is Consent and What Is It Not?

Consent is an approval decision with a subject, target, scope, and timestamp. In an OAuth/OIDC transaction, a client may request scopes such as `calendar.read`, `calendar.write`, or `openid profile`. The authorization server evaluates the request based on client configuration, policies, user identity, administrative privileges, and required consent. The outcome can be full approval, partial approval, or denial.

Consent must be distinguished from the following concepts:

| Concept | Question answered | Role |
| --- | --- | --- |
| Authentication | Who is the user? | Verifies identity; in OIDC, the client receives the result via a verified ID token. |
| Consent | Does the user or administrator approve the client requesting these permissions? | Records approval according to the applicable scope and policy. |
| Authorization grant | Which permissions does the authorization server allow the client to receive per protocol? | Serves as the basis for issuing tokens or handling the next flow step. |
| Access token | Which credential does the client hold to call a resource server? | Carries or references granted permissions, along with constraints such as audience and lifetime. |
| API authorization | Is the subject allowed to perform an action on a specific resource? | The resource server checks token, scope, tenant, ownership, roles, and business policies. |

Consent is neither an access token nor an administrative role inside the application. A user may approve `documents.read`, yet the API must still verify whether the document falls within what that person is permitted to view. Conversely, if a user has business permissions in the system but the client has not been granted the required scope, the API must still reject the under-privileged request.

## Three Consent Scopes

Consent scope determines where a decision is remembered and applied. A system may support one or more models, or combine them by permission type.

| Scope | Approving subject | Remembered scope | When is re-prompting typically required? |
| --- | --- | --- | --- |
| Per-session/transaction | Logged-in user | Authorization transaction or session defined by the provider | When the transaction/session ends, expires, or requested permissions change. |
| Per-client | User | User–client pair, potentially with tenant, resource, and scope set | When the client requests new scopes, significantly changes purpose, or the grant expires or is revoked. |
| Organization-wide | Authorized tenant administrator | Organization/tenant–client–approved permission set | When new permissions are added, an admin revokes them, policies change, or the client changes significantly. |

The names "per-session," "per-client," and "organization-wide" describe policy models. OAuth/OIDC does not impose a single consent storage schema. Providers may use different names and combine different lifetimes and policies. Clients must rely on provider documentation and protocol outcomes rather than assuming consent will persist long-term or apply automatically to every login.

## Per-Session or Per-Transaction Consent

Per-session consent is a decision valid only for a short timeframe, usually bound to an authorization transaction or a user session at the provider. When starting a new transaction, the provider may ask the user to review permissions again. This model is useful when permissions are sensitive, the purpose is one-off, or the organization wants users to actively review each data-sharing event.

For example, a user opens a financial analytics app and agrees to let the app read balances to generate a one-time report. The provider may record approval for the current transaction, issue appropriate tokens, and not remember consent to auto-apply on future connections. When the app requests reading transactions in another login, the user must review and decide again.

Characteristics of per-session consent:

- The decision is tied to a transaction/session context rather than a long-lived grant.
- Its lifetime may end when the session or transaction ends, or per a separate provider-set TTL.
- The client must not assume consent will persist on the next authorization request.
- Issued tokens still have their own lifecycle; the ending of a consent session does not necessarily invalidate already-issued access tokens immediately.
- If the client needs to ask the provider to display the consent screen again, OIDC provides the `prompt=consent` parameter; actual behavior and decision persistence still depend on the provider.

Do not confuse per-session consent with an SSO login session. A user may remain logged in at the OpenID Provider after a temporary consent decision expires. Conversely, logging out of the application does not necessarily delete long-lived consent stored at the provider.

## Per-Client Consent

Per-client consent remembers that a user approved a specific application to access a dataset or perform a group of actions. This model fits third-party applications that a user connects to repeatedly, such as a calendar app allowed to read an account's calendar.

The decision is typically bound to several elements:

- **Subject:** the user who approved.
- **Client:** the application receiving permissions, identified by `client_id`.
- **Scope:** specific approved permissions, such as `calendar.read`.
- **Resource/audience:** the API or resource to which permissions apply, if the provider manages by resource.
- **Tenant:** the organization in which the user is operating, in multi-tenant systems.
- **Time and status:** grant timestamp, expiration, last updated time, and revocation status.

For example, user A approves Calendar App X with `calendar.read`. Next time App X requests `calendar.read`, the provider may skip displaying the consent screen again if the decision remains valid. If X additionally requests `calendar.write`, the provider may ask the user to review the new permission. Consent for App X does not automatically apply to App Y, even if both apps are provided by the same publisher.

Per-client consent supports persistent connection experiences, but permission changes must be managed. Principles to apply:

1. Remember the exact client and subject; do not use a shared consent across all applications.
2. Store the approved set of scopes/resources, not just a `consented=true` flag.
3. When the client requests new permissions, request only the necessary incremental permissions and clearly state the purpose.
4. If the client changes ownership, changes purpose, or undergoes significant security changes, consider requiring re-consent per policy.
5. Allow users to view and revoke previously authorized application connections.

## Organization-Wide or Tenant Consent

In enterprise environments, application access permissions may need to be approved by an administrator on behalf of individual users. This decision is commonly called admin consent or organization-wide consent. It is bound to a tenant/organization and a specific application, allowing the application to use organization-approved permissions per policy.

For example, a company deploys a calendar management app for all employees. An administrator reviews the application, publisher, scopes, and required data access. After approving `calendar.read`, tenant members can use the app per policy without each person performing the same consent step individually. If the app additionally requests `calendar.write`, an administrator may have to approve the new permission before it can be granted.

Organizational consent needs clear boundaries:

- Only administrators or authorized roles may grant tenant-wide permissions.
- Decisions must be bound to the exact tenant and exact client; never apply them across other organizations.
- Distinguish delegated permissions (the app acts on behalf of a user) from application permissions (the app/workload acts on its own).
- Admin consent does not turn every member into an administrator and does not automatically grant business permissions over all records.
- Tenant policies may restrict which users can use the app, allowed groups, data residency, or action types.
- An audit trail is required for the approver, granted permissions, reason, timestamp, and any changes/revocations.

### Delegated permissions and application permissions

These two permission types have different approval and enforcement contexts:

| Permission type | Who is the acting subject? | Typical consent | Checks when the API receives a request |
| --- | --- | --- | --- |
| Delegated permission | Client acting on behalf of a logged-in user. | User approves or admin grants on their behalf per policy. | Check token, scope, user subject, and that user's permissions on the resource. |
| Application permission | The application/workload itself calling the API, with no interactive user in the request. | Usually requires organization administrator approval. | Check workload identity, application role/permission, audience, and resource policy. |

For example, `calendar.read` as a delegated permission may allow an app to read calendars within the scope the current user is allowed to access. An application permission might allow a sync service to read calendars across many mailboxes in a tenant within the admin-approved scope. This is a broader permission requiring strict controls.

## How Consent Scopes Combine

A system may enforce multiple layers of consent simultaneously. For example, an administrator approves an application at the organization level; individual users must still approve certain delegated scopes; and a specific transaction might require re-confirmation when requesting a sensitive operation.

Effective granted permissions can be envisioned as being constrained by all relevant conditions:

```text
Effective permissions
  ⊆ scopes requested by client
  ∩ scopes registered/allowed for client
  ∩ resource and policy server limits
  ∩ organization-approved permissions (if applicable)
  ∩ user-approved permissions (if applicable)
```

This is a mental model of simultaneous constraints, not a mandatory formula in OAuth. Some permissions may not require user consent; some may require only admin consent; the provider may also enforce additional policies. Regardless of the model, one layer of approval must never expand permissions beyond the limits of the remaining layers.

For example:

1. The organization approves App X to request `documents.read` in tenant T.
2. User A logs into tenant T and approves `documents.read` if policy requires user consent.
3. The client sends an authorization request requesting only the `documents.read` scope and corresponding resource.
4. The authorization server verifies registration, admin consent, user consent, and policies before issuing tokens.
5. The resource server verifies the token, audience, and scope, then checks whether A has permission to view the specific document in tenant T.

If the administrator revokes App X's permissions in tenant T, A's personal consent cannot restore the revoked organizational permissions. If A revokes personal consent in a model requiring user consent, A's access may be restricted even if admin consent remains. Exact precedence rules must be clearly defined by the provider and organization.

## Consent, Scopes, and Incremental Permission Requests

Scopes are how a client expresses the permission scope it wants to request; consent is the approval decision per policy. The two concepts are related but not identical. Scopes can be declared in an authorization request, for example:

```http
GET /authorize?response_type=code
    &client_id=calendar-app
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &scope=openid%20profile%20calendar.read
    &state=RANDOM_STATE
```

The provider can check previously approved permissions, decide whether consent needs to be displayed, and issue tokens according to the actual granted permission set. If the client later requests `calendar.write`, that is a scope change requiring separate evaluation. Do not send every scope that might be used in the future just to avoid showing consent again.

**Incremental authorization** is the approach of requesting additional permissions when the user actually enables a feature requiring them. For example:

1. At login, the app requests only `openid profile`.
2. When the user enables calendar viewing, the app requests `calendar.read`.
3. When the user enables event creation, the app additionally requests `calendar.write`.
4. If the user denies write permission, the app retains features that do not require that permission.

Some providers support incremental authorization or store consent per scope; other providers handle it differently. Clients must check documentation, handle partially granted scopes, and not assume an earlier consent covers new permissions.

## When Should Re-Displaying Consent Be Requested?

OIDC defines the `prompt` parameter for authorization requests. The `prompt=consent` value asks the OpenID Provider to display the consent UI again according to OIDC rules and provider policy. It does not mean the server is forced to grant every permission, nor does it replace client registration checks or admin approval.

Cases where re-evaluating consent may be needed:

- The client requests new scopes or a new resource.
- The purpose of data usage changes significantly.
- The application changes publisher, ownership, or data-processing policy.
- Prior consent expired, was revoked, or no longer meets policy.
- The organization changes policy or requires admin re-approval.
- A high-sensitivity operation requires explicit confirmation in the current transaction.

Do not overuse `prompt=consent` on every request. Prompting users repeatedly causes fatigue and leads them to click agree out of habit. Re-prompt only when there is a meaningful change or policy requires it. With `prompt=none`, the client asks the provider to process non-interactively; if consent or login is required and cannot be completed silently, the provider may return an error such as `consent_required` or `login_required` depending on context. Clients must handle these errors with an appropriate interactive flow.

## Revoking Consent and Impact on Tokens

Consent can be revoked by the user, an administrator, or organizational policy. Revoking consent means the previous approval decision can no longer be used to grant new permissions within the revoked scope. However, revoking consent does not automatically guarantee that every already-issued access token becomes invalid immediately.

| Component | Possible impact when consent is revoked |
| --- | --- |
| Authorization grant | The provider may invalidate the grant or mark it unusable for subsequent token issuances. |
| Refresh token | May be revoked or refresh attempts rejected per policy. |
| Opaque access token | Resource servers may reject it early if checking status via introspection or a central state store. |
| Self-verifying JWT access token | May still be accepted until `exp` if resource servers do not check revocation state; requires appropriate TTL and revocation mechanisms. |
| Application session | The application may need to end the session or require re-authentication/re-consent depending on the revoked permissions. |

For fast revocation enforcement, systems can combine revoking refresh tokens, an RFC 7009 revocation endpoint, RFC 7662 introspection, short token lifetimes, denylists, or revocation events between the authorization server and resource servers. Not every architecture supports every mechanism; latency and limitations of each option must be evaluated.

When a user revokes a client's permissions, the connection management UI should explain which data the application will lose access to. When an administrator revokes organizational permissions, the system needs to log an audit record, notify the application owner per procedure, and verify that resource servers enforce the new decision.

## Designing Understandable and Responsible Consent Interfaces

The consent screen is where a user or administrator makes a decision affecting data. Its content must describe the application, publisher, requested data, purpose, and consequences of approval.

A good screen should:

- Display the application name and publisher verified through the provider's process.
- Explain scopes in user language, such as "view calendar" instead of only `calendar.read`.
- Distinguish read, create, edit, delete, and admin permissions.
- Indicate whether data belongs to a personal account or organizational scope.
- Clarify when permissions are remembered and how to revoke them.
- Allow denial without misleading the user or pressuring them into accepting unnecessary permissions.
- For admin consent, display tenant scope, delegated/application permission type, and impact on members.

Avoid misleading UI such as a "Continue" button disguising broad permission grants, vague descriptions like "access account," or bundling read and write permissions into one unclear item. For sensitive permissions, extra explanation or role-based approval may be required.

## Storing and Managing Consent Records

The provider or identity management system may store consent records to determine whether to prompt again. A reference data model:

| Field | Content to manage |
| --- | --- |
| `consent_id` | Identifier of the consent record. |
| `subject_id` | User who approved, if user consent. |
| `tenant_id` | Organization/tenant to which the decision applies, if applicable. |
| `client_id` | Application receiving permissions. |
| `resource` / `audience` | API or resource to which permissions are directed. |
| `scopes` / `permissions` | Set of approved permissions. |
| `consent_type` | Classification such as user, admin, session, or policy-defined decision type. |
| `granted_at`, `expires_at` | Grant time and expiration time if any. |
| `status` | Status such as active, revoked, or expired. |
| `approved_by` | User or administrator who made the decision. |
| `policy_version` | Policy/terms version effective at the time of approval. |
| `audit_reference` | Reference to audit events and reason for change. |

This is an illustrative schema, not a standard OAuth/OIDC format. Store only needed data; protect records against unauthorized modification; restrict who can read or modify them; and record grant, modification, and revocation history. Do not use a single global agreement flag instead of explicitly recording client, subject, resource, and permissions.

When updating consent, race conditions between concurrent requests must be handled. For example, a session might be requesting an additional scope while an administrator revokes tenant permissions. The authorization server must ensure the latest decision and authoritative policy are enforced before issuing tokens. Resource servers must also receive changes through an appropriate synchronization mechanism.

## End-to-End Example: Calendar App in an Enterprise

A company deploys Calendar App X for employees. The app needs to read calendars to display meeting schedules, and only some users need permission to create events.

1. The tenant T administrator reviews the publisher and approves App X with the delegated permission `calendar.read`.
2. Employee A logs in via OIDC. The client requests `openid profile calendar.read`; the provider checks admin consent and policies. If user consent is required, A approves reading the calendar.
3. The provider remembers per-client consent for A in tenant T per policy. Next time X requests the exact approved scopes, the provider may not need to ask again.
4. When A enables event creation, X additionally requests `calendar.write`. The provider presents the new permission and requires consent or admin approval per policy.
5. If A denies, X continues displaying the calendar without enabling event creation.
6. If the administrator revokes `calendar.read` for X in tenant T, new token issuances are blocked per policy. Refresh tokens/grants may be revoked; resource servers need a mechanism to handle already-issued access tokens.
7. The calendar API verifies the access token, audience, scope, and A's permissions on the specific calendar. Admin consent does not permit A to read every employee's private calendar if policy does not grant that permission.

```mermaid
sequenceDiagram
    actor Admin as Tenant administrator
    actor User as Employee A
    participant App as Calendar App X
    participant OP as OpenID Provider / Authorization Server
    participant API as Calendar API
    Admin->>OP: Approve client X with calendar.read for tenant T
    User->>App: Log in and connect calendar
    App->>OP: Authorization request: openid, profile, calendar.read
    OP->>OP: Check admin consent, user consent, and policies
    OP-->>App: Authorization code
    App->>OP: Exchange code at token endpoint
    OP-->>App: ID token and access token per grant
    App->>API: Call API with access token
    API->>API: Check token, scope, and permissions on A's calendar
    API-->>App: Permitted data
    Admin->>OP: Revoke tenant permissions of client X
    OP->>OP: Block new grants and enforce revocation policy
```

## Security Controls and Consent Governance

Consent is part of the trust boundary. A forged, overly broad, or mis-scoped tenant decision can allow an application to access data beyond its intended purpose.

Recommended controls:

1. **Verify client and publisher.** Display app information from verified metadata; do not trust client-asserted names or logos without verification.
2. **Least privilege.** Request only scopes needed for current features; separate read/write/admin scopes; avoid wildcard permissions.
3. **Tenant binding.** Every admin consent must bind to a specific tenant. Never use tenant A's decision to grant permissions for tenant B.
4. **Approval authorization.** Only authorized admins may grant application permissions or broad organizational permissions; consider dual approval for highly sensitive permissions.
5. **Separate user consent and admin consent.** Store and verify the two decision types separately; never treat admin consent as automatic permission over every user resource.
6. **Comprehensive auditing.** Log subject, client, tenant, scope, resource, timestamp, policy version, decision, and revocation events. Do not log tokens or secrets.
7. **Change management.** Re-evaluate when a client changes ownership, scopes, resources, publisher, or intended use.
8. **Effective revocation.** Connect consent revocation to grants, refresh tokens, access tokens, and resource servers within timing requirements.
9. **Protect consent data.** Restrict read/edit access, encrypt where needed, prevent tampering, and maintain appropriate immutable audits.
10. **Prevent consent fatigue.** Do not re-prompt unnecessarily; request additional permissions only when a feature genuinely needs them and clearly explain the impact.

## Handling Denials and Consent Errors

The authorization server may deny a request because the user did not approve, the client is not allowed to request the scope, the organization lacks admin consent, or policy blocks the permission. The client must distinguish protocol errors from denial decisions:

| Situation | Handling |
| --- | --- |
| User denies consent | End the transaction safely; preserve features not requiring the denied permissions; do not loop pressuring prompts. |
| `consent_required` in a non-interactive flow | Switch to an interactive authorization request so the user can review consent if policy permits. |
| Invalid scope or disallowed for client | Check client registration and provider documentation; do not try broader scopes on your own. |
| Admin consent required | Direct the owner/administrator of the right tenant to complete approval per procedure. |
| Admin revoked permissions | Stop calling APIs with the old grant once aware the decision was revoked; handle refresh/re-auth per policy. |
| Only partial scopes granted | Adjust features to actual permissions; request additional permissions when needed, with explanation. |

Do not treat user consent denial as an error requiring automatic retries. The client should record the denial state as needed to avoid looping prompts in the same flow and respect the user's decision. If the user actively chooses to retry later, start a new transaction per policy.

## Consent Design Checklist

| Category | Questions to answer |
| --- | --- |
| Scope | Does consent apply per-transaction/session, per-client, or per-tenant? Are multiple scopes combined? |
| Subject | Who can approve: user, admin, or both? Which roles can grant admin consent? |
| Permissions | Which scopes/resources are requested, granted, remembered, and revoked? Are delegated/application permissions separated? |
| Lifetime | Does consent have a TTL, expire with the session, or persist until revoked? |
| Changes | When adding scopes or changing purpose, publisher, or owner, is re-prompting/re-approval required? |
| Tenant | Are records accurately bound to tenant and client? Are cross-organization mix-ups prevented? |
| Tokens | How does consent revocation impact grants, refresh tokens, and already-issued access tokens? |
| Resource server | How does the API verify audience, scope, subject, tenant, and permissions on each resource? |
| Transparency | Does the screen clearly explain data, purpose, permission types, and how to revoke? |
| Audit | Are the approver, timestamp, permissions, policy version, and change reason logged? |

## Common Design Mistakes

- **Treating one-time consent as permanent approval.** Clearly define lifetime and scope; per-session consent does not automatically become per-client consent.
- **Storing a single `consented=true` flag for all permissions.** Record the exact subject, client, tenant, resource, and set of approved scopes.
- **Reusing one client's consent for another client.** Bind decisions to the specific `client_id` and re-verify when issuing tokens.
- **Treating admin consent as permission for every employee.** Admin consent only lets the app operate within approved scopes; APIs still check each subject's and resource's permissions.
- **Confusing delegated permissions with application permissions.** Distinguish an app acting on behalf of a user from a workload calling APIs on its own; application permissions typically carry broader impact.
- **Requesting all scopes upfront on first login.** Apply incremental authorization and request permissions only when features need them.
- **Using `prompt=consent` on every login.** Re-prompt only when permissions or policies change significantly.
- **Assuming consent revocation immediately invalidates all access tokens.** Evaluate TTL, introspection, revocation, and state synchronization mechanisms at resource servers.
- **Not isolating consent by tenant.** Can mistakenly grant permissions across organizations; every admin decision must bind explicitly to a tenant.
- **Missing audit trails or revocation UI.** Users and administrators must be able to see which apps hold permissions and terminate those permissions.

When designing consent, determine who has authority to approve, how long the decision applies, and for which client/resource. Per-session consent suits short-lived decisions; per-client consent supports remembered app connections per user; organization-wide consent enables administrators to approve at the tenant scope. Regardless of the model used, the authorization server must still enforce client registration and policies, and the resource server must verify tokens and permissions on specific resources. This separation helps users understand data sharing, lets administrators govern apps in the organization, and ensures APIs perform only authorized actions.
