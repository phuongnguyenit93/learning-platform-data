# Designing Permission Policies on Sample Resources

This hands-on lab uses Keycloak Authorization Services to model read, edit, and publish permissions on documents. You will create resources, authorization scopes, policies, and permissions, evaluate allow and deny cases, and define precisely which checks the API must still enforce.

The objective is to turn a business requirement into verifiable decisions: only users with both the right function and the right tenant may request operations on a document. Conditions involving authorship and document state are enforced at the API, where authoritative transaction data lives. Examples are independent of Java and Spring Security.

## 1. Problem Statement and Boundaries to Protect

The system has two tenants, `tenant-a` and `tenant-b`. Each document belongs to one tenant, has an author, and has state `draft`, `in_review`, or `published`.

Rules:

1. Readers may only read documents within their assigned tenant.
2. Editors need edit permission; in this lab, only the author may edit their own document while it remains a draft.
3. Publishers need publish permission, matching tenant, document currently under review, and must not be the author themselves.
4. Lack of an explicit matching permission must result in denial.
5. Browser-supplied document IDs, resource IDs, or scopes must never bypass API enforcement.
6. Business accounts must never hold Keycloak administrative privileges.

Division of responsibility in this lab:

| Rule | Where Enforced |
|---|---|
| Read, edit, publish functions | Role-based policies in Keycloak |
| Tenant membership | Group-based policies in Keycloak |
| Which resource maps to which document | Trusted mapping in API and provisioning workflow |
| Author and current state | Data and policy in API |
| Token signature, issuer, audience, timestamps | API authentication middleware |
| Executing action only when all conditions pass | API enforcement point |

Do not push every piece of dynamic business data into Keycloak merely because Authorization Services is available. Adding `owner_id` or `tenant_id` as resource attributes does not automatically create comparison logic; a policy must explicitly evaluate them for them to affect decisions.

## 2. Four Concepts of Authorization Services

| Concept | Question It Answers | Example |
|---|---|---|
| Resource | What is being protected? | Document `doc-a-101` |
| Authorization scope | What action is requested on the resource? | `document:read` |
| Policy | Which condition must be satisfied? | Holds read role; member of `tenant-a` group |
| Permission | Which policies apply to which resource and scope? | Reading `doc-a-101` requires both policies above |

Authorization scopes here represent resource actions and are not identical to OAuth scope parameters like `openid`, `profile`, or `email`. Appending `document:publish` to a browser-sent string does not grant publish rights.

```mermaid
flowchart LR
    A[Caller access token] --> B[API verifies token]
    B --> C[Load document and trusted resource ID]
    C --> D[Keycloak evaluates resource + scope]
    E[Client roles] --> D
    F[Tenant groups] --> D
    D --> G{Permitted at platform layer?}
    G -->|No| H[Deny]
    G -->|Yes| I[API checks author and state]
    I --> J{Business conditions met?}
    J -->|No| H
    J -->|Yes| K[Execute operation and log event]
```

In this diagram, Keycloak acts as the policy decision point for delegated rules; the API is the enforcement point. Simply toggling Authorization Services on a client does not automatically protect the API's HTTP routes.

## 3. Preparing Realm, Clients, and Users

Select a specific Keycloak version, document deployment configuration, and create realm `resource-policy-lab`. UI labels may vary across versions; verify the effective configuration.

### 3.1. Resource Client `documents-api`

Create OIDC client `documents-api`, enabling Client authentication and Authorization Services per your running version. This client represents the resource server, not a browser public client.

Do not use interactive user login flows on this resource client in the lab. If using a service account for provisioning via the Protection API, restrict its permissions and keep credentials server-side. This lab creates resources via the Admin Console so no provisioning credential is exposed to browser learners.

Under Authorization settings:

- Set enforcement mode to `Enforcing`.
- Set decision strategy to `Unanimous` for this lab model.
- Inspect any default sample resources, policies, and permissions created automatically.
- Remove or replace permissive default configurations before testing.

Never leave a default catch-all permission allowing everyone access to every resource while expecting narrower permissions to override it. Understand the full set of applicable permissions and test actual outcomes.

### 3.2. Login Client `documents-web`

Set up public client `documents-web` for the test web app. Use Authorization Code with PKCE `S256`, exact redirect URIs and web origins, and disable unused flows. Never pass `documents-api`'s secret to this client.

