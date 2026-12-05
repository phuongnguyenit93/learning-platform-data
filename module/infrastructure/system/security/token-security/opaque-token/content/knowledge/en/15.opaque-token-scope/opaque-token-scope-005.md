# Operation-Level Scopes

## 1. What problem do operation-level scopes solve?

An access token should not grant permission to “use every feature of an API” just because a Client has logged in or received a token from the Authorization Server (AS). In OAuth 2.0, **scope** is a way to express **authorization range**. When designing **operation-level scopes**, scopes are named according to **the actions a Client is permitted to perform** on an API, for example:

- `tasks:read` — requests permission to read tasks.
- `tasks:create` — requests permission to create tasks.
- `tasks:update` — requests permission to edit tasks.
- `tasks:delete` — requests permission to delete tasks.
- `tasks:export` — requests permission to export task data.

**These are application-defined scope names**, not a standard list that OAuth 2.0 forces every provider to use.

For example, a user grants permission to a reporting application that only reads tasks. The AS issues an **opaque access token** whose actually granted scope is `tasks:read` and whose audience is `https://tasks-api.example.com`. The Resource Server (RS) receives the token and verifies it via **token introspection**. Even when the AS returns `active=true`, the RS must reject a `DELETE /tasks/42` request because the delete operation requires `tasks:delete`. Conversely, a read request with the right scope must still check permissions regarding which project **task number 42** belongs to.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, operation-level scopes connect the pieces: AS granting permissions, RS verifying opaque tokens via introspection, matching scope to operation, checking audience and data permissions, bounding lifetime/revocation, safe caching, and handling errors when the AS is unavailable.

> **Principle:** Scope answers **which type of action the Client is authorized to perform on the target resource**. Scope does not replace audience, does not by itself prove the subject owns a record, and has no effect if the API does not enforce the corresponding check.

## 2. Distinguishing scope, audience, role, and object-level permissions

| Component | Answers the question | Example |
|---|---|---|
| **Audience (`aud`)** | Which **API/resource** was the token issued for? | `https://tasks-api.example.com`. |
| **Scope (`scope`)** | Which **operation scope** was the token granted? | `tasks:read tasks:update`. |
| **Subject (`sub`) / Client (`client_id`)** | Which subject and OAuth Client are involved? | `user-42`, `tasks-web`. |
| **Role / permission** | What are the business roles and permissions of the user/service? | Project member, administrator of a workspace. |
| **Ownership / tenant / object policy** | Is operating on **this specific record** allowed? | Only update tasks belonging to permitted projects. |
| **Lifetime / revocation** | Is the token still accepted? | `exp` has not passed, `active=true`. |

A token with `scope=tasks:read` but `aud=https://billing-api.example.com` **cannot be used** at Tasks API. A token with the right audience and scope `tasks:update`, where the user does not belong to the task's project, **cannot** edit that task.

**Do not equate scope with role.** `project-admin` may be an application role, whereas `tasks:delete` is an AS scope for a Client. A Client granted the delete scope also does not mean every user of that Client can delete every task. Object policies live at the RS or a trusted Policy Decision Point.

### 2.1. Why is it called “operation-level”?

This naming targets **stable action categories** of the API, rather than creating a different scope per record:

```text
Hành động:  tasks:read
Đối tượng:  task-42
Điều kiện:  subject là thành viên dự án sở hữu task-42

Điều kiện cấp phép = token hợp lệ
                AND đúng audience
                AND có scope tasks:read
                AND subject có quyền đọc task-42
```

A design like `tasks:read:42` for each task ID can cause the number of scopes to grow very large, making tokens and policies hard to manage and permissions quickly stale. Permissions by ID, project, organization, or tenant should usually be checked in **RS policy**, unless a dedicated fine-grained authorization model is explicitly designed.

## 3. From business action to scope name

Before naming scopes, inventory **what each action actually reads or modifies**, rather than relying solely on HTTP methods.

Examples from a task application:

| Business action | Suggested scope | Relative risk level | Additional permission conditions |
|---|---|---|---|
| List/view tasks | `tasks:read` | Lower than edit/delete, yet can still expose data. | Member of project/tenant. |
| Create task | `tasks:create` | Has data-write impact. | Permitted to create in target project. |
| Update title/deadline | `tasks:update` | Changes resource state. | Permission to edit specific task. |
| Delete task | `tasks:delete` | Destructive/hard to recover. | Deletion policy, role, and audit. |
| Assign owner | `tasks:assign` | May affect permissions and workflow. | Permitted to assign to that person/project. |
| Change status to “approved” | `tasks:approve` | Workflow-sensitive. | Approval policy, separation of duties. |
| Export task list | `tasks:export` | Can expose large data volumes. | Data limits, export approval if needed. |
| Configure project permissions | `projects:manage-access` | High privilege. | Admin rights, auditing, and additional authentication. |

The exact names are a **contract agreed upon by the AS and RS teams**, with no single template for all systems. The goal is for scopes to express permission types so the API team enforces consistently and the Client team requests following **least privilege**.

### 3.1. Granularity: two scopes or five scopes?

A simple API might start with:

```text
tasks:read
tasks:write
```

This is easy to operate, but `tasks:write` may cover creating, editing, deleting, and approving. If those actions carry very different risks, separating `tasks:create`, `tasks:update`, `tasks:delete`, and `tasks:approve` reduces over-privileging.

