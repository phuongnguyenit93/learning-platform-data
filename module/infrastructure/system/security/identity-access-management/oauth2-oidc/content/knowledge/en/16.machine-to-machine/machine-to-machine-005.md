# App Permissions vs. Delegated Permissions

In OAuth 2.0, an application can call an API on behalf of a signed-in user or call an API using the application/workload's own identity. These two models give rise to two different permission types: **delegated permissions** allow an application to act within a user's context; **app permissions** allow an application to act as a workload without a signed-in user. Properly distinguishing these two permission types helps the API determine who is requesting the action, who granted consent, and how access scope should be controlled.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication, and covers authorization code, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and defenses against attacks across web, mobile, and service applications. Content applies at the protocol and general security architecture level, independent of Java, Spring, or specific frameworks.

## 1. Two different questions: on whose behalf is the application acting?

Suppose an invoicing service exposes the API `invoices.example.test`. A web application lets employees view their own invoices; a scheduled nightly job needs to read all invoices to generate accounting reports.

- When an employee logs in and the app reads invoices within what that person is allowed to see, the app acts **on behalf of the user**. This is delegated access.
- When the scheduler runs automatically at midnight with no interactive user, the workload calls the API using its own identity. This is app-only access.

The distinction does not lie in whether the client is a web app or a service. A web app may use delegated permissions; a backend may use delegated tokens when acting on behalf of a user, or app permissions when running background jobs. The core question is whether the API is receiving a request in a user context or in a workload context.

| Attribute | Delegated permission | App permission |
|---|---|---|
| Acting identity | Application/client together with the user | Application/workload by itself |
| Does a user need to sign in? | Usually requires an authenticated user in the authorization flow | No interactive user needed at token acquisition time |
| Permission context | Delegated application permissions combined with user permissions and policies | Permissions granted directly to the workload under organizational policy |
| Common flow | Authorization Code + PKCE; may include refresh tokens per policy | Client Credentials or equivalent workload identity |
| Consent/approval | User may consent; some scopes require admin consent | Typically requires administrator or application-permission governance approval |
| What the API must check | Client, user, scopes, and resource-level permissions | Client/workload, app role/permission, and resource policy |
| Example | Employee reading invoices they are authorized to view | Reconciliation service reading the invoice set assigned to the workload |

## 2. Delegated permissions: application acting on behalf of a user

Delegated permissions allow a client to call an API in the context of an authenticated user. The user is part of the access decision, alongside the application and the granted permissions.

Example: an employee signs into the invoice management app. The app requests scope `invoices.read`, and the user or administrator approves per policy. An access token is issued for the app to call the API. The API checks the scope and continues verifying whether the employee is allowed to view a specific invoice.

A common flow:

1. The user initiates login in the client.
2. The client sends an authorization request via the Authorization Code Flow, using PKCE for public clients and per modern best practices for confidential clients.
3. The client requests delegated scopes published by the API, such as `invoices.read`.
4. The Authorization Server authenticates the user and handles consent or admin approval.
5. The client exchanges the authorization code for an access token.
6. The client sends the access token to the API.
7. The API verifies the token, identifies the user and client, checks delegated scopes, and enforces resource permissions.

In the delegated model, user consent for an application does not mean the application can exceed the permissions the user possesses. If the user cannot view invoices from another department, an invoice-reading scope does not grant that business permission by itself.

### Delegated access token example

Illustrative payload after the token has been verified; claim names and representations depend on the Authorization Server:

```json
{
  "iss": "https://login.example.test",
  "aud": "https://invoices.example.test",
  "sub": "user-4821",
  "client_id": "invoice-web",
  "scope": "invoices.read",
  "exp": 1893456000
}
```

On some platforms, delegated scopes appear in the `scp` claim; on others, the claim name or encoding may differ. OAuth 2.0 does not mandate a universal JWT claim named `scp`. The API must adhere to the access-token profile and contract agreed upon with the Authorization Server.

## 3. App permissions: workload acting with its own identity

App permissions grant access directly to a client/workload. The API does not rely on a signed-in user to authorize the request. Permissions are typically approved by an administrator, resource owner, or the organization's application-governance workflow.

