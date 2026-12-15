# Do Not Substitute Machine-to-Machine Tokens for User Identities

## Objective and Scenario to Solve

A system using Keycloak can authenticate both users and services. However, proving a process is `report-worker` is different from proving an action was initiated by user Lan. If an API mixes the two identity types, a broadly privileged service can become a path for users to bypass authorization.

After this lesson, you will be able to:

- Distinguish the identities of a service account, a client, and a user in an API call.
- Choose between a service's own permissions and flows that preserve user context.
- Design policies preventing machine-to-machine tokens from bypassing user authentication requirements.
- Record both the executing actor and the initiator in audits without turning caller-supplied headers into authentication proof.

This lesson belongs to the Service accounts chapter of the Keycloak identity management platform; examples apply to APIs, gateways, workers, and multi-tenant systems, independent of programming language.

## 1. A Valid Token Does Not Fully Answer "Who Is Allowed to Do What?"

In the `client_credentials` flow, a client authenticates to the authorization server to obtain an access token for permissions granted to that client. This flow performs no interactive user login. Someone may have triggered the process, yet their presence does not automatically become a user identity inside the token. This is the essence of client credentials per [RFC 6749, Section 4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4).

Suppose there are three components:

| Component | Identity to Manage | Permission Example |
|---|---|---|
| User Lan | User in realm `workforce` | View reports of tenant A |
| Portal application | OIDC client `report-portal` | Participates in login flows and calls APIs per configuration |
| Report generation worker | Service account of client `report-worker` | Read approved jobs and write results |

The same API may serve all three, yet policy for each action must clarify which principal types are accepted. A `principal` is the entity authenticated by the system and used to make access decisions.

For example, the worker's token proves the worker's permissions. It does not prove Lan is logged in, completed MFA, consented to exporting data, or is permitted to view the tenant's data named in the request.

An authorization decision must combine:

```text
Allow = valid token
        AND appropriate principal type
        AND permission to perform the action
        AND permission on the specific resource and tenant
        AND business preconditions satisfied
```

No component of this expression can be replaced solely by concluding "the JWT signature is valid".

## 2. Reading Tokens Without Confusing Clients and Users