Choose the granularity based on these criteria:

1. **Do Clients need to perform only a subset of actions?** If a reporting Client only reads, `tasks:read` is a useful boundary.
2. **Are there sensitive operations worth isolating?** Bulk delete, data export, and permission changes should usually be separated.
3. **Do scopes stay stable across API changes?** Scopes tightly coupled to temporary endpoint names force Clients to re-request permissions after every refactor.
4. **Can users understand consent?** A list of hundreds of fine-grained scopes makes consent hard to understand.
5. **Is it testable and auditable?** Every new scope brings policy, documentation, telemetry, tests, and migration lifecycle costs.

There is no universal standard number of scopes. Too few scopes create **overly broad permissions**; too many scopes easily cause **management complexity and misconfiguration**.

## 4. Design scopes by action, not just by HTTP verb

The HTTP verb is a good starting signal for mapping, but it is not sufficient proof of the business action.

| HTTP request | Actual action | Scope that may be needed |
|---|---|---|
| `GET /v1/tasks` | View task list | `tasks:read`. |
| `GET /v1/tasks/{id}` | View one task | `tasks:read`. |
| `POST /v1/tasks` | Create task | `tasks:create`. |
| `PATCH /v1/tasks/{id}` | Edit task attributes | `tasks:update`. |
| `DELETE /v1/tasks/{id}` | Delete task | `tasks:delete`. |
| `POST /v1/tasks/{id}/approve` | Approve | `tasks:approve`. |
| `POST /v1/tasks/export` | Initiate data export | `tasks:export`. |
| `GET /v1/exports/{id}/download` | Download export file | `tasks:export`, plus related data permissions. |
| `POST /v1/projects/{id}/members` | Grant project access | `projects:manage-access`. |

**POST does not always mean create**, because endpoints use POST for searching, approving, exporting, running jobs, or executing workflows. **GET is not inherently low-risk**: a GET can read personal data, financial data, or thousands of records.

It is best for each route to define an **operation ID/business action** and enforce scope policy via tested middleware or controllers, rather than inferring permissions arbitrarily from the HTTP method.

### 4.1. HEAD, OPTIONS, and supporting endpoints

- `HEAD` is usually a metadata-only variant of `GET`; if it reveals existence or sensitive data sizes, it needs an appropriate policy, not default open access.
- `OPTIONS` for CORS/preflight can be handled separately so browsers work, but **CORS does not replace authorization** for the actual request.
- Health checks and internal metrics should have their own protection mechanisms (network boundary/service authentication), rather than skipping security checks just because an endpoint is “non-CRUD”.
- Download endpoints may read data generated by an export job; check download permissions and job ownership, rather than assuming “anyone with the URL can download”.

## 5. How does the AS decide granted operation-level scopes?

In OAuth 2.0, **the Client requests scopes**; **the AS decides which scopes are actually granted**. The RS must use AS-verified metadata, **never trusting scope strings sent arbitrarily by the Client** in custom headers.

A decision model:

```mermaid
flowchart TD
    A[Client yêu cầu scope cho API] --> B[AS xác thực hoặc nhận diện Client]
    B --> C{Scope có trong registry?}
    C -->|Không| X[Từ chối / invalid_scope]
    C -->|Có| D{Client + grant được phép yêu cầu?}
    D -->|Không| X
    D -->|Có| E{Audience/resource được phê duyệt?}
    E -->|Không| X
    E -->|Có| F[Kiểm user/service, tenant, consent, risk]
    F --> G{Điều kiện cấp quyền đạt?}
    G -->|Không| X
    G -->|Có| H[Chốt granted scope và lifetime]
    H --> I[Phát access token gắn metadata]
    I --> J[RS xác minh rồi so với operation policy]
```

For example, Client `tasks-web` requests `tasks:read tasks:delete` but the account is only authorized to read. By policy, the AS can:

- Reject the request for asking for an unpermitted scope, e.g., an `invalid_scope` error where appropriate; or
- Grant only `tasks:read` if the product/flow supports **subset issuance**, while announcing the **granted scope** to the Client per protocol.

**Do not silently grant `tasks:delete`** just because the user logged in or the Client knows a client secret.

### 5.1. Registering scopes with Clients and resources

An internal governance catalog may contain:

```yaml
# Chỉ minh họa policy/registry nội bộ, không phải định dạng chuẩn RFC.
scopeRegistry:
  tasks:read:
    audience: https://tasks-api.example.com
    description: Read tasks visible to authorized subject
    risk: normal
  tasks:update:
    audience: https://tasks-api.example.com
    description: Update tasks subject may edit
    risk: elevated
  tasks:delete:
    audience: https://tasks-api.example.com
    description: Delete tasks subject may remove
    risk: privileged

clients:
  tasks-web:
    grantTypes: [authorization_code, refresh_token]
    allowedScopes: [tasks:read, tasks:update]
  report-worker:
    grantTypes: [client_credentials]
    allowedScopes: [tasks:read]
```

In this example configuration, `tasks-web` cannot request `tasks:delete` even though a delete endpoint exists. `report-worker` can only request the read scope using Client Credentials. YAML property names are design-dependent.

### 5.2. Consent and operation-level permissions

Consent descriptions should clearly convey consequences:

| Scope | Description shown to the user |
|---|---|
| `tasks:read` | “View tasks you have permission to access.” |
| `tasks:update` | “Modify tasks in projects you are permitted to edit.” |
| `tasks:delete` | “Delete tasks per granted permissions.” |
| `tasks:export` | “Download task data that you have permission to export.” |