Example: the `invoice-reconciliation-worker` service running on a schedule needs to read organization-scoped invoices for reconciliation. The service authenticates using workload credentials, obtains an access token via the Client Credentials Grant or an Authorization Server-supported workload identity mechanism, and calls the API.

A common flow:

1. An administrator registers the workload and approves the required app permissions.
2. The workload has a managed machine identity, such as a service principal, workload identity, or client registration.
3. The workload authenticates with the Authorization Server using an appropriate method: private key assertion, mTLS, protected client secret, or identity federation.
4. The workload sends a token request via the Client Credentials Grant.
5. The Authorization Server checks the client, grant, scope/resource, and issuance policy.
6. The Authorization Server issues an app-only access token.
7. The workload calls the API; the API verifies the token and checks the permissions granted to the workload.

There is no user login step or interactive consent in Client Credentials. App permission approval typically occurs beforehand during client configuration/governance. If the workload needs new permissions, the corresponding approval workflow must be updated; never add scopes directly to requests to bypass approval.

### App-only token example

```json
{
  "iss": "https://login.example.test",
  "aud": "https://invoices.example.test",
  "sub": "workload-9931",
  "client_id": "invoice-reconciliation-worker",
  "roles": ["Invoices.Read.All"],
  "exp": 1893456000
}
```

The example uses `roles` to illustrate app permissions. This is a convention of certain ecosystems/Authorization Servers, not a universal OAuth 2.0 claim. Other platforms may use different claims or introspection. The API must know the exact app-only token profile issued to it.

In app-only tokens, `sub` may represent the client/workload instead of a user. Do not deduce that having `sub` always implies a user session. The API needs to determine whether a token is delegated or app-only according to a trusted profile, not merely by the presence or absence of a single claim.

## 4. Comparing token issuance flows

```mermaid
flowchart TD
    A[Application needs to call API] --> B{Acting on behalf of a user?}
    B -- Yes --> C[Authorization Code + PKCE]
    C --> D[User authenticates and consents per policy]
    D --> E[Delegated access token]
    E --> F[API checks client + user + delegated scope]
    B -- No --> G[Workload identity / Client Credentials]
    G --> H[Administrator pre-approved app permissions]
    H --> I[App-only access token]
    I --> J[API checks workload + app permissions]
```

Both flows may access the same API, but the API must distinguish the permission context. Do not treat a delegated access token as an app-only token or vice versa merely because both share the same audience.

### Delegated token request example

The request below illustrates the Authorization Code Flow; the user is first redirected to the authorization endpoint, and then the client exchanges the code at the token endpoint:

```http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization_code>&redirect_uri=https%3A%2F%2Finvoice.example.test%2Fcallback&client_id=invoice-web&code_verifier=<pkce_verifier>
```

Scopes are requested in the authorization request and must match scope names published by the API. Confidential clients also authenticate using their registered client authentication method.

### App-only token request example

```http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=invoice-reconciliation-worker&scope=https%3A%2F%2Finvoices.example.test%2F.default
```

The scope value in the example is a convention of some providers to request the pre-configured set of app permissions. Not all Authorization Servers support the `/.default` syntax; follow the exact documentation and profile of the provider. The client must also authenticate via registered credentials or workload identity.

Per RFC 6749, the Client Credentials Grant is for confidential clients. The token response of this grant must not contain a refresh token per specification; the workload typically requests a new access token when needed by re-authenticating the client.

## 5. Consent and permission approval

Consent is part of granting access, but how consent works differs between delegated permissions and app permissions.

### Delegated consent

Users may be asked to approve allowing an application to act on their behalf. Depending on Authorization Server policy, some scopes can be self-consented by users; sensitive or admin-restricted scopes may require admin consent.

When designing delegated permissions:

- Explain the data the application will access and the actions it can perform.
- Request only the scopes needed for the feature in use.
- Respect user refusal; do not enable features when scopes are not granted.
- Do not equate consent with resource ownership. The API must still enforce user authorization.
- When requesting new scopes, use an appropriate authorization flow; refresh tokens do not expand previously granted permissions.

### App permission approval

