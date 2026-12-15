# Admin REST API and Administrative Tokens

## Goal and Running Scenario

A provisioning service needs to read accounts, onboard users, and update attributes entrusted to its management by the organization. Instead of automating clicks in the Admin Console, the service can call the Keycloak Admin REST API using an access token of a principal with appropriate permissions.

The challenge goes beyond obtaining a token. The system must distinguish the token endpoint from the Admin API, the token source from the target realm, the client ID from the internal ID, while also bounding privileges and avoiding duplicate mutations on network failures.

After this lesson, learners can:

- Explain that an administrative token is fundamentally an access token with the right purpose and administrative permissions.
- Choose human or service account identities for each category of task.
- Prepare tokens and audience/scope requirements accurately per version.
- Read resources through proper endpoints and handle responses, pagination, and conflicts.
- Design token caching, retries, and auditing for a reliable administrative tool.

Examples use HTTP and pseudocode, independent of language or framework. This lesson performs no changes against a live Keycloak system.

## 1. Admin REST API and Token Endpoint Serve Different Roles

Example within the same realm `workforce`:

```text
Keycloak Base URL:
https://id.example.test

Token endpoint:
https://id.example.test/realms/workforce/protocol/openid-connect/token

Admin REST API for target realm:
https://id.example.test/admin/realms/workforce
```

The token endpoint issues tokens according to the grant and client authentication method. The Admin API validates credentials and permissions to execute administrative operations.

```mermaid
sequenceDiagram
    participant Job as Provisioning service
    participant Token as Keycloak token endpoint
    participant Admin as Admin REST API
    Job->>Token: Authenticate client and request access token
    Token-->>Job: Access token, lifetime, and related metadata
    Job->>Admin: Admin request + Authorization Bearer
    Admin->>Admin: Validate token, purpose, and resource permissions
    Admin-->>Job: Result or error per endpoint contract
```

The Admin API is a privileged surface. Never place administrative credentials in a frontend or distribute shared administrative tokens to client applications.

Also do not confuse the Admin REST API with the Account API for user self-service account management, the Client Registration API, or business APIs. They have distinct purposes and authorization rules.

Endpoint/schema documentation must be taken from the [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html) for the exact deployed version.

## 2. An "Admin Token" Is Not an All-Powerful Password

In this lesson, an administrative token is an access token accepted by the Admin API whose principal holds permission to execute the requested operation.

A typical request uses:

```http
Authorization: Bearer <admin-access-token>
```

Conditions to separate:

| Condition | Meaning |
|---|---|
| Verifiable token | Valid issuer, integrity, and lifetime |
| Token intended for Admin API | Audience/scope/profile matching the version and configuration |
| Authorized principal | Administrative roles or fine-grained permissions for the operation/resource |
| Properly targeted request | Valid realm, object ID, method, and payload |

Successfully obtaining a token does not mean administration is permitted. An ID token is not used in place of an access token; a refresh token is also not sent as the bearer credential to the Admin API.

An application user's access token is not automatically valid for administration merely because it is in the same realm. A business role name such as `billing-admin` also carries no automatic Keycloak administrative role meaning.

Do not alter mappers to inject administrative role strings and treat that as valid authorization. Permissions must be assigned through supported administrative mechanisms and verified on the actual principal.

## 3. Choose the Principal by Task

### 3.1. Human Administrators Performing Interactive Work

Use individual identities, supported login flows, MFA, and session policies aligned with administrative responsibility. This allows audits to identify who acted and allows revoking privileges when roles change.

Do not share a single administrative account across an entire team when individual accountability is needed. Also do not embed human administrator passwords in scripts as a default integration method.

### 3.2. Automated Services

A confidential client's service account suits non-interactive jobs. For example, client `directory-provisioner` serving only a defined provisioning function.

Conceptual setup:

```text
Client authentication: enabled
Service account: enabled per version capability/UI
Credentials: managed on the server via an appropriate mechanism
Permissions: only roles/permissions needed for assigned resources and operations
Client scope for Admin API: per version requirements
```