The AS checks consent where the grant type requires it; do not assume **every** grant involves a user to display a consent screen. With Client Credentials, permissions belong to the Client/service and are determined by Client registration/AS policy.

## 6. Issuing opaque access tokens with granted scopes

An opaque access token can be a reference token: the AS generates an unpredictable secret string and binds it to server-side metadata. Logical example, not a mandatory schema:

```text
token_digest:   HMAC hoặc digest bảo vệ của chuỗi token
client_id:      tasks-web
subject:        user-42
audience:       https://tasks-api.example.com
granted_scopes: { tasks:read, tasks:update }
issued_at:      thời điểm UTC
expires_at:     thời điểm UTC
revoked_at:     null
grant_id:       grant-17
```

**Scopes must not be inferred from the opaque string format.** The Client cannot change scopes by modifying token characters. To add `tasks:delete`, the Client must go through an appropriate authorization decision by the AS.

### 6.1. Token response and granted scope

Example where the Client exchanges a PKCE-verified authorization code for a token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_R8b_demo",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read tasks:update"
}
```

`expires_in` is the lifetime **in seconds**. Under RFC 6749, when the AS grants scopes different from what the Client requested, the AS must return `scope` so the Client knows the actually granted range. The Client must not infer “the request asked for delete so the token has delete” if the response does not prove it.

### 6.2. Scope when refreshing tokens

If the AS issues a refresh token, the Client can obtain a new access token within the grant's boundaries. **Refreshing does not allow expanding scopes beyond the original authorization grant**. If `tasks:delete` needs to be added, an appropriate authorization/permission flow with the AS, consent, and risk policy must be performed; do not merely modify the `scope` parameter in the refresh request.

A new token can have lifetime, audience, and granted scopes per current policy. The old token is not automatically “scope-upgraded” just because the Client received a new token.

## 7. How does the Resource Server verify an opaque token's scope?

The RS receives the token in the Bearer header:

```http
PATCH /v1/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_R8b_demo
Content-Type: application/json

{
  "title": "Cập nhật kế hoạch"
}
```

The RS introspects the token via a trusted AS endpoint, using RS credentials:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_R8b_demo&token_type_hint=access_token
```

Example response under **RFC 7662**:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read tasks:update",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

The RS must verify:

1. The response comes from the **configured** introspection endpoint, over TLS, with an authenticated/authorized RS.
2. `active` has type Boolean and equals `true`.
3. Issuer and **audience** match the Tasks API contract.
4. Token has not expired, has an accepted type/profile, and satisfies sender constraints if applicable.
5. Granted scopes contain the **exact** `tasks:update` needed for `PATCH /v1/tasks/42`.
6. `user-42` is permitted to edit **task 42** per project/tenant/ownership policy.

Only when **all conditions** pass does the RS allow modifying data.

### 7.1. `active=true` is not operation permission

```json
{
  "active": true,
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com"
}
```

If a task-modification request requires `tasks:update`, the introspection result above **lacks sufficient permission**, even though the token is active. The system must return an insufficient-permission error instead of checking `active` and allowing access.

Under RFC 7662, the **`active` field is required**, while `scope`, `aud`, `exp`, and many other metadata fields are **optional**. However, if the RS requires them to protect the API, the integration contract must treat them as **mandatory for the RS**. Missing `scope` must never be interpreted as “all scopes”.

### 7.2. Do not trust scopes from the Client

Values such as `X-Scope: tasks:delete`, `requested_scope=tasks:delete`, or a `permissions` object in a JSON body **have no authorization value** if sent by the Client. Scopes for verification must come from the AS via introspection, or from claims of a JWT whose signature/profile has been verified and trusted.

## 8. Building an operation → scope mapping at the API

A **route/operation registry** should be the authoritative source for protecting the API. A YAML sample illustrating the concept, not a mandatory format:

```yaml
# Policy do Resource Server quản lý, không phải YAML OAuth chuẩn
resourceServer:
  issuer: https://auth.example.com
  expectedAudience: https://tasks-api.example.com
  operations:
    listTasks:
      method: GET
      path: /v1/tasks
      requireAllScopes: [tasks:read]
    createTask:
      method: POST
      path: /v1/tasks
      requireAllScopes: [tasks:create]
    editTask:
      method: PATCH
      path: /v1/tasks/{id}
      requireAllScopes: [tasks:update]
      objectPolicy: canEditTask
    deleteTask:
      method: DELETE
      path: /v1/tasks/{id}
      requireAllScopes: [tasks:delete]
      objectPolicy: canDeleteTask
    approveTask:
      method: POST
      path: /v1/tasks/{id}/approve
      requireAllScopes: [tasks:approve]
      objectPolicy: canApproveTask
```

Constraints in `objectPolicy` only describe additional checks; the implementation must resolve the task and enforce permissions from a trusted data source.

### 8.1. Protecting the default path

Do not forget that a new endpoint may be deployed **without a registered scope**. If middleware defaults to “no required scope = public”, sensitive endpoints will be exposed.

**Recommendation:** default **deny** for protected routes missing a mapping; allow public endpoints only with an explicit, reviewed declaration. Test coverage should fail if a new controller lacks a policy.

### 8.2. Mapping by business operation rather than URL regex