App permissions often grant a workload broader access than a single user's permissions, such as reading data across an entire organization. Therefore, granting permissions usually requires approval from an administrator or resource owner. Some platforms call this process admin consent, application permission grant, or app-role assignment.

The governance workflow should record:

- Which workload/client was granted permissions.
- Which API/resource is the target.
- The specific app permissions and business justification.
- Who or which role approved them.
- Issuance date, tenant/organization scope, and review expiration.
- Revocation procedure when the workload no longer needs the permissions.

Do not confuse admin consent for a delegated scope with an app permission grant. A delegated permission with admin consent still expects a user in the token; an app permission allows a workload to operate without user context. Read the permission type in the API registration and token profile rather than relying only on who approved it.

## 6. How does an API determine whether a token is delegated or app-only?

The Resource Server must not decide based only on a client name sent in the request or an arbitrary header. It must verify the access token per the agreed profile, then apply policy for the corresponding token type.

Basic steps:

1. Verify the token: signature or introspection, issuer, audience/resource, lifetime, and mandatory claims.
2. Determine the permission type per the Authorization Server's token profile: delegated or app-only.
3. Verify the client/workload is permitted to call the API and matches the tenant/organization.
4. For delegated tokens, identify the user subject and check delegated scopes along with resource permissions.
5. For app-only tokens, check the app permissions/roles granted to the workload and corresponding resource limits.
6. Apply additional business policies: data state, ownership, tenant isolation, data classification, and operational conditions.
7. Reject if a cryptographically valid token has the wrong permission type, lacks permissions, or targets the wrong resource.

Decision matrix example:

| API operation | Delegated token | App-only token |
|---|---|---|
| View user's own invoices | Allow if read scope is granted and user has access to the invoice | Deny if app permission is not designed for user operations; do not spoof user owner. |
| Reconcile all invoices on a schedule | Often unsuitable as it requires user session/consent and user permissions | Allow if workload has required app permissions and operates within approved bounds. |
| Delete invoice | Requires appropriate scope and user/resource permission checks | Requires dedicated delete app permission, strong approval, and extra controls. |

## 7. Do not confuse app permissions with user business roles

An application may have internal roles such as `BillingAdmin`, `InvoiceApprover`, or `ReadOnlyUser`. These are business roles for users within the system. App permissions, by contrast, are permissions an organization grants directly to a workload/client to call an API.

Example:

- `InvoiceApprover` may be the role of an employee allowed to approve invoices.
- `Invoices.Read.All` may be an app permission allowing a workload to read all invoices within a tenant.

Both names might be represented as claims or role configurations, yet their meaning and principal differ. The API must know whether a role belongs to a user or a workload. Do not assign app permissions into a user session as if they were user roles; nor assume a workload can act merely because some user holds an admin role.

## 8. Principle of least privilege for app permissions

App permissions can create a large blast radius because the workload is not constrained by a single signed-in user's permissions. If a workload's credentials are leaked, an attacker can exercise all granted app permissions until detected or revoked.

Measures to apply:

1. Create separate identities per workload and environment; do not share one client identity across services.
2. Grant only the minimal app permissions required for necessary APIs and actions.
3. Separate read, create, update, and delete permissions; avoid org-wide permissions if only a subset of data is needed.
4. Prefer workload identity federation, certificates, or private-key assertions where appropriate; if using secrets, store in a secret manager and rotate.
5. Restrict where the workload can run and who can modify configs/credentials.
6. Periodically review app permissions, documenting owners and justification.
7. Monitor app-only activity separately from user activity.
8. Revoke grants or disable workloads when no longer needed or upon suspected credential exposure.
9. The Resource Server continues enforcing tenant, resource, and business constraints; broad app permissions do not bypass data checks.

## 9. Protecting delegated permissions

Delegated access also requires permission bounds. Having a user in the token does not make every action safe.

- Request minimal scopes and use incremental authorization when features require more access.
- Use Authorization Code + PKCE, protecting `state` and callbacks.
- Verify access tokens at the API, checking issuer, audience, expiration, and scopes.
- Check user permissions on each resource, rather than relying solely on scopes.
- Protect refresh tokens and support rotation/revocation per policy.
- Do not use email or display name as an identifier key; link users via appropriate issuer/subject pairs.
- When a user is locked or leaves the organization, handle sessions and grants per policy; do not assume already-issued tokens disappear immediately.