Ensure web access tokens carry audience `documents-api` via an appropriate mapper alongside business client roles per contract. Passing an audience parameter when requesting a permission decision does not replace audience validation in API middleware.

If no web app is built yet, you can still configure and test policies using Keycloak's Evaluate feature. Calling the decision endpoint over HTTP requires a real user access token obtained from the configured login flow; do not use password grant as a shortcut.

### 3.3. Roles and Groups

Create client roles inside `documents-api`:

```text
documents-read
documents-edit
documents-publish
```

Create functional groups:

| Group | Client Role Mapping |
|---|---|
| `/functions/readers` | `documents-read` |
| `/functions/editors` | `documents-read`, `documents-edit` |
| `/functions/publishers` | `documents-read`, `documents-publish` |

Create independent tenant groups:

```text
/tenants/tenant-a
/tenants/tenant-b
```

Do not assign business roles to parent groups `/functions` or `/tenants`. Inherited roles from parent groups can unexpectedly broaden permissions.

### 3.4. Test Accounts

| User | Functional Group | Tenant Group |
|---|---|---|
| `alice` | readers | tenant-a |
| `bob` | editors | tenant-a |
| `carol` | publishers | tenant-b |
| `dave` | publishers | tenant-a |
| `erin` | None | tenant-a |
| `mallory` | editors | tenant-b |

Use individual passwords for lab accounts. Verify no direct roles, composites, or default roles grant permissions outside this table. In this lab, tenant membership comes from Keycloak-managed groups rather than user-editable attributes.

## 4. Declaring Scopes and Sample Resources

### 4.1. Authorization Scopes

Under `documents-api` Authorization Services, create:

```text
document:read
document:edit
document:publish
```

Name them consistently with API actions. Avoid creating a broad `all` scope until you have an explicit requirement defining who may perform every action.

### 4.2. Resources

Create two resources:

| Property | Resource A | Resource B |
|---|---|---|
| Name | `doc-a-101` | `doc-b-201` |
| Type | `urn:lab:document` | `urn:lab:document` |
| Illustrative URI | `/documents/101` | `/documents/201` |
| Scopes | read, edit, publish | read, edit, publish |
| Illustrative tenant attribute | `tenant-a` | `tenant-b` |

Scopes in the table refer to the full names created above. Record the internal IDs Keycloak assigns to each resource, not just their display names.

URIs here are modeling metadata; they do not cause Keycloak to intercept HTTP requests to `/documents/101`. Under this lab's direct decision-query design, the API selects the resource ID and scope based on the route and loaded database record.

In the application database, store the mapping:

```text
Document 101 -> tenant-a -> Keycloak resource ID for doc-a-101
Document 201 -> tenant-b -> Keycloak resource ID for doc-b-201
```

Never read the resource ID from the request body. If the API loads a `tenant-b` document yet requests a decision on `tenant-a`'s resource ID, Keycloak may return allow for the queried resource while the API leaks wrong-tenant data. Mapping integrity is part of resource protection.

### 4.3. Distinguishing Two Meanings of Owner

A resource owner in Keycloak's UMA model is not automatically the document author in the business database. Resources created under a resource client may be owned according to that client's management model.

In this lab, the document's `authorSubject` field is managed by the API and enforces the no-self-publishing rule. Never infer authorship from the resource's default UMA owner, and do not enable resource-owner sharing unless that workflow is explicitly designed.

## 5. Creating Small, Composable Policies

Use built-in role and group policies. This lab does not require uploading scripts or enabling arbitrary script execution on the identity server.

### 5.1. Role Policies

Create three role policies with `Positive` logic:

| Policy | Client Role Checked |
|---|---|
| `has-document-read` | `documents-api:documents-read` |
| `has-document-edit` | `documents-api:documents-edit` |
| `has-document-publish` | `documents-api:documents-publish` |

Select roles from the exact client namespace. A realm role or another client's role with the same name must not be treated as equivalent.

Each policy checks a single role in the lab to eliminate ambiguity around multi-role combinations. If adding multiple roles to a policy, verify required-role flags and matching semantics for that policy type.

### 5.2. Group Policies

Create two group policies with `Positive` logic:

| Policy | Group |
|---|---|
| `member-of-tenant-a` | `/tenants/tenant-a` |
| `member-of-tenant-b` | `/tenants/tenant-b` |