Paths may have `{id}` variables; use the routing framework to resolve registered operations. Do not manually check raw strings like `path.startsWith("/v1/tasks")` because similar paths, API versions, or special routes can be mishandled.

GraphQL/RPC systems must also resolve operations by **the resolver/method/field actually accessed**, not just a single generic URL.

## 9. Exact scope checking: sets, not substrings

Under RFC 6749, `scope` is typically a string of values **separated by spaces**. The RS needs to parse per contract and check **exact elements**.

```text
introspection.scope = "tasks:read tasks:update"

granted = { "tasks:read", "tasks:update" }

require("tasks:read")   => true
require("tasks:update") => true
require("tasks:delete") => false
```

Dangerous mistake:

```javascript
// KHÔNG dùng cho authorization:
const allowed = scopeString.includes("tasks:read");
```

Because `tasks:read-all`, `other:tasks:read`, or malformed strings can match accidentally. Do not infer scopes by letter case or prefix if the contract does not define them that way.

### 9.1. Element matching is not equivalent to role checking

An API may stipulate that `tasks:write` implies `tasks:update`, but that is an **internal policy relationship that must be declared explicitly**, not an automatic OAuth 2.0 rule.

For example, if an organization decides:

```text
tasks:write -> cho phép tasks:create + tasks:update
tasks:delete -> chỉ cho phép xóa, không mặc định có quyền read
```

The RS must encode this relationship in a **controlled policy**, tested and audited. Another option is for the AS to grant all the actual needed scopes so the RS only performs direct matching. What matters is avoiding each microservice inferring different permission relationships.

## 10. When an operation needs multiple scopes: ALL or ANY?

An operation may require multiple types of permissions. Distinguish **all required scopes** from **one of the allowed scopes**.

### 10.1. Require ALL

For example, exporting data containing sensitive information must have both **read** and **export** permissions:

```text
operation: exportTasks
requiredAll = { tasks:read, tasks:export }

tokenScope = { tasks:read, tasks:export } -> ĐỦ
tokenScope = { tasks:export }             -> THIẾU
tokenScope = { tasks:read }               -> THIẾU
```

The policy must explicitly state that condition. If `tasks:export` alone is sufficient by contract, that is also a valid choice; **there is no universal rule** that export always needs two scopes. The example only shows how to check combined conditions.

### 10.2. Require ANY

An operation may support **two alternative permissions** by policy:

```text
operation: readSharedReport
requiredAny = { reports:read, reports:read-shared }

tokenScope = { reports:read }         -> ĐỦ
tokenScope = { reports:read-shared }  -> ĐỦ
tokenScope = { tasks:read }           -> THIẾU
```

Be careful: misusing `ANY` turns a privileged operation into needing only a weak permission. When policies are complex, it is better to express them as clear Boolean expressions:

```text
allow = has("tasks:read")
    AND (has("tasks:export") OR has("reports:admin"))
    AND businessPolicy.canExport(request.subject, request.project)
```

**This is an internal policy example**, not an expression from the OAuth specification.

### 10.3. “Super-privilege” scopes

An `admin:all` scope that bypasses every scope can be convenient, yet usually increases risk. If an admin scope truly exists, restrict which Clients may request it, enforce strong authentication, separate audiences when appropriate, short TTLs, auditing, and business permission checks. Never design `scope="*"` meaning allow everything unless an extraordinarily strict, approved policy is in place.

## 11. One endpoint performing multiple operations

There are cases where an endpoint does not map 1:1 to a single action. For example:

```http
POST /v1/tasks/bulk HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_demo
Content-Type: application/json

{
  "operations": [
    {"action": "update", "taskId": "t1", "title": "New title"},
    {"action": "delete", "taskId": "t2"}
  ]
}
```

If the RS only checks scope for **POST /bulk** without checking each element, a Client can hide a delete request inside an endpoint that looks update-only.

### 11.1. How to determine permissions for bulk operations

1. Parse and **validate the schema** of the entire operations list.
2. Map each supported action to its required scope: `update → tasks:update`, `delete → tasks:delete`.
3. For each object, check owner/project/tenant permissions and business state conditions.
4. Choose transaction semantics: **atomic** (one unauthorized element → reject the entire batch) or **partial results** (each item gets an individual decision and result) per the API contract.
5. Do not execute any changes before having a clear authorization strategy, avoiding unexpected partial writes.

```text
requiredForBatch = union(requiredScopesForEachOperation)

if not tokenHasAll(requiredForBatch):
    reject entire atomic batch
else:
    for each item:
        check resource-level permission
    commit only if all items are authorized and valid
```

For partial results, define the response format, test per-item errors, and avoid leaking information about resources the user is not authorized for. Never reply “full success” when an item was blocked.

### 11.2. Import and export are separate operations

Import can create/modify many records; export can read all data across a tenant. Therefore consider `tasks:import` and `tasks:export` scopes and add volume limits, data type filters, object-level permission checks, and auditing. A request reading a list of 10 tasks does not inherently carry the same risk as exporting 100,000 tasks.

## 12. GraphQL, RPC, and async jobs: operation-level scopes are independent of REST

### 12.1. GraphQL

GraphQL can use a single `POST /graphql` endpoint containing multiple fields and mutations:

```graphql
mutation {
  updateTask(id: "t1", title: "Done") { id }
  deleteTask(id: "t2") { success }
}
```