## 10. Scenarios to distinguish

### User-initiated background task

An employee clicks "Export my report," and the backend processes it asynchronously. If the report should only include data that employee can view, the backend should securely preserve the delegated context or create a job bound to the verified user/tenant. Do not switch to an org-wide read app-only token and forget to filter data by the user.

### Organization-wide background task

A workload runs nightly to reconcile all data approved by an administrator. App-only access fits better because it does not depend on a signed-in user. Permissions must be approved, bound to the specific workload, and scoped to the task.

### Service receiving a user request and calling another service

If a service needs to call a second API on behalf of the user, token exchange or an On-Behalf-Of flow may be needed per platform. This remains a delegated context and requires dedicated policies. Never convert a delegated token into an app-only token by altering claims or swapping client IDs. Token exchange does not automatically grant permissions beyond allowed policies and grants.

## 11. Common implementation mistakes

- **Using app permissions for personal features:** the workload might read data beyond the user's permissions; keep delegated context and verify ownership.
- **Using delegated permissions for non-user tasks:** creates dependencies on user sessions, consent, and refresh tokens; use workload identity if the task is truly service-executed.
- **Treating admin consent as delegated permission:** who approved it does not determine token type; distinguish grant type and user/app context.
- **Treating `roles` or `scp` as universal OAuth claims:** these are conventions of certain providers; adhere to the specific token profile.
- **Only verifying a valid token signature:** still must verify issuer, audience, lifetime, token type, and permissions.
- **Using ID tokens to call APIs:** ID tokens are for OIDC clients; APIs require access tokens with the right audience/resource.
- **Treating app permissions as user roles:** the authorized principals differ; do not mix workload permissions into user context.
- **Granting org-wide permissions for convenience:** increases blast radius; constrain resources and operations.
- **Sharing credentials across multiple workloads:** complicates attribution and individual revocation; create distinct identities.
- **Failing to review stale app permissions:** permissions accumulate over time; require owners, expiry/reviews, and revocation procedures.

## 12. Testing matrix

| Test case | Expected result |
|---|---|
| User logged in, token has valid delegated scope | API identifies the correct user/client, verifies scope and resource permissions. |
| Delegated token lacks required scope | API rejects with an appropriate permission error. |
| Delegated token is valid, but user does not own the resource | API rejects per resource policy. |
| Client Credentials token has approved app permission | API allows the exact operation and granted scope. |
| App-only token lacks required app permission | API rejects. |
| App-only token sent to an endpoint supporting only delegated tokens | API rejects; does not simulate user context. |
| Delegated token sent to an endpoint supporting only workloads | API rejects. |
| Token has wrong audience | API rejects before business processing. |
| Token is valid, but tenant is not permitted | API rejects per tenant policy. |
| App permission is revoked | Token/grant is handled per revocation and cache mechanisms; workload stops receiving new permissions. |
| Workload credential is rotated | Only registered and currently valid credentials are accepted. |
| Workload A tries to use Workload B's credential | Rejected or detected via identity binding. |
| Background task on behalf of user runs after user logout | Behavior follows task policy; does not silently escalate to app-only. |

## 13. Takeaways

Delegated permissions allow an application to call APIs on behalf of a user; effective access depends on the grant, scopes, user identity, and resource policies. App permissions allow a workload to call APIs under its own identity, typically via Client Credentials or workload identity, after organizational/admin approval. Delegated tokens carry user context; app-only tokens do not represent a signed-in user. Claims like `scp` and `roles` are conventions of certain platforms, not universal mandatory OAuth formats. APIs must verify tokens, accurately distinguish permission types, and check tenants/resources. Choose delegated access for actions on behalf of a user and app-only for independent workload tasks; always enforce least privilege, protect credentials, and review/revoke permissions throughout the service lifecycle.

## Standard references

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Sections 4.1 Authorization Code Grant and 4.4 Client Credentials Grant.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- OpenID Connect Core 1.0 — distinguishing OIDC authentication from OAuth API access permissions.
