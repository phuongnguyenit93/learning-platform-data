# Least Privilege by Application Feature

In OAuth 2.0, **scope** describes the permission boundary that a client requests and the Authorization Server can grant to an access token. The principle of least privilege requires an application to ask only for the permissions needed to complete the feature the user is currently using, within the right resource boundary and needed timeframe. When features change, the application needs to re-review requested permissions, token usage, and policies at the Resource Server.

An application may have multiple features with varying sensitivity levels: viewing profiles, reading documents, editing calendars, sending mail, or administering members. If the application always requests the broadest permissions as soon as the user logs in, users may grant more permissions than currently needed and a leaked token causes greater damage. Good design ties each feature to minimal scopes, the right receiving API, clear consent, and authorization checks at each resource.

This topic falls within general OAuth 2.0/OIDC identity and access security. The principles apply to web applications, SPAs, native apps, APIs, and automated workloads, independent of Java, Spring, or any specific framework.

## 1. Least Privilege in OAuth/OIDC

Least privilege means each client, user, or workload is granted only the set of permissions sufficient to perform its defined task. In OAuth 2.0, scope is one of the tools describing granted permissions. However, scope does not determine every aspect of authorization on its own.

A secure access decision usually combines multiple layers:

| Layer | Question | Control example |
| --- | --- | --- |
| Client | Which application is requesting permissions? | `client_id`, client type, registered grants, and client authentication. |
| Subject | Who or which workload is granted the permissions? | User identity, service principal, tenant policy. |
| Scope | Which types of operations is the client/token permitted to perform? | `documents.read`, `calendar.events.write`. |
| Resource/Audience | Which API or resource is the token sent to? | Resource indicator `https://api.example.com/documents` or audience per token profile. |
| Time | Until when are permissions valid? | Short-lived access token, `exp`, refresh, and revocation. |
| Resource policy | Is the subject allowed to act on the specific object? | Read only documents belonging to workspaces the user is permitted to access. |

Scope should be understood as one part of the authorization decision. The Resource Server must still verify the token, audience, expiration, scope, and business policies of the resource before executing an operation.

## 2. Splitting Features into Purpose-Driven Permissions

Before defining scopes, list the application's features and identify the minimum action each feature requires. Avoid designing a single scope granting read, write, delete, and admin rights for all data types if features can be separated.

Example for a collaboration application:

| Feature | Required action | Suggested scope | Permissions not to request if unneeded |
| --- | --- | --- | --- |
| Display profile | Read basic user info | `profile.read` | Edit profile, manage account |
| View documents | Read documents shared with the user | `documents.read` | Create, edit, delete, or share documents |
| Edit documents | Update content of editable documents | `documents.write` | Workspace administration, bulk deletion |
| View calendar | Read calendar events | `calendar.events.read` | Create, edit, or delete events |
| Create appointments | Create calendar events | `calendar.events.create` | Manage entire organization's calendars |
| Send notifications | Send notifications per assigned function | `notifications.send` | Read entire mailbox or user data |
| Member administration | Invite or remove workspace members | `workspace.members.manage` | System-wide admin rights if unnecessary |

Scope names in the table are system-defined examples, not universal OAuth standard scopes. The Authorization Server and Resource Server must agree on the exact meaning of each scope.

### 2.1. Separating Read and Write Permissions

Separating read and write permissions helps users grant only what is needed. A report-viewing feature needs only `reports.read`; a report-updating feature requires `reports.write`. If an application uses one `reports.manage` scope for reading, writing, deleting, and exporting data, users struggle to understand the permission boundary and APIs struggle to enforce narrow policies.

There is no need to create a separate scope for every button or every URL. Scopes should reflect a meaningful, stable group of security actions. Granular rules—such as who can edit which record or whether someone can delete another's data—should be checked at the resource authorization layer.

### 2.2. Naming Scopes Consistently

A good naming convention helps administrators and developers understand granted permissions. A `resource.action` structure can be used, such as `invoices.read`, `invoices.approve`, `members.invite`. When naming:

- Use words describing the resource and action; avoid vague names like `full_access` or `all`.
- Maintain a consistent convention across APIs and consent documentation.
- Distinguish user permissions from workload permissions when policies differ.
- Do not put personal data, user IDs, or dynamic values into scope names.
- Avoid changing the meaning of an existing scope; if boundaries need to change, create a new scope and plan a migration.

## 3. Mapping Features – Scopes – Resources

A practical way to apply least privilege is to build a mapping matrix before configuring clients. This matrix helps product, security, and API teams align on which feature needs which permissions, where permissions are enforced, and which data may be affected.