Keycloak describes how service accounts obtain tokens via client credentials and the relationship between roles assigned to a service account and role scope mappings in [Using a service account](https://www.keycloak.org/docs/latest/server_admin/#_service_accounts).

A client is a workload identity, not a representation of a logged-in end user. Audits should record the executing service account alongside a request ID and initiator when backed by trusted business evidence.

### 3.3. Constraining Roles and Permissions

Administrative roles from `realm-management` may be used within a defined scope, or FGAP may be used for finer restrictions. The `realm-admin` role is not a sensible starting configuration for every automated task.

If a job only reads an assigned user set, design corresponding view/query permissions. If a job creates or edits users, analyze create/manage permissions and version constraints separately. Do not assume permission to view a resource always includes permission to modify it.

Broad administrative roles can bypass corresponding fine-grained restrictions. Therefore, inspect direct assignments, groups, and composite roles before concluding a service account is constrained.

## 4. Admin API Audience and Scope Must Match the Version

An important change in Keycloak 26.8.2 is that the Admin REST API enforces an audience check. The built-in `kc-admin-api` client scope adds an audience formatted as the realm's Admin API URL, resolved from the frontend URL configuration. Tokens require both this audience and the `kc-admin-api` scope.

Custom clients and service accounts must have that client scope attached as default or optional; when optional, the scope must be requested when obtaining the token. Built-in admin clients are updated via migration mechanisms. See [Migrating to 26.8.2 – Admin REST API audience check](https://www.keycloak.org/docs/latest/upgrading/index.html).

This is a versioned requirement, not an immutable description of all older Keycloak releases. For distributions or branches with backports, check the upgrade guide for that exact release.

For example, in the `workforce` realm, the expected audience per configuration may be:

```text
https://id.example.test/admin/realms/workforce
```

Do not assume the audience is the client ID `directory-provisioner`, `realm-management`, or a custom string `admin-api`. Also do not merely add an arbitrary Hardcoded Audience and assume it is fully equivalent to the built-in scope requirement.

Operational consequences:

- After upgrading, custom clients may obtain tokens successfully yet receive `401` from the Admin API because the required scope is missing.
- Public URLs/hostnames/frontend URLs must remain consistent with architecture and related mappers.
- A cluster undergoing rolling upgrade may have token-issuing nodes and token-validating nodes in different states; verify per upgrade guide.
- Do not choose to disable the audience check as a default application fix.

Token purpose validation does not replace authorization checks. A token carrying `kc-admin-api` can still be denied an operation if the principal lacks permission.

## 5. Example: Obtaining an Access Token via Client Credentials

HTTP example, assuming the client is configured and permitted to request the scope:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: id.example.test
Authorization: Basic <base64-of-client-id-and-client-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=kc-admin-api
```

Base64 in Basic authentication is a representation encoding; it does not protect the secret without HTTPS. Client authentication methods may vary by deployment, such as signed assertions; use the exact client configuration.

Illustrative response:

```json
{
  "access_token": "<access-token>",
  "expires_in": 300,
  "token_type": "Bearer",
  "scope": "kc-admin-api"
}
```

This is not a real token; the lifetime is merely an example. Do not assume client credentials always return a refresh token. The tool can fetch a new access token with client credentials when needed, per system configuration and policy.

When handling the response:

1. Check HTTP status and ensure valid response formatting.
2. Use only `access_token` per the supported `token_type`.
3. Record expiration time to schedule the next request.
4. Keep the token within a protected server/process boundary.
5. Never print the full response to console or CI logs.

Decoding a token can assist in diagnosing issuer, audience, scope, and subject in a controlled environment. Decoding is not self-authorization nor a substitute for Admin API validation.

## 6. Token-Issuing Realm and Target Realm Are Not Always the Same

Examples in this lesson intentionally use a `workforce` service account to administer `workforce` resources. Cross-realm administration through the `master` realm has its own authorization mechanisms.

Document explicitly:

```text
Which realm issued the token?
In which realm do the principal and client reside?
Which realm is the Admin API targeting?
Where do cross-realm permissions, if any, originate?
How are audience/scope created and checked under that version's model?
```

Do not change `/admin/realms/workforce` to another realm expecting the token to automatically carry permissions at the new target. Conversely, do not force every tool to use the `master` realm if the task only requires scoped permissions in a single application realm.

When building multi-realm tools, use a configured allowlist of targets. Never take an arbitrary server URL or realm from user input and attach an admin token to requests sent to that destination.

## 7. Start with Read Requests and Use Accurate Identifiers

Example paginated user listing:

```http
GET /admin/realms/workforce/users?first=0&max=50 HTTP/1.1
Host: id.example.test
Authorization: Bearer <admin-access-token>
Accept: application/json
```

Example reading a single user:

```http
GET /admin/realms/workforce/users/{user-id} HTTP/1.1
Host: id.example.test
Authorization: Bearer <admin-access-token>
Accept: application/json
```

Example searching for a client:

```http
GET /admin/realms/workforce/clients?clientId=billing-portal HTTP/1.1
Host: id.example.test
Authorization: Bearer <admin-access-token>
Accept: application/json
```

Key distinctions:

| Value | Meaning |
|---|---|
| `{realm}` in these routes | Realm name, not realm UUID |
| `{user-id}` | Account ID, not username/email by default |
| `clientId=billing-portal` in query | Friendly client identifier for searching |
| `{client-uuid}` in client detail routes | Internal resource ID, distinct from `clientId` |

Keycloak REST documentation specifies path/query types and representations; read the exact operation rather than inferring from placeholder names in other examples.

Do not assume a query always returns exactly one result. Check filter criteria, exact/search semantics for the version, and result count before mutating by ID.

### Pagination and Visibility

Use `first`, `max`, or the pagination mechanism supported by the endpoint; do not assume one request returns all users. With FGAP, the list may already be filtered by permissions.

A multi-page scan is also not automatically a consistent snapshot if users are added or removed mid-run. Sync tools should have deduplication, reconciliation, and change-evaluation strategies rather than assuming any ID missed in one scan was deleted.

## 8. Write Examples Need Reconciliation and Duplicate Handling

Example creating a new user in a test environment once the tool has proper permissions:

```http
POST /admin/realms/workforce/users HTTP/1.1
Host: id.example.test
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "username": "sample-provisioned-user",
  "enabled": false,
  "firstName": "Sample",
  "lastName": "User",
  "email": "sample-user@example.test"
}
```

This is a payload example, not an executed request. Adjust/extend it per User Profile and realm policies. `enabled: false` is a choice for this illustrative scenario, not a substitute for the entire onboarding workflow.

A successful create may return `201 Created` and a `Location` pointing to the new user; do not assume there is always a JSON body containing the ID. Check status, headers, and representations per the version's operation.

The workflow should:

1. Define a business/idempotency key on the provisioning tool side.
2. Check existing accounts using sufficiently strict criteria.
3. Create the account if planned.
4. Store the mapping to the created user ID.
5. Read back fields owned by the service.
6. Execute subsequent role-granting/activation steps per separate workflow.

Checking first then creating does not eliminate race conditions: two workers can both see the account missing. Handle conflicts and verify whether the existing account truly belongs to the same business request.

Do not merge two users merely because they share an email, and do not overwrite an existing account to "recover" a timed-out creation job.

### Updating Representations Is Not JSON Patch

For PUT/updates, read field and endpoint semantics carefully. Objects, attributes, mapper lists, or configurations may behave differently; do not send back a full GET representation merely for convenience.

In particular, masked secret values in responses are not real secrets usable for updates. Manage only fields within the tool's responsibility, keep credential change workflows separate, and verify via readback.

## 9. Layered Error Handling Prevents Over-Permissioning or Duplicate Operations

| Outcome | Investigation/handling direction |
|---|---|
| `400` | Check payload, schema, policies, and operation semantics |
| `401` | Expired/wrong-purpose token, missing audience/scope, or rejected credentials |
| `403` | Principal lacks permission; do not resolve by defaulting to `realm-admin` |
| `404` | Check realm, internal ID, route, and visibility contract |
| `409` | State conflict or duplicate object; reconcile before deciding next step |
| `429` if returned by infra/endpoint | Respect rate limits and `Retry-After` if present |
| Timeout/`5xx` | Distinguish transient errors from operations that may already have completed on the server |

A GET request can be retried within bounds on appropriate transient errors. A POST creating users, sending emails, or rotating secrets requires greater caution: losing a response does not prove the operation did not happen.

Pseudocode:

```text
result = sendPlannedAdminOperation(operation, currentToken)

if result proves token is no longer usable:
    obtainOneNewTokenIfAppropriate()
    retryOnlyIfOperationSemanticsAllow()
else if result is permissionDenied:
    stopAndReportMissingPermission()
else if result has unknownCompletion:
    readBackTargetStateUsingStableIdentity()
    reconcileBeforeAnyRetry()
else:
    handleAccordingToEndpointContract()
```

This is design logic, not a Keycloak library. Never use infinite retry loops or escalate automatically to a higher-privileged admin account on errors.

For `204 No Content`, do not attempt to parse a JSON body. For error responses, log sanitized cause codes and correlation IDs if present.

## 10. Token Caches and HTTP Clients Must Be Scope-Bounded

A tool making many requests should not request a new token per call if the current token remains valid per policy. However, caches must be keyed to the exact issuer/realm, client, and purpose/scope; never accidentally share tokens across environments or tasks with different scopes.

Design requirements:

- Fetch a fresh token slightly before expiration with an appropriate buffer, without assuming perfect clock synchronization.
- Coordinate concurrent workers to prevent token request storms.
- When permissions/credentials change, refresh/invalidate cache per policy and verify effectiveness.
- Enforce timeouts, connection limits, response size limits, and retry caps.
- Do not automatically follow redirects to different hosts with the `Authorization` header attached.
- Call only configured servers/realms for the task.

TLS must be verified properly. Never add options disabling certificate verification to bypass environment errors instead of fixing CA/hostname trust.

In multi-tenant setups, an admin token with permissions over multiple resources especially needs a clear operation-planning layer. The calling system must verify the tenant/organization and approved target before calling the Admin API; do not turn a privileged token into an arbitrary admin proxy for a frontend.

## 11. Auditing, Secrets, and Tool Lifecycle

What should be logged:

```text
Request or job ID
Executing principal/service account
Target realm and resource ID
Operation along with managed fields (sanitized of sensitive data)
HTTP status, reconciliation outcome, and timestamp
Configuration/tool version and correlation ID
```

What must be kept out of logs/artifacts:

```text
Client secrets
Full access tokens/refresh tokens
Authorization headers
New passwords
Responses containing personal data unnecessary for investigation
```

Keycloak-side admin events and tool-side logs should support correlation, while considering potentially sensitive representation data. Service account permission changes, secret rotations, and deprovisioning permissions when a task retires must have an accountable owner.

Separate environments and credentials for development, staging, and production. Never let a base URL misconfiguration cause a test job to use production administrative tokens.

## 12. Minimum Verification Suite Before Production

The table below lists suggested verification criteria, not actual test runs in this lesson.

| Case | Expected outcome |
|---|---|
| Client obtains token without admin permissions | Admin operation denied |
| Token has permissions but lacks required version scope/audience | Denied; `401` root cause accurately identified |
| Token has right purpose but insufficient operation/resource rights | Denied by authorization |
| GET permitted resource | Returns expected representation and visibility scope |
| Switch realm or ID to out-of-scope resource | No unauthorized effect or read |
| Query returns multiple results | Tool does not arbitrarily pick wrong object to edit |
| List exceeds one page | Tool handles pagination and concurrent changes per design |
| Duplicate user creation or two workers creating simultaneously | Conflict reconciled; wrong identity not overwritten |
| POST completed but response lost | Retry causes no unintended side effects |
| `204` response | No spurious JSON parse error |
| Credential rotated or permission revoked | Tool halts/refreshes token properly; no fallback to broad admin |
| Keycloak upgraded | Schemas, token requirements, and operation permissions re-verified |

A sound Admin REST API integration keeps four links clear: what purpose the token was issued for, which permissions the principal holds, which resource the request targets, and what actual outcome occurred. Administrative tokens then serve scoped, auditable, and revocable tasks rather than becoming shared all-powerful credentials across the system.