If the RS only checks a single generic scope on the HTTP `POST /graphql` route, a Client can bypass policy if internal resolvers do not check the specific action. **Resolver/field or operation authorization** with the corresponding scope is required, plus object/tenant permission checks.

For example:

```text
Mutation.updateTask -> tasks:update + canEditTask
Mutation.deleteTask -> tasks:delete + canDeleteTask
Query.tasks         -> tasks:read + visibleTaskFilter
```

Do not check only the Client-supplied operation name; that name is arbitrary. You must check the fields/resolvers actually executed, including aliases and nested operations.

### 12.2. gRPC/RPC

With RPC, an `ApproveTask` method requires `tasks:approve` even without a REST-like HTTP verb. Policies can be configured per **service + method** and enforced by middleware before invoking the handler.

### 12.3. Background jobs

An API `POST /exports` may only create a job, while a worker runs later to read data. Clarify:

- Is the user/Client permitted to **initiate** the job?
- **At what point in time** does the job carry the user's permissions? Must they be re-checked before fetching data?
- Does the worker use **the service's own token/credentials** or an exchanged token acting on the user's behalf?
- If the scope/grant is revoked while the job is queued, how is it handled?
- Does the result download link verify owner/tenant, TTL, and scope or an equivalent authorization mechanism?

Do not put a user's raw bearer token into a queue for a worker to use hours later while bypassing expiration/revocation. Service-to-service designs need clear credentials and delegation.

## 13. Operation-level scopes and field-level authorization

Even a single `PATCH /tasks/{id}` endpoint can modify fields with different risk levels:

```json
{
  "title": "Sửa tiêu đề",
  "owner_id": "other-user",
  "status": "approved"
}
```

A `tasks:update` scope may allow editing `title`, whereas changing `owner_id` requires `tasks:assign` and changing `status` to approved requires `tasks:approve`.

**Do not rely solely on endpoint scope to protect sensitive fields.** You need:

- An allowlist of updatable fields by action and permission.
- Rejecting or explicitly ignoring out-of-policy fields with clear explanation; **avoid mass assignment**.
- Verifying object/tenant permissions and state transitions.
- Using appropriate transactional checks to avoid TOCTOU when permissions/state change between check and commit.
- Appropriate auditing for sensitive operations, without logging token secrets.

Example policy:

```text
PATCH /v1/tasks/{id}
  change title, due_date -> require tasks:update
  change owner           -> require tasks:assign
  set status=approved    -> require tasks:approve
  any change             -> require canModifyThisTask
```

A request containing **multiple change groups** must satisfy all required conditions, or be rejected per policy. This is how operation-level scopes support truly secure API design instead of protecting only the outermost route.

## 14. Pseudocode for checking scopes at the Resource Server

An RS should normalize verified metadata into a **security context**, then evaluate route and resource policies.

```text
function verifyOpaqueToken(token, trustedAsContract):
    result = introspectWithRsAuthentication(token, trustedAsContract)

    if result is timeout / TLS_error / HTTP_5xx:
        return INDETERMINATE   // Fail closed, lỗi hạ tầng

    if response is not valid JSON or active is not Boolean:
        return INDETERMINATE   // Hợp đồng response lỗi

    if response.active != true:
        return REJECTED

    if issuer/audience/type/time do not meet RS policy:
        return REJECTED

    return VERIFIED {
        scopes = parseExactScopeSet(response.scope)
        subject = response.sub
        clientId = response.client_id
        audience = response.aud
        expiresAt = response.exp
    }


function authorizeOperation(request, policy):
    token = extractSingleBearerToken(request)

    outcome = verifyOpaqueToken(token, policy.asContract)

    if outcome is REJECTED:
        return 401
    if outcome is INDETERMINATE:
        return 503  // Lỗi dịch vụ phù hợp, không cho request đi qua

    context = outcome.verifiedContext
    operation = resolveTrustedOperationFromRouter(request)

    if operation is undefined or policy missing:
        return DENY_BY_DEFAULT

    required = policy.requiredScopesFor(operation, request.validatedPayload)

    if not satisfiesAllAndAnyRules(context.scopes, required):
        return 403  // insufficient_scope

    if not policy.canAccessObject(context, request.resource):
        return 403_OR_404_ACCORDING_TO_DISCLOSURE_POLICY

    return EXECUTE_AUTHORIZED_OPERATION
```

This is **pseudocode**, not a replacement for an OAuth library. For introspection caching, `verifyOpaqueToken` may retrieve verified, unexpired metadata from local cache, yet must still check audience/scope against **the current route** and current object permissions. When metadata required by the RS contract is missing, reject the request.

### 14.1. Checking scopes with logical operators

```text
function hasAll(granted, requiredAll):
    return every scope in requiredAll is a member of granted

function hasAny(granted, requiredAny):
    return requiredAny is empty
        or at least one scope in requiredAny is a member of granted

function isAuthorizedByScope(granted, policy):
    return hasAll(granted, policy.requiredAll)
       and hasAny(granted, policy.requiredAny)
```

In the example, an empty `requiredAny` set means **there is no ANY constraint**, not that the whole operation is wide open. Scope is only one condition in the policy and must be fully declared for the route.

## 15. Semantically accurate HTTP status codes and error messages

Token validation results and request authorization results do not always map to the same error.