In Keycloak, a service account is attached to an OIDC client. When client authentication and service account capability are enabled, the client can obtain tokens via `client_credentials`. The service account's roles and the client's role scope mappings jointly constrain which roles enter the token; protocol mappers decide claim representation. See [Keycloak administration documentation on service accounts](https://www.keycloak.org/docs/latest/server_admin/index.html#_service_accounts).

An abbreviated illustrative payload:

```json
{
  "iss": "https://id.example.test/realms/workforce",
  "sub": "f71ad7b0-service-account-id",
  "aud": ["report-api"],
  "azp": "report-worker",
  "preferred_username": "service-account-report-worker",
  "resource_access": {
    "report-api": {
      "roles": ["report-job-execute"]
    }
  }
}
```

This is an example of an expected deployment structure, not a mandatory claim set across all setups. The payload omits time claims to focus on identity and permissions; live tokens must still have validity timestamps verified.

Interpretation in this example:

- `iss` identifies the issuing realm the API is configured to trust.
- `sub` identifies the token's subject. Here the subject is the service account, not Lan.
- `aud` must match the API receiving the token. A token intended for another API does not become valid merely because it shares a realm.
- `azp` represents the authorized client in this token context; it is not an end-user identifier.
- Role `report-job-execute` is solely an input to `report-api`'s business policy.

The interpretation rules below are application-level controls built on distinguishing principals:

1. Use the verified issuer and subject pair to look up identity; do not use email as a durable authentication key.
2. Do not classify users versus machines merely by checking whether the token has `sub`: both can have a subject.
3. Do not infer that having `azp` means it is a machine token. Tokens in user flows can also be bound to a client.
4. Do not use the `service-account-` prefix in display names as a security boundary. Names are readable metadata, not trustworthy classification policy.
5. If principal classification is needed, use an administratively controlled mapping, such as a service account directory keyed by `(issuer, subject)`. If using a custom claim, claim issuance must be restricted and protected at the issuer; callers must not choose values.

Do not assume access tokens always carry a standard claim named `grant_type` or `is_human`. APIs must have an explicit claim contract and classification mechanism.

## 3. Common Mistake: Worker Becomes an Arbitrary Proxy for Users

Consider a report download API:

```http
GET /tenants/tenant-b/reports/revenue
Authorization: Bearer <report-worker-access-token>
X-User-Id: lan
```

If the API checks only that the worker has the report-read role and then logs in the audit trail that Lan read it, the system makes two mistakes:

- The worker's permissions are used in place of Lan's resource access permissions.
- A self-asserted header is elevated into evidence of the acting user's identity.

A user in tenant A could ask the backend to download tenant B's report. The backend holds valid credentials, calls the API using broad permissions, and forwards the data back to the caller. The target API sees the service account has permission and accepts it. This is a form of **confused deputy**: a privileged component is steered into performing actions outside the initiator's authority.

```mermaid
sequenceDiagram
    actor User as Tenant A User
    participant Portal as Portal Backend
    participant KC as Keycloak
    participant API as Report API
    User->>Portal: Request tenant B report
    Portal->>KC: Authenticate report-worker via client credentials
    KC-->>Portal: Service account access token
    Portal->>API: Worker token + tenant B + self-asserted userId
    Note over API: Checks only machine role, skips user permission
    API-->>Portal: Tenant B data
    Portal-->>User: Returns data outside user's permissions
```

Using HTTPS, internal networks, or strong secrets protects other parts of the system but cannot fix that authorization flaw. The token properly authenticates the worker; business logic used the wrong identity.

Another variant is an API `/me` receiving a worker token and then reading `userId` from a query string to decide who "me" is. Under typical `/me` contracts, the subject must be derived from the authenticated user context. If the system offers an admin API to look up other users, define that administrative permission explicitly in a separate operation.

## 4. Choosing the Flow Based on Whose Action It Is

Before picking a grant or designing an endpoint, determine whose permissions the action uses.

| Scenario | Primary Authorization Principal | Appropriate Design |
|---|---|---|
| Nightly job aggregating permitted data | Service | Service account with explicitly granted data and action scope |
| Lan views her own reports in the portal | User Lan | User login flow; API checks Lan's permissions |
| Backend calls another API to fulfill Lan's request | User and intermediary service per policy | Preserve user context with an appropriate token or controlled delegation mechanism |
| Worker executes an already-approved export request | Executing worker; job-creation permission checked earlier | Trusted job bound to authorized request; worker uses its own identity |
| Support staff acting on behalf of a user | Support agent and supported user | Dedicated privileged workflow with boundaries, justification, and audit |

### 4.1. System Actions

For catalog synchronization, expiring stale data, or consuming queue jobs, a service account is the appropriate principal. Design roles describing machine actions, such as `catalog-sync` or `report-job-execute`, and restrict which tenants and resources the service may process.

There is no need to create a "robot user" to simulate real human logins. Nor should an arbitrary user be attached to audits just to make events look like interactive operations.

### 4.2. Actions Under User Permissions

When Lan actively views data, the system needs appropriate user authentication context, typically starting from an Authorization Code with PKCE flow depending on application type. The API must verify the token is meant for itself and check the subject's permissions on the requested data.

When a backend calls downstream, it may forward the access token if the token is genuinely intended for the downstream service and architecture permits; do not forward tokens to arbitrary services. When a token with a different audience or scope is needed, consider token exchange within the scope supported by the Keycloak version and configured policies.

Token exchange does not conjure a user out of machine credentials. Exchanging a service account token for a token targeting another API is not proof that Lan logged in. Exchange, delegation, and impersonation capabilities vary across features and versions; confirm semantics and granted permissions before use. See [Keycloak's token exchange documentation](https://www.keycloak.org/securing-apps/token-exchange).

### 4.3. Delegation and Impersonation Require Explicit Contracts

Delegation preserves the meaning that one actor is acting on behalf of another principal. Impersonation can cause the recipient to see the represented principal without distinguishing the actual actor in that context. These concepts are distinguished in [RFC 8693, Section 1.1](https://www.rfc-editor.org/rfc/rfc8693.html#section-1.1).

Therefore, do not treat adding `X-User-Id`, rewriting the subject name in application data, or assigning a "user" role to a service account as implementing delegation. A valid mechanism must specify at least: who may act for whom, which actions, which audience, for how long, whether consent or approval is needed, and what proof the target API verifies.

## 5. Designing APIs to Reject the Wrong Principal Type

An easily controlled model defines authentication and authorization contracts per action group:

| Operation | Accepted Principal Type | Additional Checks |
|---|---|---|
| `GET /me/reports` | User | Report owned by subject and valid tenant |
| `POST /report-jobs` | User or supported delegation flow | Permission to request export, data scope, and quotas |
| `POST /internal/report-jobs/{id}/execute` | Authorized service account | Execute permission, valid job, tenant, and job state |
| `GET /admin/users/{id}/reports` | Principal with matching admin permission | Access reason, tenant limit, privileged audit |

Separating endpoints is a design choice that improves policy readability; the `/internal` path name itself creates no protection. If a single endpoint accepts multiple principal types, policy branches must be explicit and maintain the same level of resource control.

The pseudocode below illustrates decision order, independent of framework:

```text
function getMyReports(request):
    token = verifyAccessToken(
        bearer = request.authorization,
        trustedIssuer = configuredIssuer,
        allowedAlgorithms = configuredAlgorithms,
        requiredAudience = "report-api",
        checkTimeValidity = true
    )

    identity = resolvePrincipal(token.issuer, token.subject)
    require(identity.kind == HUMAN_USER)
    require(hasPermission(identity, "report-read-self"))

    tenant = resolveAuthorizedTenant(identity, request.route.tenant)
    return repository.findReports(
        tenantId = tenant.id,
        ownerSubject = identity.subject
    )
```

`resolvePrincipal` must rely on trusted data, never constructing principals from the request body. `resolveAuthorizedTenant` verifies membership and permissions on the requested tenant. If that relationship is carried in the token, the claim must also be controlled at the issuer and align with permission-update policies.

The pseudocode is intentionally concise: a real implementation must handle errors, fetch keys from the configured issuer, manage caches, validate required claims, and define behavior when identity lookup systems are unavailable. Never fetch keys from an arbitrary URL specified by an unverified token.

When authentication fails, APIs typically return `401`. When a token authenticates but the principal is not permitted to perform the action, they typically return `403` per API contract. Avoid a "fallback" that automatically fetches a broadly privileged service account token after a user token is denied: that fallback turns an authorization denial into an access bypass.

## 6. Asynchronous Tasks: Preserve Request Origin, Never Impersonate the Initiator

Exporting a large report may run longer than Lan's access token lifetime. The solution is neither storing user tokens indefinitely nor replacing them with a machine token and claiming the worker is Lan.

A job design can work as follows:

1. The API authenticates Lan and checks permissions to create the job for the specific tenant, filters, and data type.
2. The API persists a job record in a trusted store, taking the initiator identifier from the verified context.
3. The queue carries only the job ID or integrity-protected metadata as designed.
4. The worker authenticates with its own service account, loads the job, and checks execution preconditions.
5. The API stores results bound to the job and tenant; whoever downloads results must have permissions checked at download time.

Example server-created business record:

```json
{
  "job_id": "export-2026-00128",
  "tenant_id": "tenant-a",
  "requested_by": {
    "issuer": "https://id.example.test/realms/workforce",
    "subject": "lan-user-id"
  },
  "action": "export-own-reports",
  "resource_filter": {
    "owner_subject": "lan-user-id",
    "period": "2026-10"
  },
  "authorization_policy": "report-export-v3",
  "status": "approved-for-execution"
}
```

This is an illustrative application schema, not a Keycloak token format. `requested_by` traces request origin. This field alone does not grant the worker permission to do everything that user can do.

The worker must be restricted to the approved job, protected against tenant tampering, re-filter resources, enforce job timeouts, and prevent duplicate execution side effects. Do not rely solely on an `approved-for-execution` flag that a caller could inject directly into the queue.

For permission changes occurring after a job is created, the product must pick an explicit policy:

- Re-verify current permissions before execution, suited to sensitive data or rights requiring rapid revocation.
- Or allow completing an already-approved order within bounded scope and time, if the business accepts that model.

Regardless of model, the expiration of the initial token does not dictate the entire lifecycle of a business order. Execution, revocation, and result-download policies must be defined separately; sensitive actions may require re-approval or user re-authentication.

## 7. Audits Must Separate Actor, Initiator, and Target

An event can be recorded as follows:

```json
{
  "event": "report.export.completed",
  "actor": {
    "kind": "service_account",
    "client_id": "report-worker",
    "subject": "f71ad7b0-service-account-id"
  },
  "initiator": {
    "kind": "user",
    "subject": "lan-user-id"
  },
  "tenant_id": "tenant-a",
  "job_id": "export-2026-00128",
  "policy": "report-export-v3",
  "result": "success",
  "correlation_id": "req-8c21"
}
```

`actor` is taken from the actually authenticated principal. `initiator` is taken from the linked trusted request record rather than a caller-supplied header. For pure system batches, there may be no initiator; do not fabricate a dummy user identity to satisfy a mandatory field.

Similarly, `target_user_id` in an admin request is the affected object, not the actor. An administrator changing Lan's account state does not mean Lan performed that change herself.

Record identifiers, decision outcomes, tenant, and correlation IDs sufficient for investigation; never log full bearer tokens or client secrets. If a gateway passes user context to a backend, there must be gateway authentication and context integrity protection; merely stripping headers from the Internet and re-inserting them does not replace a full trust model.

## 8. Enforcing Boundaries in Keycloak Configuration and Operations

The choices below form a design pattern for the reporting system under consideration:

- Separate clients serving user logins from clients meant for workers when responsibilities, credentials, and lifecycles differ.
- Assign the service account job-execution roles; never assign realm admin roles just to work around permission errors.
- Limit role scopes, audiences, and per-service permissions; inspect live tokens after modifying mappers or composite roles.
- Keep worker credentials in a controlled execution environment with rotation; never place client secrets in browsers or apps unable to protect secrets.
- Do not treat MFA used when administering client configuration as proof of MFA for the client's subsequent `client_credentials` calls.
- In multi-tenancy, explicitly define which tenants a worker serves and which data source proves that authority. A client shared across multiple tenants requires resource checks on every job and query.
- Define behavior when a principal cannot be classified or tenant membership cannot be resolved. Never default to allow merely because the request came from an internal network.

Keycloak manages token issuance and configured roles. The business API remains responsible for interpreting permissions over reports, owners, tenants, and job states. Adding a role with the same name as a user role does not turn a service account into a user.

## 9. Scenarios to Verify During Deployment

This table lists design verification criteria; the scenarios have not been executed against a live system within the scope of this lesson.

| Scenario | Expected Outcome |
|---|---|
| Worker token with valid signature and audience calls `/me/reports` | Rejected if the endpoint is restricted to users |
| Worker token calls execute endpoint with valid in-scope job | Processed under worker identity; audit keeps initiator from job |
| Worker token accompanied by `X-User-Id: admin` | Header grants no extra permission and does not alter actor |
| Tenant A user token requests tenant B report | Rejected even if token is unexpired |
| Valid token intended for another API | Rejected during audience check |
| Worker alters `tenant_id` or filter after job approval | Rejected by job integrity and scope controls |
| Client unexpectedly assigned extra broad role | Policy still blocks wrong principal type; permission config must be detected and fixed |
| No user principal when action requires re-authentication | Machine token cannot bypass user authentication check |
| User permissions revoked after job creation | Handled per published re-check policy or approved-order bounds |

The sign of a sound design is that every action has a consistent answer: which principal is executing, whose permissions are used, which data it is restricted to, and which trusted source proves it in the audit trail. Machine-to-machine tokens protect service identities; when an action requires user identity or user permissions, the system must preserve and verify user context via mechanisms built for that purpose.
