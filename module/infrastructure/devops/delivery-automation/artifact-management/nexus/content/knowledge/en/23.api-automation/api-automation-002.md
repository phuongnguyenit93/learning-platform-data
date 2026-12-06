# Authentication and Authorization for Tools Calling the REST API

> **Chapter:** API and Automation  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Designing authentication and authorization for the Sonatype Nexus Repository REST API; selecting credentials by client, granting least privilege per endpoint, managing service accounts/tokens, testing HTTP errors, and operating credentials in CI/CD. Hostnames, accounts, repositories, and tokens in examples are fictional.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Locate and use the API Reference/OpenAPI spec for the exact Nexus instance.
2. Distinguish authentication (AuthN) from authorization (AuthZ) in a REST request.
3. Choose Basic authentication, user tokens, or service account tokens based on version, edition, and client capabilities.
4. Understand the roles/privileges required by REST endpoints, even when the endpoint is not a repository view.
5. Create dedicated automation accounts and assign minimally scoped roles.
6. Call the REST API using curl, scripts, and CI secret injection without exposing credentials.
7. Distinguish `401`, `403`, `404`, `409`, `400`, and `5xx` when investigating API issues.
8. Manage the token lifecycle: creation, storage, rotation, revocation, and auditing.
9. Verify permissions using positive and negative tests before moving automation to production.
10. Handle pagination, rate limits, retries, and version-specific API changes.

**Principle:** Authentication proves which identity a request uses; authorization decides which endpoints that identity can call and which actions it can perform. Knowing an API URL does not mean having permission to use the API.

## 2. The REST API in Nexus Repository

Nexus provides a REST API for automation to search assets/components, read repository status, manage repositories, upload/download by format, manage security, and coordinate release workflows.

The API reference is the technical contract for each instance/version. The OpenAPI path typically takes the form:

```text
https://nexus.example.com/service/rest/swagger.json
```