| Situation | Conclusion | Common HTTP response |
|---|---|---|
| No access token | Missing authentication for protected API. | `401 Unauthorized`, Bearer challenge. |
| Token inactive/expired/wrong audience | RS does not accept token. | `401`, possibly `invalid_token`. |
| Token active and valid audience, but **missing operation scope** | Token is valid, lacks action permission. | `403 Forbidden`, possibly `insufficient_scope`. |
| Token has sufficient scope, but lacks record permission | Business permission not met. | `403` or `404` per policy to avoid revealing resource existence. |
| AS introspection timeout, no valid cache | Cannot verify token due to infrastructure error. | Fail closed, service error such as `503` when appropriate. |
| Sufficient scope, valid object policy | Request permitted. | `2xx` or operation's success code. |

Under **RFC 6750**, an `insufficient_scope` error can be accompanied by `WWW-Authenticate`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:delete"
Cache-Control: no-store
```

This example is for an endpoint requiring `tasks:delete`. Disclosing scope names in headers must follow the API's disclosure policy. Never have messages say “add the scope to the request header yourself”; the Client must request permissions through the AS.

When introspection returns a 5xx error, **do not return `401 invalid_token`** as if the token were revoked; doing so triggers pointless Client refreshes/logins and masks an AS outage.

## 16. Is scope different with JWT access tokens?

With a **JWT access token** following an appropriate profile such as RFC 9068, scopes can be a claim inside the token. The RS must **verify signature, issuer, audience, lifetime, and token type/profile** before using the scopes.

| Aspect | Opaque access token | JWT access token |
|---|---|---|
| Trusted source of scope | Introspection response from authenticated/authorized AS or valid cache. | Claims inside JWT **whose signature and profile have been verified**. |
| Checking route scope | Parse and exact-match scope set. | Same logic, after normalizing trusted claims. |
| Early revocation | AS can return `active=false` on fresh introspection, though caches add delay. | Offline JWT remains valid until `exp` unless an additional state mechanism exists. |
| Latency | Introspection incurs a round trip on cache miss. | JWT verification can run locally. |
| Wrong audience | RS must reject. | RS must also reject. |
| Object/tenant permissions | RS must still check. | RS must still check. |

**Being able to read scopes from a JWT string does not mean those scopes are trustworthy** if the signature and claims have not been verified. Do not accept an **ID token** at the RS just because it contains `sub`/`email` and is formatted as a JWT.

During an opaque ↔ JWT transition, normalize both into the same granted-scope set and apply **a shared operation policy**, avoiding a situation where the opaque branch checks scopes while the JWT branch accidentally skips them.

## 17. Scope revocation, permission changes, and caching

A token may carry `tasks:delete` when a user just lost delete permission or the AS revoked the grant. How the RS learns of changes depends on the verification mechanism:

- **Opaque:** AS can update state and subsequent introspection returns `active=false` or policy-restricted metadata; positive RS caches may hold old data for a while.
- **Offline JWT:** claims are signed at issuance time; AS policy edits do not alter old tokens. Short lifetimes or additional state mechanisms are needed for early revocation.
- **Object permissions:** can be checked dynamically by the RS per request, though if permission results are also cached, data age and SLOs must be accounted for.

### 17.1. Cache TTL and expiration

Example with introspection metadata having `exp`:

```text
positive_cache_ttl = max(
    0,
    min(policy_max_ttl, exp - now - clock_safety_margin)
)
```

Do not cache `active=true` past token expiration. If `exp` is absent as allowed by contract, the RS must have its own short, bounded TTL. Never cache a scope forever just because the AS once granted it.

**Revocation delay example:** RS caches `tasks:delete` for 30 seconds at 10:00:00; AS revokes at 10:00:05. Without an invalidation event or fresh status check, the RS may accept stale metadata until about 10:00:30. If business requirements demand revocation within 5 seconds, this configuration fails to meet them.

### 17.2. Cache metadata, not blanket permissions

Do not use a `token → canDoEverything=true` cache. Caches must be partitioned by AS/issuer, tenant, introspection-client visibility, and a secure token digest; on **every request**, verify expected audience, the operation's required scope, and object permissions.

### 17.3. Changing scope policy at the RS

If changing a route from `tasks:update` to `tasks:approve`, test active Clients, still-live tokens, and rollout capability. A new policy should not default to allowing a broader old scope just to avoid 403 errors. When migration is needed:

1. Identify the new operation and new scope, owner, and risk level.
2. Update AS registry/Client registration/consent as appropriate.
3. Roll out RS mapping updates in phases, with error metrics and canarying.
4. Account for old token lifetimes, refresh tokens, introspection caches, and revocability.
5. Remove the old scope once supported dependencies are gone, rather than leaving a permanent backdoor.

### 17.4. AS introspection failures

If the AS times out and the cache is expired, the RS **fails closed**. Do not downgrade policy to “just check that the token starts with opq_” or allow read endpoints by default. Improve availability via AS redundancy, timeouts/rate limiting, connection pooling, controlled caching, and monitoring—**not** by bypassing authorization.

## 18. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| One `all` scope for every operation | A single leaked Client token has massive privileges. | Split permissions by action and risk level. |
| Relying entirely on HTTP method | POST approve/export are undistinguished; GET can leak data. | Map specific business operations. |
| Using `includes` to match scopes | Similar-looking scopes are misread as matching. | Parse scope set and exact-match. |
| Assuming `tasks:write` implies all permissions | May unexpectedly grant delete, approve, or export. | Explicitly declare scope relationships and test. |
| Checking only `active=true` | Active token lacking scope or wrong audience slips through. | Check issuer, audience, lifetime, scope, object policy. |
| New routes public by default | Unmapped endpoints are exposed. | Deny-by-default and CI policy coverage tests. |
| Batch only checks outer endpoint scope | Payload contains unauthorized delete action. | Parse/authorize each action in the batch. |
| GraphQL only checks `POST /graphql` | Sensitive resolvers go unprotected. | Scope per field/mutation/resolver. |
| Updating sensitive fields via generic edit scope | Mass assignment, unauthorized owner/approve changes. | Field-level/action-level policy. |
| Returning `403` when AS fails | Masks verification errors; confuses Clients. | Distinguish indeterminate vs. deny; fail closed. |
| Caching `allowed` across all objects | Data leakage across tasks or tenants. | Cache context-scoped metadata; check objects per request. |
| Valid scope but wrong audience | Token from another API accepted. | Require expected audience matching the RS. |
| Letting refresh self-elevate scopes | Escalation outside consent/grant. | AS bounds refresh to original grant. |
| Confusing Client Credentials with user grants | Grants user permissions to a service. | Service policy by client/grant, check subject properly. |

## 19. Operation-level scope test matrix

A useful test suite must cover both **AS scope issuance** and **RS enforcement**, including cases where the token is valid yet the request lacks permission.

| Scenario | Token/request | Expectation |
|---|---|---|
| Permitted read | `tasks:read`, valid audience, reading authorized task. | `2xx`. |
| Create lacking permission | Only `tasks:read`, `POST /tasks` needs `tasks:create`. | `403 insufficient_scope`. |
| Update lacking permission | Only `tasks:create`, `PATCH /tasks/42`. | `403`. |
| Permitted delete | Has `tasks:delete`, valid audience, has object delete permission. | Action per policy. |
| Delete wrong object permission | Has `tasks:delete` but task belongs to another tenant. | Data/object denial. |
| Approve without scope | Has `tasks:update` but `approveTask` needs `tasks:approve`. | `403`. |
| Export lacking permission | Has `tasks:read` but export policy also needs `tasks:export`. | `403`. |
| ALL-of | Token has only one of two required scopes. | Deny. |
| ANY-of | Token has one valid scope in the alternative group. | Passes scope check, still checks object. |
| Substring | Token `tasks:read-all`, requires `tasks:read`. | Does not auto-match. |
| Unknown scope | Client requests `tasks:superadmin`. | AS rejects or does not grant; must not grant against policy. |
| Unregistered scope | Client only allowed `tasks:read` but asks for `tasks:delete`. | AS does not grant `tasks:delete`. |
| Subset grant | Asks for read+update, AS grants only read. | Token response reflects actual scope; RS denies update. |
| Wrong audience | Token `aud=billing-api` even with `tasks:read`. | `401 invalid_token` at Tasks API. |
| Wrong issuer | Token from untrusted AS. | `401`. |
| Revoked token | Introspection returns `active=false`. | `401`. |
| Introspection failure | Timeout/5xx, cache miss. | Fail closed, appropriate service error. |
| Expired cache | Active metadata cache past TTL. | Do not reuse to allow access. |
| Cache from other tenant | Identical scope, different AS/tenant. | Reject due to trust binding. |
| Bulk update+delete | Token only has `tasks:update`. | Must not delete; atomic batch fails or partial results per contract. |
| GraphQL mutation | Mutation contains `deleteTask` while token only has read. | Resolver rejects. |
| Field-level | PATCH edits `owner_id`, token only `tasks:update`. | Reject if policy requires `tasks:assign`. |
| Privileged RPC | `ApproveTask` gRPC, scope lacks `tasks:approve`. | Reject. |
| Permission service outage | Token has sufficient scope but object permissions cannot be checked. | Fail closed, never auto-`PERMIT`. |
| JWT comparison | JWT with invalid signature yet payload has `tasks:delete`. | Reject, never trust unverified claims. |

**Do not look only at 200/403 in tests:** verify that the operation policy list covers every endpoint, test sensitive fields, and confirm no data changes occurred when a request was rejected. With async jobs, test **job initiation, execution, and result download**, not just the initial endpoint.

## 20. Case study: scopes for a task management system

### 20.1. Context

A platform has:

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Billing RS: `https://billing-api.example.com`.
- Web client `tasks-web` using Authorization Code + PKCE.
- Client `report-worker` using Client Credentials.
- AS issues opaque access tokens; Tasks RS introspects tokens via RFC 7662.