Do not select the parent `/tenants` group. If your version provides a "extend to children" option, configure it deliberately and document it; avoid enabling broad inheritance unnecessarily.

Group policies check system-managed memberships. They never trust a caller-sent header like `X-Tenant` as the user's tenant.

## 6. Creating Scope Permissions with AND Logic

Create the following scope-based permissions, each binding exactly one resource, one scope, and two policies:

| Permission | Resource | Scope | Required Policies |
|---|---|---|---|
| `a-read` | `doc-a-101` | `document:read` | `has-document-read` AND `member-of-tenant-a` |
| `a-edit` | `doc-a-101` | `document:edit` | `has-document-edit` AND `member-of-tenant-a` |
| `a-publish` | `doc-a-101` | `document:publish` | `has-document-publish` AND `member-of-tenant-a` |
| `b-read` | `doc-b-201` | `document:read` | `has-document-read` AND `member-of-tenant-b` |
| `b-edit` | `doc-b-201` | `document:edit` | `has-document-edit` AND `member-of-tenant-b` |
| `b-publish` | `doc-b-201` | `document:publish` | `has-document-publish` AND `member-of-tenant-b` |

Set each permission's decision strategy to `Unanimous` so both the functional policy and tenant policy must pass in this configuration.

If set to `Affirmative`, one passing policy alone can satisfy the permission. Then a user with a read role in the wrong tenant, or a user in the right tenant lacking any role, could gain unintended access. Test this explicitly rather than merely eyeing policy names.

Decision strategies at the resource server level and the permission level operate at different evaluation layers. Setting one correctly does not replace auditing overlapping permissions targeting the same resource and scope. This lab assigns one explicit permission per resource/scope pair to avoid overlaps.

## 7. Evaluating Policies in the Admin Console

Use Authorization Services' Evaluate tool, selecting each user, resource, and scope. Inspect both the final decision and individual policy pass/fail details.

Expected matrix at the Keycloak layer:

| User | A read | A edit | A publish | B read | B edit | B publish |
|---|---:|---:|---:|---:|---:|---:|
| `alice` | Permit | Deny | Deny | Deny | Deny | Deny |
| `bob` | Permit | Permit | Deny | Deny | Deny | Deny |
| `carol` | Deny | Deny | Deny | Permit | Deny | Permit |
| `dave` | Permit | Deny | Permit | Deny | Deny | Deny |
| `erin` | Deny | Deny | Deny | Deny | Deny | Deny |
| `mallory` | Deny | Deny | Deny | Permit | Permit | Deny |

Key observations:

- `alice` succeeds on A read yet is blocked on B read despite holding the same read role.
- `erin` belongs to `tenant-a` yet cannot read A due to missing role.
- `bob` passes A edit in Keycloak, which does not mean the API permits editing in every document state.
- `carol` holds B publish in Keycloak, yet the API must still block self-publishing if `carol` is the author.

Evaluate checks policy configuration, not whether the API actually invokes it or validates user tokens. Continue testing along the real request path.

## 8. Requesting Permission Decisions via the Token Endpoint

In the lab, the API can query a direct decision for a resource and scope using the UMA grant with `response_mode=decision`. The caller must present a valid user access token; never substitute the API's service account token when evaluating that user's permissions.

Illustrative request format:

```http
POST /realms/resource-policy-lab/protocol/openid-connect/token
Authorization: Bearer <USER_ACCESS_TOKEN>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:uma-ticket
&audience=documents-api
&permission=<RESOURCE_ID>%23document%3Aread
&response_mode=decision
```

The actual body must be properly URL-encoded. `#` separates resource and scope in `permission`; never concatenate unencoded strings where `#` could be parsed as a URL fragment.

When permitted, decision mode returns:

```json
{
  "result": true
}
```

Denied requests must never be treated as successful merely because the HTTP call to Keycloak succeeded. Check status codes, response payloads, and your running version's contract.

This is online decision querying, rather than a flow where the API receives a pre-issued RPT and inspects embedded permissions. Either architecture can be designed, with different token handling and decision-lifetime tradeoffs. This lab selects one clear execution path.

### 8.1. Sample Decision Client Function

The code below uses `fetch` and `AbortSignal.timeout` on a Node.js version supporting those APIs. Replace the issuer with your real trusted configured URL; never derive the URL from user requests.