Swagger UI can be opened from **API** in Nexus One UI or **Settings → System → API** in Classic UI. According to Sonatype, `swagger.json` can be downloaded from the instance without privileges; opening the API view in the UI requires `nx-settings-read`. The API view lists APIs and examples; users can only execute endpoints they have permission to access. [Sonatype — Automation](https://help.sonatype.com/en/automation.html)

### 2.1. Always Use the Running Instance's API Reference

Before writing scripts:
1. Confirm the Nexus version, edition, and deployment type.
2. Open the instance's API Reference.
3. Find endpoints by function: search assets, repositories, components, or security.
4. Record the HTTP method, path, query/path parameters, body schema, and responses.
5. Read the permissions/required privileges section if published by the endpoint.
6. Send a test request using a test account.
7. Verify the API exists in the installed release and matches your license/edition.

Do not copy an endpoint or JSON body from another version and assume compatibility. Newer endpoints may not exist on older Nexus builds; license-gated APIs may have different scopes.

### 2.2. API Paths and Repository URLs Are Two Different Endpoint Types

| Endpoint Type | Example | Purpose |
|---|---|---|
| REST management API | `/service/rest/v1/repositories` | Read or manage repository configuration |
| REST search API | `/service/rest/v1/search` | Search components/assets by criteria |
| REST asset API | `/service/rest/v1/assets` | List or act on assets as supported by API |
| Repository protocol URL | `/repository/maven-public/` | Maven client artifact resolution |
| Docker/OCI registry endpoint | Registry host and repository path | Docker/OCI client pull/push |
| Raw content URL | `/repository/raw-releases/path/file.zip` | GET/PUT files for Raw format |

Some upload/download operations use repository protocol endpoints rather than REST management endpoints. Identify the right endpoint type before designing roles.

## 3. AuthN and AuthZ in a REST Request

```mermaid
sequenceDiagram
  participant Client as Script / CI job
  participant N as Nexus Repository
  participant I as Identity / Realm
  participant P as Privilege evaluator
  Client->>N: HTTPS request + credential
  N->>I: Authenticate identity
  I-->>N: Principal / token identity
  N->>P: Check endpoint and action privileges
  P-->>N: Allow or deny
  alt Allowed
    N-->>Client: 2xx + response body
  else Denied
    N-->>Client: 401 or 403
  end
```

- **Authentication (AuthN):** Nexus identifies the principal from the credential and realm.
- **Authorization (AuthZ):** Nexus evaluates roles/privileges against the API operation, repository, format, or resource.
- **Transport security:** HTTPS/TLS protects credentials and data in transit.

A valid token does not automatically confer admin privileges. A role with the right privileges is equally ineffective if credentials are wrong, the token is expired, or the authentication realm is not enabled.

| Component | Responsibility |
|---|---|
| User | Human identity or account managed in Nexus/identity provider |
| Service account | Automation identity, separated from personal actions |
| Realm | Authentication mechanism accepted by Nexus |
| Role | Collection of privileges assigned to a user/service account |
| Privilege | Permits actions on an API or repository resource |
| Token | Secret representing a credential under a specific mechanism |
| Audit event | Recorded trail of security/administrative actions |

## 4. Choosing an Authentication Method

| Method | When Appropriate | Points to Note |
|---|---|---|
| Basic with user/password | API client supports HTTP Basic | Simple to configure, but password must be protected |
| User token | Instance enables user tokens | Tied to a user token pair, not a service account token |
| Service account token | Nexus supports the feature; automation needs dedicated identity/role | Has name, role, expiration; token value shown once |
| Bearer token | Client sends Authorization header and token/API supports it | Verify exact token type and endpoint |
| Anonymous | Approved public endpoints only | Never use for write or admin APIs |

### 4.1. Basic Authentication

HTTP Basic sends username/password in the `Authorization` header as Base64. Base64 is not encryption; use it only over HTTPS.

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  "https://nexus.example.com/service/rest/v1/search?repository=maven-public"
```

Do not pass literal credentials into scripts, source control, or command history. In CI, read from a secret manager or protected environment variables. Restrict verbose logging that might print request headers or sensitive data.

### 4.2. User Tokens

A user token is a credential tied to a user, if that feature is enabled in your running configuration/version. Follow the exact instructions for your instance and client; do not assume every Nexus deployment enables user tokens or uses identical configuration.

If a user leaves the organization or changes roles, review role assignments and the token lifecycle. A user token is not an independent automation identity if policy requires separate pipeline ownership.

### 4.3. Service Account Tokens

Sonatype notes that **Service Account Tokens are a new feature starting in Nexus Repository 3.97.0** for supported deployments/editions. A token is a named bearer credential bound to a single role with an optional expiration. Self-hosted instances must enable **ServiceAccountRealm** in **Security → Realms**; according to documentation, Nexus Cloud has the realm enabled by default. Verify license/edition on your instance. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html)

Key points:
- Tokens have the format `sat.<value>`.
- Effective permissions come from the role assigned to the service account token.
- Can be used with Basic auth: service account name as username, token as password.
- Can be used as Bearer auth if the API/client supports the `Authorization` header.
- The token value is displayed only once upon creation; store it immediately in a secret manager.
- Prefer tokens with an expiration date; avoid `Never expire`.
- Revoke tokens when a job/owner no longer needs them or upon suspected exposure.

Bearer example:

```bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer $NEXUS_SERVICE_TOKEN" \
  "https://nexus.example.com/service/rest/v1/repositories"
```

Basic example:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_SERVICE_ACCOUNT:$NEXUS_SERVICE_TOKEN" \
  "https://nexus.example.com/service/rest/v1/repositories"
```

Use Bearer only when both the endpoint and client support it. For formats where standard clients do not send Bearer headers, configure the token as the password in Basic auth per Sonatype's support matrix.

### 4.4. Distinguishing Token Authentication from API Keys

Do not put a token into a query string or API key field simply because a client exposes a credential field. For example, with NuGet, Sonatype instructs using the service account token as the password in the credential flow rather than putting it into `--api-key` or `X-NuGet-ApiKey`. Endpoints and clients must follow the authentication method specified by the format documentation. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html)

## 5. Authorization: Where Do API Permissions Come From?

A REST endpoint may require dedicated privileges beyond repository view privileges. Examples:
- Reading/searching components or assets.
- Reading repository configuration.
- Creating/updating/deleting repositories.
- Managing users, roles, realms, or tokens.
- Uploading components to hosted repositories.
- Deleting specific assets/components.
- Managing tasks or system settings.

Do not infer endpoint permissions solely from the HTTP method. `GET` can read sensitive data; `POST` can search or create resources; `DELETE` can impact released artifacts.

### 5.1. Repository View and API Administration Privileges

| Group | Example Privilege Format | Purpose |
|---|---|---|
| Repository view | `nx-repository-view-<format>-<repo>-read` | Read artifact/repository content |
| Repository write | `...-add`, `...-edit`, `...-delete` | Publish, update, or delete per endpoint/format |
| Repository administration | `nx-repository-admin-...` | Create/modify repository configuration |
| Settings/system | `nx-settings` and related system privileges | Configure or read protected settings |
| Service account token management | `nx-sa-viewer`, `nx-sa-admin` | View/manage tokens where feature is supported |
| Endpoint-specific | IDs shown in API Reference | Specialized permissions per API |