Protected operations:

| Operation | Required scope | Additional check |
|---|---|---|
| `listTasks` | `tasks:read` | Filter project/tenant. |
| `createTask` | `tasks:create` | Permitted to create in project. |
| `updateTask` | `tasks:update` | Permitted to edit task. |
| `assignTask` | `tasks:assign` | Permitted to assign and valid assignee. |
| `approveTask` | `tasks:approve` | Approval per workflow and separation of duties. |
| `deleteTask` | `tasks:delete` | Permitted to delete, audit. |
| `exportTasks` | `tasks:read` + `tasks:export` per example policy | Only export permitted dataset. |

### 20.2. Two illustrative tokens

AS issues:

```text
Token A:
  client=tasks-web
  sub=user-42
  aud=https://tasks-api.example.com
  scope="tasks:read tasks:update"
  active=true

Token B:
  client=report-worker
  aud=https://tasks-api.example.com
  scope="tasks:read"
  active=true
```

**Request 1:** Token A calls `GET /tasks` and sees only tasks belonging to user-42's projects. RS checks `tasks:read`, right audience, and filters data permissions. Result can be `200`.

**Request 2:** Token A calls `DELETE /tasks/42`. Token is active and has the right audience, but lacks `tasks:delete`. RS returns `403 insufficient_scope`, **without deleting data**.