Example:

| Application feature | Target API | Minimal scope | Resource boundary | When permission is needed |
| --- | --- | --- | --- | --- |
| Sign in and display name | UserInfo/profile service | `openid profile` or profile scope per contract | Identity info needed for display | At sign-in |
| Open document list | Documents API | `documents.read` | Documents the user is allowed to view | When user opens documents section |
| Edit a document | Documents API | `documents.write` | Specific document the user has edit rights on | When user chooses edit |
| Create calendar event | Calendar API | `calendar.events.create` | Selected calendar or personal calendar | When user creates an appointment |
| Invite members | Workspace API | `workspace.members.invite` | Workspace where user has admin rights | When user opens invite feature |
| Background sync | Corresponding API | Minimal scope for sync; may need `offline_access` per OIDC | Synced resources | When user enables sync and maintained per consent |

`openid` is a mandatory scope to request OIDC authentication. Scopes like `profile`, `documents.read`, or `calendar.events.create` in the example carry meaning per the protocol or the API's own contract. `offline_access` is an OIDC scope relating to offline access requests and refresh token issuance, though the OP still applies its own policies and conditions.

### 3.1. One Client May Need Multiple APIs

An application may call multiple APIs, yet one should not assume a single access token works across all APIs. Each token needs an audience matching the Resource Server receiving it. A scope for the documents API should not be treated as permission for the calendar API.

If the Authorization Server supports Resource Indicators (the `resource` parameter per RFC 8707), the client can explicitly specify the target resource in the authorization request or token request as supported by the provider. The Authorization Server decides whether to issue a token for that resource. A resource indicator helps limit where the token is used; it does not grant permissions on its own and does not replace scope.

Conceptual request example for the documents API:

```http
GET /authorize?
  response_type=code&
  client_id=collaboration-app&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=openid%20documents.read&
  resource=https%3A%2F%2Fapi.example.com%2Fdocuments&
  state=...&
  code_challenge=...&
  code_challenge_method=S256
```

This is an example illustrating parameters, not a complete runnable URL. The client must generate `state`, PKCE challenge, and transaction parameters properly; the Authorization Server must authenticate the client and validate the requested resource and scopes.

## 4. Requesting Permissions at the Right Time: Incremental Authorization

Applications typically do not need every permission the moment a user logs in. **Incremental authorization** is the practice of requesting additional permissions when the user uses a feature that genuinely requires them. This approach makes consent easier to understand, reduces upfront granted permissions, and limits impact if the initial token is leaked.

Example:

1. Upon sign-in, the application requests only `openid profile` to verify identity and display the user's name.
2. When the user opens the documents section, the application requests `documents.read` and the corresponding resource.
3. When the user chooses to edit, the application requests `documents.write` if that permission has not yet been granted.
4. When the user enables background sync, the application explains the offline access need and requests appropriate permissions, e.g., `offline_access` along with the required resource scope.
5. If the user declines an optional permission, the application continues providing features that do not need that permission and explains which feature is unavailable.

Illustrative flow:

```mermaid
flowchart TD
    A[User opens app] --> B[Sign in with basic scopes]
    B --> C[App session created]
    C --> D{Which feature does user open?}
    D --> E[View documents]
    D --> F[Edit document]
    D --> G[Enable background sync]
    E --> H{Has documents.read?}
    F --> I{Has documents.write?}
    G --> J{Has sync permissions?}
    H -- No --> K[Request additional read scope]
    I -- No --> L[Request additional write scope]
    J -- No --> M[Explain and request appropriate consent]
    H -- Yes --> N[Call Documents API]
    I -- Yes --> N
    J -- Yes --> O[Perform sync per policy]
    K --> P[Authorization Server evaluates and prompts consent]
    L --> P
    M --> P
    P --> Q{Permission granted?}
    Q -- Yes --> R[Receive appropriate token and continue]
    Q -- No --> S[Inform feature requires permission]
    R --> N
```

Requesting additional scopes may require sending the user back to the OP or performing a new authorization request. The application must maintain a secure binding to the current session and transaction, validating `state`, nonce if using OIDC, PKCE, and the returned result. Permissions must never be self-elevated merely by appending scope strings to an API request after obtaining a token.

### 4.1. Consent Must Describe Understandable Actions

Users need to understand what the application wants to do with their data. A good consent screen describes actions and data types, for example:

- "View documents in workspaces you have access to" instead of just displaying `documents.read`.
- "Create events on the calendar you select" instead of "Manage calendars".
- "Sync documents when you don't have the app open" when asking for offline access.