Consumers resolving and downloading artifacts usually need read/browse on the repository/group. Scripts creating repositories need the corresponding repository administration privileges; repository view `add` does not grant repository creation rights.

### 5.2. Reading Permissions Before Implementation

In the API Reference/Swagger:
1. Open the endpoint.
2. Review the method/path and operation description.
3. Look for the Permissions/Required privileges section if present.
4. Cross-reference privilege IDs under **Security → Privileges/Roles** on the instance.
5. Check whether the account holds a role providing that privilege.
6. Test the endpoint with a restricted account.
7. Document the endpoint and required privileges in your automation docs.

If the API reference does not state permissions explicitly, test with a lab role and Nexus logs; never grant global admin just to test.

## 6. Finding Endpoints and Testing APIs with Swagger

Swagger UI helps explore schemas and permissions: inspect methods/paths/parameters/bodies, response schemas, execute calls with a lab account if allowed, download OpenAPI to generate clients, and cross-check version-specific endpoints.

OpenAPI is available at `/service/rest/swagger.json`; the API UI is under **API** in Nexus One UI or **Settings → System → API** in Classic UI. The UI API view requires `nx-settings-read`, while the Swagger file can be downloaded without that privilege. [Sonatype — Automation](https://help.sonatype.com/en/automation.html) [Sonatype — API Reference](https://help.sonatype.com/en/api-reference.html)

### 6.1. Downloading the API Contract

```bash
NEXUS_URL="https://nexus.example.com"

curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/swagger.json" \
  -o nexus-openapi.json
```

The OpenAPI file may contain endpoints specific to a version/edition. Use it for contract review, without assuming every operation is enabled on every instance.

### 6.2. Sample Search API Call

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  "$NEXUS_URL/service/rest/v1/search?repository=maven-public"
```

Coordinate searches or query parameters must align with your instance's API Reference. Do not guess query parameter or body names. Responses may include a continuation token; paginate per schema rather than assuming all results fit in one response.

## 7. Assigning Dedicated Roles per Automation

Each integration should have an identity and role reflecting its exact task.

| Automation | Task | Example Permissions |
|---|---|---|
| Inventory reader | List repositories/assets | Required read/search privileges |
| Maven consumer | Resolve dependencies | Read/browse on Maven group |
| Docker pull job | Pull images | Read on Docker group |
| Release publisher | Deploy packages | Add to specified hosted repo |
| Repository provisioner | Create/modify repositories | Required repository administration privileges |
| Security token manager | Create/revoke service tokens | Service account token management |
| Cleanup automation | Delete artifacts per policy | Approved delete/task privileges |

Do not use one super-user for all automation. An inventory reader should not be able to delete assets; a publisher should not be able to create users or edit realms.

**ROLE_NEXUS_INVENTORY_READER**
- Read repository metadata needed by the inventory job.
- Search/list assets within scope.
- No add/edit/delete.
- No reading security secrets or managing users/tokens.

**ROLE_NEXUS_MAVEN_PUBLISHER**
- Add to designated `maven-releases`.
- Read if the pipeline needs verification/readback.
- No delete or repository administration unless a valid use case exists.

**ROLE_NEXUS_REPOSITORY_PROVISIONER**
- Grant only the repository administration privileges required to create/update permitted repository types.
- Do not grant security admin/system admin by default.
- Require change approval before scripts modify production.

Exact role and privilege names depend on the Nexus instance. Create roles in **Security → Roles**, attach privileges, and assign the role to the service account per your version's guide.

## 8. REST API for Managing Service Account Tokens

On Nexus versions supporting Service Account Tokens, token management has a dedicated REST endpoint under:

```text
/service/rest/v1/security/service-account-tokens
```

Sonatype documentation lists the operations and corresponding privileges:

| Method | Endpoint | Privilege |
|---|---|---|
| GET | `/v1/security/service-account-tokens` | `nexus:service-accounts:read` |
| POST | `/v1/security/service-account-tokens` | `nexus:service-accounts:create` |
| DELETE | `/v1/security/service-account-tokens/{id}` | `nexus:service-accounts:delete` |

These are token management endpoints, not artifact read endpoints. Only approved token administrators or automation should hold these privileges. Cross-check the API Reference for supported versions. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html)

Service account tokens carry their own roles. Separate permissions:
- The user creating/managing tokens needs token management permissions.
- The created token needs a role containing the business permissions the automation executes.
- Do not grant `nx-sa-admin` to a token used only to download Maven dependencies.
- A token-management token does not inherently need artifact publish permissions.

Sonatype describes UI privileges `nx-sa-viewer` and `nx-sa-admin` for viewing/managing tokens. Distinguish UI/role privileges from REST endpoint permissions per the API Reference.

## 9. Calling APIs Safely from Scripts and CI/CD

### 9.1. Never Hardcode Secrets

Never place passwords/tokens in source control, Dockerfile/image layers, command literals/history, URL query strings, debug logs, or build artifacts.

Use your CI secret store, inject environment variables, or use temporary files with restricted permissions. Mask secrets in logs; disable shell tracing in credential-handling sections.

### 9.2. Shell Template with Error Checking

```bash
set -euo pipefail

test -n "$NEXUS_URL"
test -n "$NEXUS_API_USER"
test -n "$NEXUS_API_PASSWORD"

curl --fail-with-body \
  --silent \
  --show-error \
  --retry 2 \
  --retry-delay 2 \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  "$NEXUS_URL/service/rest/v1/repositories"
```

This skeleton requires HTTPS and a client-trusted hostname; the endpoint must exist in the running version; retries apply only to appropriate transient errors; never retry `401`/`403`/`400` indefinitely. Redact responses/logs that could expose sensitive data. Distinguish transport, HTTP, and JSON parsing errors.

### 9.3. Python Template

```python
import os
import requests
from requests.auth import HTTPBasicAuth

base_url = os.environ["NEXUS_URL"].rstrip("/")
username = os.environ["NEXUS_API_USER"]
password = os.environ["NEXUS_API_PASSWORD"]

session = requests.Session()
session.auth = HTTPBasicAuth(username, password)
session.headers.update({"Accept": "application/json"})
session.verify = True  # Use OS trust or a verified CA bundle.

url = f"{base_url}/service/rest/v1/repositories"
response = session.get(url, timeout=(5, 30))

if response.status_code in (401, 403):
    raise RuntimeError(
        f"Nexus denied the request: HTTP {response.status_code}"
    )

response.raise_for_status()
repositories = response.json()

for repository in repositories:
    print(repository.get("name"), repository.get("format"), repository.get("type"))
```

Never set `verify=False` to bypass certificate validation. If using a private CA, configure a verified CA bundle. For service account tokens, substitute Basic/Bearer as required by the token and client documentation.

## 10. Pagination, Retries, and Idempotency

### 10.1. Pagination

Some list/search endpoints use continuation tokens or page parameters. Inspect the response schema:
- If the response returns `continuationToken`, send that token in the next request per the API Reference.
- Stop when the token is empty/null or the API indicates no more pages remain.
- Do not assume a fixed page size.
- Avoid fetching multiple pages in parallel when tokens depend on a sequential cursor.
- Record total items, page count, and inventory timestamp.

```text
GET page 1 → items + continuationToken
GET page 2 with continuationToken → items + next token
...
Stop when continuationToken is absent
```

### 10.2. Retries

- `429`/`502`/`503`/`504` may be retried with backoff and `Retry-After` if present.
- Timeouts/connection resets may be retried a bounded number of times.
- Never repeatedly retry `400`, `401`, `403`, or schema errors.
- `409` requires reading the response body to determine if the conflict is resolvable.

With `POST` resource creation, a timeout after server processing can leave the client unsure whether the resource was created. Before retrying, search for the resource by name/ID to avoid duplicates. Never assume `POST` is idempotent.

### 10.3. URL Encoding and Nexus 3.81+

Nexus Repository switched to Jetty 12 in version 3.81.0; URL parsing is stricter, and malformed requests may return `404` even if accepted in older versions. According to Sonatype, quotes in query parameters must be percent-encoded as `%22`; better yet, send unquoted values when the schema allows.

```text
repository=maven-releases
```

If the API requires a literally quoted value:

```text
repository=%22maven-releases%22
```

URL-encode query parameters per RFC 3986 and use a URL builder instead of manual string concatenation. [Sonatype — Automation](https://help.sonatype.com/en/automation.html)

## 11. Testing Authorization with Positive and Negative Tests

Do not test only allowed requests. You must verify that out-of-scope requests are denied.

| Principal | Required Read APIs | Designated Write APIs | Delete/Admin APIs |
|---|---|---|---|
| Inventory reader | Allow | Deny | Deny |
| CI consumer | Allow within repo scope | Deny | Deny |
| CI publisher | Required readback | Allow on designated hosted repo | Deny by default |
| Repository provisioner | Read required configs | Allow approved repo ops | Per change scope |
| Token administrator | Manage tokens | Create/revoke per permissions | Do not publish artifacts by default |

**Positive tests**
1. Authenticate as the automation account.
2. Call the endpoints required by the workflow.
3. Verify `2xx` status and response schema.
4. Verify returned data stays within the expected scope.
5. Record principal, endpoint, method, and timestamp.

**Negative tests**
1. Call endpoints outside the repository scope.
2. Attempt `POST`/`PUT`/`DELETE` outside the assigned duties.
3. Attempt to read ungranted security/system data.
4. Test with a revoked token in lab.
5. Test with wrong/expired credentials.
6. Verify requests are rejected and create no side effects.

Never test deletes on real production artifacts. Use a lab repository or safely disposable resources.

| Status | Common Meaning | Investigation Direction |
|---|---|---|
| `400 Bad Request` | Invalid body/query/header | Schema, encoding, required fields |
| `401 Unauthorized` | Missing/invalid credentials, expired/revoked token, or realm | Auth header, realm, credential |
| `403 Forbidden` | Valid identity but missing privilege or blocked by policy | Role, privilege, scope, endpoint |
| `404 Not Found` | Wrong path/ID or nonexistent resource; may limit disclosure | API version, URL, repository/path |
| `409 Conflict` | Conflicting state or redeploy policy | Response body, component state |
| `429 Too Many Requests` | Rate limit | Backoff, `Retry-After`, token/client |
| `5xx` | Server/upstream failure | Nexus logs, tasks, database, remote health |

Status codes alone do not pinpoint root cause. Inspect the response body, request/log correlation, and endpoint permissions before changing roles.

## 12. Auditing and Credential Lifecycle

Every automation credential needs an owner, purpose, role/privileges, repository scope, token ID/name (never store secret values), creation/expiration/last-used dates if available, secret storage location, rotation/revocation procedure, approver, and next review date.

For Service Account Tokens, Sonatype documents audit events when tokens are created, revoked, or cleaned up upon expiration; the cleanup task runs daily by default per documentation. The token value is a secret shown only once at creation. Do not rely on audit logs to recover a lost token value. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html)

### 12.1. Rotation

1. Create a new token with an equivalent or narrower role.
2. Update the job's secret store.
3. Run a read-only smoke test or safe operation.
4. Switch the job to the new token.
5. Verify last-used/audit records or job success.
6. Revoke the old token.
7. Confirm the old token no longer authenticates.
8. Update the inventory and review date.

Do not revoke the old token until all consumers have switched, unless responding to a compromise.

### 12.2. When a Token Is Exposed

1. Revoke the token immediately per incident authority.
2. Pause publish workflows if the credential had write privileges.
3. Identify the token owner, role, endpoints, timeframe, and affected repositories.
4. Review audit/request logs and artifacts published during that window.
5. Compare digests against release evidence.
6. Create a new narrowly scoped token after resolving root cause.
7. Inspect source/logs/runners to scrub the exposed secret.
8. Record the incident timeline and remediation.

Do not just delete the secret from a new commit: an exposed token must be revoked/rotated because history, caches, and logs may retain the old copy.

## 13. Common Automation Errors

| Symptom | Possible Cause | Fix |
|---|---|---|
| Swagger opens, but endpoint returns 403 | API view does not grant operation permission | Read required privileges and assign least-privilege role |
| REST API returns 401 in CI | Secret not injected, wrong/expired token, or realm inactive | Check secret mapping, auth method, realm |
| GET works, but POST returns 403 | Role only has read; endpoint requires add/admin | Check operation privileges |
| Has repository view add, but repo creation returns 403 | Endpoint requires repository administration privilege | Use properly scoped admin permission |
| Service token fails to authenticate | Unsupported feature/version/edition or inactive realm | Verify 3.97+, entitlement, and realm |
| Bearer returns 401, but Basic works | Client/format lacks Bearer support or malformed header | Use Basic per format support matrix |
| Search returns partial results | Continuation token not followed | Paginate per response schema |
| Query returns 404 after upgrade | URL encoding incompatible with Jetty 12 | Encode per RFC 3986 |
| POST retry creates duplicate resources | First request completed before timeout | Search/GET before retrying |
| 429 during large inventory | Rate limit or excessive concurrency | Cap concurrency, add backoff |
| Script prints token to logs | Debug/trace or command echo | Mask secrets and disable tracing |
| Token keeps permissions after removing user role | Token/service account has independent role assignment | Review token roles and revoke/rotate |

## 14. Lab: Least-Privilege REST Automation

**Scenario:** You need an inventory job to read repositories and a publisher job to upload into a hosted repository. Both jobs use separate credentials.

### A — API Discovery

1. Record the lab Nexus version/edition.
2. Open the API Reference or download `/service/rest/swagger.json`.
3. Locate the endpoints to list repositories and search assets.
4. Record method, path, query, response schema, and required privileges.
5. Do not call create/delete endpoints during discovery.

### B — Reader Role

1. Create a role containing only the read privileges needed for inventory.
2. Assign it to a test user/service account.
3. Call the list/search APIs.
4. Attempt to create/update/delete a repository and verify denial.
5. Save the statuses and responses.

### C — Publisher Role

1. Create a lab hosted repository.
2. Create a publisher role with only `add` permission on that repository and readback if needed.
3. Run the format-appropriate upload flow.
4. Attempt to publish to another repository and verify denial.
5. Attempt user/role administration APIs and verify denial.

### D — Tokens

If your Nexus edition/version supports Service Account Tokens:
1. Enable the realm per the guide.
2. Create a lab token with the appropriate reader or publisher role.
3. Store the token in the lab secret store.
4. Test Basic and Bearer where supported by the client/format.
5. Revoke the token and verify new requests receive `401`.
6. Record the audit event.

If your instance does not support this feature, use an organization-approved credential mechanism and document the limitation; never enable features in production just to finish a lab.

Results sheet:

```text
Nexus version / edition: _________________________________
API Reference version: ____________________________________
Automation name / owner: _________________________________
Principal / service account: ______________________________
Authentication method: ___________________________________
Token type / expiry (do not record token value): ___________
Endpoint + HTTP method: ___________________________________
Required privileges: ______________________________________
Assigned role: ____________________________________________
Positive test status: _____________________________________
Negative test status: _____________________________________
Pagination / retry behavior: ______________________________
Secret store reference: ___________________________________
Rotation / revoke owner: __________________________________
Audit evidence / review date: _____________________________
```

## 15. Self-Check Questions

1. How do AuthN and AuthZ differ in a REST request?
2. Why does using the API Reference of the exact Nexus instance matter?
3. How do `swagger.json` and Swagger UI differ in access permissions?
4. How do repository protocol URLs differ from REST management endpoints?
5. When should you use Basic versus when can you use Bearer?
6. Why does Base64 in Basic auth not replace TLS?
7. From which Nexus version were Service Account Tokens introduced according to current documentation?
8. How must `ServiceAccountRealm` be configured on a self-hosted instance?
9. Where does a service account token get its permissions?
10. Why must a token value be saved immediately upon creation?
11. Which REST endpoint manages service account tokens?
12. Why is repository read permission insufficient to create a new repository?
13. Where should you look up required privileges before coding?
14. Why does `POST` require attention to idempotency after a timeout?
15. How should pagination tokens be handled?
16. How do `401`, `403`, `404`, `409`, and `429` differ?
17. Why are negative tests necessary for a publisher?
18. What order should safe token rotation follow?

## 16. Official References

1. [Sonatype — Automation](https://help.sonatype.com/en/automation.html) — OpenAPI endpoint, Swagger UI, URL parsing, and Jetty 12.
2. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) — operations, schemas, parameters, and API permissions by version.
3. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html) — feature from Nexus 3.97.0, realm, Basic/Bearer, privileges, lifecycle, and format support.
4. [Sonatype — Authentication](https://help.sonatype.com/en/authentication.html) — authentication realms, anonymous, local/external authentication, and user tokens.
5. [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html) — repository and system privileges.
6. [Sonatype — Roles](https://help.sonatype.com/en/roles.html) — creating roles and attaching privileges.
7. [Sonatype — Securing Nexus Repository](https://help.sonatype.com/en/securing-nexus-repository-manager.html) — least privilege and securing Nexus.
8. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods and status codes.
9. [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — API contract specification.

> **Completion criteria:** Automation discovers the exact instance's API contract; authenticates over HTTPS with supported credentials/tokens; uses roles granting only privileges for the needed endpoints and repositories; passes positive/negative tests; handles pagination/retries accurately; and stores, rotates, revokes, and audits tokens without exposing them in source code or logs.