**Request 3:** Token A calls `PATCH /tasks/42` changing `owner_id`. Token has `tasks:update`, but assigning an owner requires `tasks:assign`. RS inspects payload contents and denies per field-level policy; does not treat every PATCH as the same permission.

**Request 4:** Token B calls `POST /tasks`. `report-worker` was granted only `tasks:read`, lacking `tasks:create`. RS denies; using Client Credentials does not automatically grant all permissions.

**Request 5:** Client sends Token A to Billing RS. `active=true` is not enough; `aud` is only Tasks API. Billing RS returns `401` for wrong audience.

### 20.3. When scopes need to change

The product team wants to split `tasks:update` into `tasks:update-text` and `tasks:assign`:

1. Clearly define which operations require the new permissions, keeping object policies intact.
2. Update the AS registry and Client registrations, plus consent flows if needed.
3. Update API mappings and test old tokens still within lifetime.
4. If compatibility is needed, declare the transition window and scope acceptance boundaries clearly; never assume old scopes unlock extra privileges.
5. Monitor Clients using old policies, token lifetimes, and caches; clean up once the support window ends.

### 20.4. Metrics to monitor

- Request counts by **operation ID** and outcome `PERMIT`/`DENY_INSUFFICIENT_SCOPE`/`DENY_RESOURCE_POLICY`.
- Rate of `401` from inactive/issuer/audience, `403` from scope and resource permissions.
- Count of AS rejections for `invalid_scope`/unregistered scopes or subset-only issuance.
- Rate of routes missing scope policies, changes after deployment.
- Introspection p95/p99 latency, cache hit/miss, and timeout rate.
- Time from AS token revocation to RS stopping acceptance; invalidation errors.
- Bulk/export/approve calls and audit results at safe metadata level.

Do not log raw access tokens, refresh tokens, Client secrets, or full introspection responses. Use request ID, operation ID, and standardized reason codes; minimize sensitive identifying data.

## 21. Self-check questions

**1.** A token has `active=true`, `aud=tasks-api`, and `scope=tasks:read`. The Client calls `DELETE /tasks/42`. Conclusion?  
**Answer:** Insufficient delete scope. The RS rejects the operation, usually `403 insufficient_scope`, and does not perform the deletion.

**2.** A token has `tasks:delete` but the user lacks permission to delete tasks in project B. Should deletion be allowed?  
**Answer:** No. Scope is a necessary condition for the action type; object/tenant permissions must still be checked separately.

**3.** A token has scope `tasks:read-all`. The endpoint requires `tasks:read`. Can `string.includes` be used to allow it?  
**Answer:** No. Exact scope-element matching must be used; any implication relationship (if any) must be explicitly defined in policy.

**4.** A bulk request contains both update and delete, while the token only has `tasks:update`. How should it be handled?  
**Answer:** Must not delete. If the API is atomic, reject the entire batch before writing. If the API allows partial results, decide each item individually per contract and avoid leaking out-of-permission data.

**5.** GraphQL uses a single URL `POST /graphql`. Must scopes be checked per mutation?  
**Answer:** Yes. Scopes must be bound to the executed resolver/field/action, not just the generic POST method.

**6.** The AS returns `active=true` with no `scope`, while the API requires `tasks:update`. Can the token be assumed to have all scopes?  
**Answer:** No. Missing contract-required metadata fails verification/authorization; fail closed and treat as an integration error.

**7.** The AS times out and the introspection cache is no longer valid. Can the RS skip scope checks to avoid user-facing errors?  
**Answer:** No. The RS lacks trusted token evidence and must fail closed, typically returning an appropriate service error and alerting on the incident.

**8.** A Client has a refresh token from a grant that only allowed `tasks:read`. Can it request a refresh into `tasks:delete`?  
**Answer:** It must not self-escalate scopes beyond the original grant; a new authorization flow with the AS is required if policy allows.

## 22. Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, granted scopes, authorization grants, and token responses.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending Bearer access tokens, `invalid_token` and `insufficient_scope` errors at the RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `scope`, `aud`, and metadata for verifying opaque tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiration and impact on permission checks.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens to target resources/audiences.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): scopes/claims in JWT access tokens and profile validation.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging AS-approved tokens for downstream APIs when needed.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security practices for authorization, bearer tokens, and refresh tokens.

**Conclusion:** Operation-level scopes are **a contract among the Authorization Server, Client, and Resource Server regarding which action types an access token is permitted to use**. The AS grants only approved scopes; the RS fetches granted scopes of an opaque token via trusted introspection and maps them to **the operation actually being executed**, including bulk requests, GraphQL, field-level updates, and async jobs. Permitting access also requires **matching audience, non-expired/non-revoked status, and sufficient per-resource permissions**. Exact scope matching, deny-by-default, bounded caching, and failing closed on errors are the foundation for operation-level scopes to genuinely protect APIs.