Consent is presented by the OP/Authorization Server per policy. The application needs to declare permission purposes honestly, without misleading wording or bundling sensitive permissions into a generic description. Consent does not replace permission checks at the API and does not guarantee all requested permissions will be granted.

### 4.2. Do Not Use Incremental Authorization to Pressure Users

Request additional permissions only when the user selects a feature needing them. If the user declines, explain the concrete consequence and let them continue using parts of the app that do not require the permission. Do not infinitely repeat consent prompts or block unrelated features to coerce users into granting permissions.

## 5. Granted Scopes Do Not Replace Resource-Level Authorization

Scope usually has enough granularity to describe an action category, yet cannot always describe every business condition. For example, `documents.read` allows calling the document-reading function, yet does not mean the user can read every document in the system.

The Resource Server needs to enforce **object-level authorization** after verifying the access token:

- Does the user belong to the workspace containing the document?
- Was the document shared with the user or their group?
- Is the user the owner or do they have edit permissions?
- Is the resource in a state allowing the operation?
- Are permissions restricted by tenant, project, data classification, or time?

For example, an API receives a token with `documents.read` and the correct audience. The user requests `GET /documents/123`. The API must still check whether document `123` is within the scope the user is permitted to read. If not, the API denies access even though the token is valid.

```mermaid
flowchart TD
    A[Request arrives at API] --> B[Verify access token]
    B --> C{Issuer, signature, audience, expiration valid?}
    C -- No --> X[Deny]
    C -- Yes --> D{Scope sufficient for endpoint?}
    D -- No --> X
    D -- Yes --> E[Retrieve specific resource]
    E --> F{Subject permitted on resource?}
    F -- No --> X
    F -- Yes --> G[Execute operation]
```

Per-resource checks help prevent IDOR/BOLA (Insecure Direct Object Reference / Broken Object Level Authorization), where a user alters an object identifier in the URL or request to access someone else's data. Broad scopes cannot prevent this class of vulnerability on their own.

## 6. Delegated Permissions and Workload Permissions

OAuth 2.0 can issue tokens for a client to act on behalf of a user or under the client's own identity. These two cases must be distinguished because permission boundaries and verification rules differ.

| Permission type | Context | Example | How to restrict |
| --- | --- | --- | --- |
| Delegated access | Client calls API in the context of a user who granted permission | Calendar app creating events per user's permissions | Restrict scope, consent, audience, and the user's permissions on the specific calendar. |
| Application/workload access | Service calls API under its own identity | Scheduled metrics aggregation job | Issue dedicated workload identity, narrow scopes, specific audience, and secure credentials. |

With delegated access, scope does not give the user extra business permissions they do not originally possess. If the user can only read a document, a client holding a write scope must not bypass Resource Server policies. With workloads, there is no interactive user consent on each call; permissions must be explicitly granted and monitored by administrators or organizational policies.

Do not use Client Credentials to impersonate a user. If a service needs to perform an action on behalf of a user, use an appropriate delegated authorization flow and preserve subject context per the Authorization Server's contract.

## 7. Reducing Token Scope and Usage Lifetime

Least privilege is not only about picking scopes. A token can be misused if it has overly broad permissions, too large an audience, or too long a lifetime.

Measures to combine:

- **Minimal scopes:** request only operations needed for the feature.
- **Minimal audience/resource:** issue tokens for the exact target API or resource; do not use a multi-audience token if architecture can split per API.
- **Short-lived access tokens:** shrink the window in which a stolen token can be used.
- **Controlled refresh tokens:** request offline access only when genuinely necessary; apply rotation or sender constraints if appropriate for the client type and OP.
- **Sender-constrained tokens:** when the system supports DPoP or mTLS, bind tokens to the client's key/certificate to reduce replay risk by a thief.
- **Token protection:** do not write tokens to logs, URLs, or telemetry; store appropriately for the platform and limit readable processes.
- **Revocation and review:** revoke consent/tokens when an application no longer needs permissions, a client is compromised, or a user/administrator requests it.

Short-lived tokens reduce risk but do not replace permission controls. The Resource Server must still check scopes and resource permissions on every protected request.

## 8. Handling When Users Decline or Revoke Permissions

Applications need to design experiences for cases where users do not grant enough scopes:

1. The Authorization Server returns an error or grants only a smaller permission set per policy.
2. The client records the actually granted permissions and does not assume missing permissions exist.
3. When the user invokes a feature requiring missing permissions, the application explains what permissions the feature needs and only requests more if the user wants to proceed.
4. If the user declines, the application displays an appropriate status and lets them continue with other features.
5. If permissions are revoked, the application stops using related tokens/refresh tokens per the OP's mechanism, updates the session, and re-requests consent when validly needed.