```javascript
const ISSUER = 'https://identity.example/realms/resource-policy-lab';
const RESOURCE_SERVER = 'documents-api';
const ALLOWED_SCOPES = new Set([
  'document:read',
  'document:edit',
  'document:publish'
]);

export async function askKeycloakDecision({
  userAccessToken,
  resourceId,
  scope
}) {
  if (!userAccessToken || !resourceId || !ALLOWED_SCOPES.has(scope)) {
    throw new Error('invalid_authorization_request');
  }

  const form = new URLSearchParams({
    grant_type: 'urn:ietf:params:oauth:grant-type:uma-ticket',
    audience: RESOURCE_SERVER,
    permission: `${resourceId}#${scope}`,
    response_mode: 'decision'
  });

  const response = await fetch(
    `${ISSUER}/protocol/openid-connect/token`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${userAccessToken}`,
        'Content-Type': 'application/x-www-form-urlencoded'
      },
      body: form,
      signal: AbortSignal.timeout(2000),
      redirect: 'error'
    }
  );

  if (response.status === 403) {
    return false;
  }
  if (!response.ok) {
    throw new Error('authorization_service_error');
  }

  const body = await response.json();
  if (body.result !== true) {
    throw new Error('unexpected_authorization_response');
  }
  return true;
}
```

The function returns allow only upon receiving an explicit affirmative decision. Timeouts, network errors, redirects, malformed payloads, or service errors never default to permit.

The API may return a service error such as `503` when the authorization service is unavailable rather than claiming the user definitely lacks permission. What must be preserved is that the operation never executes without a valid permit decision. Technical logs must exclude access tokens and full headers.

In this example, the resource client's credential does not replace the user's identity when querying decisions. If a deployment requires additional client authentication, configure per flow and release; secrets must stay server-side, never reaching the browser.

## 9. Combining Decisions with Business Rules

Document record in the database:

```json
{
  "id": "101",
  "tenantId": "tenant-a",
  "authorSubject": "subject-of-bob",
  "state": "draft",
  "authzResourceId": "resource-id-generated-by-keycloak",
  "version": 7
}
```

Standalone business-condition checker:

```javascript
export function businessAllows(subject, document, scope) {
  if (!subject || !document) return false;

  switch (scope) {
    case 'document:read':
      return true;

    case 'document:edit':
      return document.state === 'draft' &&
        document.authorSubject === subject;

    case 'document:publish':
      return document.state === 'in_review' &&
        typeof document.authorSubject === 'string' &&
        document.authorSubject.length > 0 &&
        document.authorSubject !== subject;

    default:
      return false;
  }
}
```

This function checks only part of the rules; never invoke it alone while skipping Keycloak. The final decision must satisfy:

```text
valid token
AND trusted document-to-resource mapping
AND Keycloak permits resource + scope
AND businessAllows returns true
```

Integration sequence for the publish route:

```text
1. Verify access token with an appropriate library.
2. Check issuer, audience documents-api, algorithm, and validity window.
3. Extract sub from verified token.
4. Load document by route ID; obtain authzResourceId from database.
5. Query Keycloak for exact resourceId and scope document:publish.
6. If denied, abort request.
7. Check state and author from trusted data.
8. Update atomically via transaction or version/state condition to avoid stale overwrites.
9. Write audit event without logging tokens.
```

Never check permissions on version 7 and then overwrite version 8 without detecting concurrent changes. For sensitive operations, state and version preconditions must be enforced consistently inside the update.

## 10. Testing Both Layers Thoroughly

### 10.1. Business Conditions

Using resource A while varying state in lab data:

| Request | Keycloak | API Conditions | Final Result |
|---|---|---|---|
| `bob` edits A authored by `bob`, A is `draft` | Permit edit | Valid author and state | Allow |
| `bob` edits A while `in_review` | Permit edit | Invalid state | Deny |
| `dave` publishes A authored by `bob`, A is `draft` | Permit publish | Not yet `in_review` | Deny |
| `dave` publishes A authored by `bob`, A is `in_review` | Permit publish | Satisfied | Allow |
| `carol` publishes B authored by `carol`, B is `in_review` | Permit publish | Self-publish | Deny |
| `alice` publishes A while `in_review` | Deny publish | No action needed | Deny |

The API should return contract-appropriate codes, such as `403` for insufficient permissions and `409` for invalid state transitions. Never disclose content from another tenant's document in error responses.

### 10.2. Testing Tampered Mappings and Parameters

In the lab, test these requests:

- Send `scope=document:read` in the publish route body: the API must still select `document:publish` based on the route.
- Send A's resource ID when accessing document B: the API must ignore or reject caller-supplied IDs.
- Switch the URL path ID to another tenant's document: must never leak unauthorized content.
- Present an access token from another client or realm: middleware must reject per token contract.
- Present a web ID token: must not be accepted as an API access token.
- Send direct HTTP requests bypassing the UI: all checks must still enforce.

Hiding edit or publish buttons in the web UI improves UX only; callers can always craft direct requests.

### 10.3. Testing When Keycloak Is Unavailable

Block connectivity from the API to the decision endpoint in the lab, then invoke a protected operation. Confirm zero state mutations occur. Inspect timeouts, error codes, and secret-redacted logs.

Never add a fallback "temporarily allow if previously logged in" to mask failures. If caching decisions in another architecture, define full cache keys, TTLs, invalidation conditions, and privilege persistence windows after changes.

## 11. Testing Policy Changes and Revocation

Apply each change individually, obtaining fresh access tokens as needed, and record observations:

| Change | What to Verify |
|---|---|
| Remove `dave` from `publishers` | New decisions no longer permit publishing A |
| Remove `alice` from `tenant-a` | Can no longer read A despite still holding read role |
| Add `erin` to `readers` | Grants read access strictly within `tenant-a` |
| Flip permission from `Unanimous` to `Affirmative` in lab | Detects cases passing only one policy yet granted access |
| Create a broad overlapping permission | Test suite catches unintended privilege expansion |
| Delete or alter resource A | API does not default to allow when mapping fails |

Token roles, group memberships, caches, and provider fetch mechanics all influence when changes take effect. Online decision queries do not guarantee every piece of authorization state refreshes instantaneously. Measure actual version and configuration behavior.

If using RPTs instead of online decisions, assess how long permissions embedded in an issued RPT remain valid. Neither an issued RPT nor a decision cache mutates automatically when policies are edited.

## 12. Resource and Policy Lifecycle Management

The lab creates two resources manually; real systems can hold thousands or millions of documents. Before automating, choose the right granularity: per-object resources, collection resources, or resource types paired with application-level checks.

Per-document resources allow granular policy assignment, yet multiply provisioning, reconciliation, and cleanup overhead. Do not create millions of Keycloak resources if requirements only call for tenant-and-type policies, yet do not group so broadly that the API can no longer express required protection boundaries.

For automated provisioning:

- Only authorized services may create, update, or delete resources via protected APIs.
- Provisioning secrets or tokens stay server-side with least privilege.
- Store Keycloak resource IDs in application records rather than linking by mutable display names.
- Reconcile orphaned resources, missing mappings, and deleted documents.
- If document creation and resource creation are not atomic, default intermediate states to private/inaccessible.
- Moving a document between tenants must update policies and mappings under controlled workflows rather than updating a single database column.

Policy edits should be reviewed like authorization code changes: require reviewers, before/after configuration diffs, negative tests, and rollback plans. Review exported configs for secrets before committing to repositories.

## 13. Acceptance Evidence

Record exact versions, realms, clients, resource IDs, policies, and decision strategies. Minimum evidence includes:

| Evidence Group | Contents |
|---|---|
| Model | Resources, scopes, policies, permissions, and business rules |
| Configuration | Role/group mappings, strategy, audited default settings |
| Evaluate | Per-row matrix results for all six users |
| Real request path | API queries exact resource/scope without bypassing decisions |
| Business conditions | Invalid-state edits and self-publishing blocked |
| Negative cases | Wrong tenant, missing role, invalid token, tampered parameters |
| Operations | Decision endpoint outage never defaults to permit |
| Revocation | Observed delay and conditions for permission updates to take effect |

Never present expected results in this lesson as though you ran them on your system. Record real outputs, discrepancies, and fixes; exclude tokens, secrets, and real user data from reports.

The lab succeeds when Keycloak decisions and API enforcement work together to protect the exact document, action, and identity, with evidence proving every unauthorized path is blocked.