Revoking consent does not necessarily invalidate an already-issued JWT access token immediately if the Resource Server only verifies signatures and claims locally. Systems need to pick appropriate mechanisms—such as short-lived access tokens, introspection, revocation lists, permission change events, or centralized session checks—to meet rapid revocation requirements.

## 9. Example: Project Management Application

A project management application has features to view projects, update tasks, invite members, and export reports. The application uses OIDC to sign in, then requests API permissions as needed.

| Moment | Feature | Requested scope | Additional API checks |
| --- | --- | --- | --- |
| Sign-in | Verify identity and display name | `openid profile` | ID token intended for client; check signature, issuer, audience, nonce, and expiration. |
| Open project list | Read projects | `projects.read` | Whether the user belongs to the organization/workspace and is permitted to view projects. |
| Update task | Edit task | `tasks.write` | Whether the user has permission to edit the specific task; project is unlocked. |
| Invite member | Invite user to workspace | `workspace.members.invite` | Whether the user holds an appropriate admin role in the target workspace. |
| Export report | Read report data | `reports.read` | Only data belonging to the tenant/scope the user is allowed to view. |

Upon sign-in, the application does not need to request `workspace.members.invite` or `tasks.write` if the user has not opened those features. When the user chooses to invite members, the application can request additional permissions; the Authorization Server evaluates the client, user, and governance policies. The API still checks admin roles on the specific workspace before sending invitations.

If the user does not grant member-invite permission, the application can still let them view projects or update tasks if those permissions were granted. This both reduces permissions held in the token and helps the application handle consent denial cleanly.

## 10. Common Design Mistakes

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Requesting all scopes at sign-in | Users grant broad permissions before using features; a leaked token has high impact. | Request basic scopes at sign-in and request more by feature. |
| Using `admin` or `full_access` scopes for many functions | Hard to understand consent and hard to restrict permissions to need. | Split scopes by resource and security-meaningful action. |
| Using one access token for all APIs | Token can be used at the wrong audience and expands blast radius. | Restrict tokens by resource/audience; use separate tokens when needed. |
| Treating scope as permission on all objects | IDOR/BOLA can arise even with valid scopes. | Check per-resource permissions at the API. |
| Treating requested scopes as granted scopes | Application may call functions without user agreement. | Record actual permissions and handle insufficient permissions. |
| Failing to separate read and write permissions | Read features hold unnecessary edit/delete rights. | Separate actions and request write permissions only when needed. |
| Requesting `offline_access` for every client | Long-lived refresh tokens increase risk if stolen. | Request offline access only when features genuinely need to run outside interactive sessions. |
| Not handling consent revocation | Application keeps using disallowed tokens or refresh tokens. | Track permission state, handle refresh errors, and revoke per policy. |
| Merging delegated and workload permissions | API struggles to distinguish user-delegated actions from service actions. | Use separate clients/grants and policies for workloads. |

## 11. Checklist for Applying Least Privilege

**Designing permissions**

- [ ] List features and required actions for each feature.
- [ ] Define scopes clearly by resource and action; avoid unnecessary generic permissions.
- [ ] Distinguish delegated access from application/workload access.
- [ ] Identify target APIs/resources for each scope group.
- [ ] Separate read, write, delete, and admin permissions where security-meaningful.

**Requesting permissions and consent**

- [ ] Request only basic scopes at sign-in.
- [ ] Request additional scopes when the user opens a feature requiring them.
- [ ] Describe consent using understandable actions and data types.
- [ ] Allow users to decline optional permissions while still using parts of the app not depending on them.
- [ ] Request `offline_access` or long-lived permissions only when genuinely needed.

**Enforcement and lifecycle**

- [ ] Resource Server verifies token signature/status, issuer, audience, expiration, and scope.
- [ ] API checks permissions on the specific object, tenant, and business context.
- [ ] Tokens have appropriate lifetimes, are protected, and never appear in logs/URLs.
- [ ] Refresh, rotation, sender constraints, or revocation mechanisms fit the client type.
- [ ] Periodically review and revoke unneeded scopes/consents.

When designing permissions for an API, answer in order: **Which action does the feature perform? Which API/resource does that action affect? What minimal scope describes the action? Does the user or workload have permission on the specific object? How long do the permissions need to exist?** These answers produce narrow access tokens, understandable consent, and controllable authorization policies.
