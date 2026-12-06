# Getting Started Guide: Authentication, Sandbox Environment, and Your First Call

> **Chapter:** Specifications and Documentation for Integration  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A partner has just received API documentation for a learning platform. They try opening the course-listing URL and get `401 Unauthorized`. To "test quickly," one teammate wants to embed an access token in the frontend, while another wants to switch straight to production because the sandbox has sparse data. A simple goal like "making the first API call" suddenly becomes a risk involving **authentication, authorization, environment selection, test data, and credential protection**.

A good getting-started guide walks integrators step by step through: **Where do I call? Under what identity? What am I permitted to do? How do I send the request? And what proves success?**

In the `INTEGRATION_API_FUNDAMENTALS` module, APIs are designed as **communication contracts between systems**: request–response, data, HTTP, errors, versioning, compatibility, security, reliability, and performance. Thus this lesson does not merely drop a single cURL command; it builds a repeatable, supportable workflow safe enough to scale from an initial read call to production.

**Convention:** all `example.test` domains, client IDs, tenants, course IDs, tokens, payloads, and responses here are **synthetic**. Sample endpoints **are not live services**, and illustrated credentials cannot be used. Real parameters and statuses must follow your API provider's contract.

Upon completing this lesson, you will be able to:

1. Read a quickstart and OpenAPI spec to locate **base URL, version, method, path, authentication, scopes, parameters, and response schema**.
2. Distinguish **authentication** from **authorization**, choosing API keys, OAuth client credentials, or authorization code + PKCE by consumer type.
3. Configure a **sandbox/test environment** isolated from production, protect credentials, and select the right tenant and seed data.
4. Send your **first GET** using HTTP, cURL, PowerShell, or backend JavaScript; verify status, `Content-Type`, JSON, and request IDs.
5. Diagnose common causes of `400`, `401`, `403`, `404`, `406`, `415`, `429`, and `5xx` without weakening security.
6. Progress to controlled test POSTs, distinguishing `201 Created` from `202 Accepted`, handling idempotency and uncertain outcomes on timeouts.
7. Prepare redacted support evidence, run negative tests, and evaluate production readiness criteria.

## 1. Defining a "Successful First API Call"

Getting HTTP `200` is a good start, yet does not prove **correct integration** if:
- The server returned JSON from a different version;
- The token holds excessive admin privileges;
- The response includes another tenant's data;
- The client mixed up sandbox with production;
- The consumer cannot parse the body or understand pagination;
- The tested endpoint triggers unannounced side effects.

A proper **first call** should be a **read-only GET**, targeting verifiable data (or confirming empty arrays are valid), using least-privilege permissions, and matching the documented schema.

Example:

```http
GET /v1/courses?limit=2 HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-Id: req_demo_001
Cache-Control: private, no-store

{
  "items": [
    {
      "courseId": "course_demo_101",
      "title": "API Fundamentals",
      "status": "PUBLISHED"
    }
  ],
  "nextCursor": null
}
```

In this example, `X-Request-Id` is a **custom API header**, not a mandatory HTTP header. Another system might use `traceparent`, `X-Correlation-Id`, or a `requestId` JSON field.

**Criteria:** receive the expected status, media type, schema, tenant, and permissions; leak no credentials; and be able to repeat or diagnose requests cleanly.

## 2. Onboarding Journey from Documentation to First Call

```mermaid
flowchart TD
    A[Read docs and pick API version] --> B[Select sandbox, tenant, synthetic data]
    B --> C[Pick auth flow for client type]
    C --> D[Receive credentials via secure channel]
    D --> E[Obtain token if required]
    E --> F[Send read-only GET with Accept and Authorization]
    F --> G{Status + schema + permissions valid?}
    G -->|No| H[Diagnose env, token, scope, HTTP, data]
    H --> I[Cross-check docs and request ID]
    I --> F
    G -->|Yes| J[Save redacted evidence]
    J --> K[Test pagination and controlled errors]
    K --> L[Assess sandbox POST and production readiness]
```

Each step has verifiable criteria. Never change base URL, token, scope, tenant, and HTTP method simultaneously in one test: if the outcome changes, you will not know **which factor caused it**.

## 3. Prerequisites: What Should You Request from the Provider?

| Category | Required information | What breaks if missing |
| --- | --- | --- |
| **Documentation** | Quickstart, versioned OpenAPI/reference, changelog. | Guessing paths, fields, or behavior. |
| **Environments** | Sandbox & production base URLs, regions, data isolation. | Calling wrong environment or touching live data. |
| **Authentication** | API key/Bearer/OAuth flow, token URL, client registration. | `401`, leaked secrets, or wrong grant type. |
| **Permissions** | Scopes, roles, tenant/resource grants. | `403` despite seemingly valid tokens. |
| **First endpoint** | Method, path, headers, query, expected response. | Confusing HTTP errors with empty results. |
| **Fixtures** | Test tenant, sample course IDs, reset policy. | Guessing IDs or using production records. |
| **Networking** | HTTPS/TLS, firewall/IP allowlists/mTLS if applicable. | Connection failures before HTTP. |
| **Limits** | Request timeouts, rates/quotas, pagination, retries. | Overloading or unsafe retries. |
| **Support** | Support channels, request IDs/error codes, owners. | Unable to reproduce errors. |

Not every API uses OAuth, IP allowlists, webhooks, or dedicated sandboxes. Documentation must state **what is supported**, rather than letting consumers assume.

### 3.1. Secret-Free Configuration Template

```yaml
integration:
  provider: Example Learning API
  environment: sandbox
  version: v1
  api_base_url: https://sandbox.api.example.test
  auth_base_url: https://sandbox.auth.example.test
  authentication:
    scheme: oauth2-client-credentials
    required_scope: courses:read
  tenant:
    source: provider-assigned-context
  first_call:
    method: GET
    path: /v1/courses
    limit: 2
    success_status: 200
  data: synthetic-only
  credential_source: approved-secret-manager
```

Never place real `client_secret`s, API keys, or access tokens into shared YAML, documentation, source code, or commit history.

## 4. Using the API Contract as a Map

To invoke an endpoint correctly, read:

1. **`servers`/base URL:** host, HTTPS scheme, base path, and environment.
2. **API version:** `/v1` in the URL, version header, or media type per provider convention.
3. **`paths` and HTTP method:** `GET` differs from `POST` even on the same path.
4. **Authentication scheme:** where and how credentials are transmitted.
5. **Required scopes:** action-level rights; tenant/resource checks still apply.
6. **Parameters:** path, query, header, defaults, bounds, and nullability.
7. **`requestBody`:** media type, fields, validation, enums, date/time formats.
8. **`responses`:** statuses, headers, schemas, paging, and error payloads.
9. **Behavioral notes:** caching, consistency, async flows, retries, idempotency.
10. **Rate limits and support:** quotas and request IDs.

**OpenAPI is a descriptive contract, not a policy enforcer.** A server can diverge from its spec; catch discrepancies with contract tests rather than silently working around them.

### 4.1. Match the Version Before Initializing an SDK

If the server returns v2 with `status: "ISSUED"` while your v1 SDK expects `issued: true`, that is a **contract version mismatch**, not a network bug. Never infer from an SDK release `4.2.0` that the API uses `/v4`; SDK and API lifecycles are independent.

## 5. Distinguishing Authentication and Authorization

**Authentication:** verifies the caller's identity using valid credentials.  
**Authorization:** decides whether that caller may perform this action on this resource, in this tenant and state.

| State | Example | Typical behavior |
| --- | --- | --- |
| Missing credential | No `Authorization` header. | `401` if endpoint requires auth. |
| Invalid/expired token | Wrong issuer/audience or expired. | `401` per auth contract. |
| Valid token, missing scope | Token holds `courses:read`, calls issue certificate. | `403` or permission error per policy. |
| Valid scope, wrong tenant | Tenant A caller requests Tenant B's course. | `403/404` to hide existence per policy. |
| Authorized, resource absent | Course ID does not exist. | `404` per contract. |
| Authorized, invalid query | `limit=999999` exceeds maximum. | `400/422` per error contract. |

**A valid token never grants blanket access across the whole system.** Scopes and object/tenant policies are independent gates. Never trust a `tenantId` passed by the request as proof of permission.

## 6. Choosing Authentication by Client Type

| Mechanism | Typical use case | Key considerations |
| --- | --- | --- |
| **API key** | Simple B2B or service-to-service integrations. | Scoped, rotated, never embedded in frontend, HTTPS only. |
| **Bearer access token** | Resource server accepts tokens from clients. | Token is a credential; keep out of URLs and logs. |
| **OAuth 2.0 client credentials** | Confidential backend acting under application identity. | Does not represent end users; needs proper audience/scopes. |
| **OAuth 2.0 authorization code + PKCE** | Apps acting on behalf of end users. | Uses user login/consent, PKCE, `state`, exact `redirect_uri`. |
| **mTLS / request signing** | High-assurance B2B APIs. | Private key/cert management, replay defense, proxy termination. |
| **Session cookies** | Browser-based applications. | Requires CSRF defense, cookie flags, CORS, session lifecycle. |

Use the mechanism **published by the provider for that operation**, rather than testing random credentials. If an endpoint requires OAuth Bearer tokens, sending an unsupported API key will still return `401`.

### 6.1. Illustrative API Key

```http
GET /v1/partner/catalog HTTP/1.1
Host: sandbox.api.example.test
X-API-Key: SANDBOX_KEY_REDACTED
Accept: application/json
```

`X-API-Key` is an **illustrative custom header**. Real APIs may use a different header name or not support API keys.

### 6.2. Illustrative Bearer Token

```http
GET /v1/courses?limit=2 HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_ACCESS_TOKEN_REDACTED
Accept: application/json
```

Anyone holding a bearer token can wield its permissions, so never log it, paste it into chat/tickets, or send it over unencrypted HTTP.

## 7. OAuth 2.0 Client Credentials for Backend-to-Backend

If an LMS backend syncs a course catalog under **application identity**, the provider may support `client_credentials`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Partner Backend
    participant AS as Authorization Server
    participant RS as Learning API
    C->>AS: POST token (client credentials + client auth)
    AS-->>C: access_token, token_type, expires_in
    C->>RS: GET courses + Authorization: Bearer token
    RS->>RS: Validate token and check scope/tenant
    RS-->>C: 200 JSON or auth/policy error
```

Protocol-level token request example:

```http
POST /oauth2/token HTTP/1.1
Host: sandbox.auth.example.test
Authorization: Basic REDACTED_CLIENT_AUTHENTICATION
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=courses%3Aread
```

`Basic` here is one provider-supported client auth method; Base64 is **not** encryption and must run over TLS. Providers may alternatively require `private_key_jwt`, mTLS, or other mechanisms. Never guess a token endpoint by appending `/token` to the API base URL unless documented.

Illustrative token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "SANDBOX_TOKEN_REDACTED",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "courses:read"
}
```

- `token_type` shows how to present the token.
- `expires_in` is typically remaining validity in seconds per the token response.
- `scope` reflects granted scopes, which may differ from what was requested.
- Tokens may be JWTs or opaque strings. Clients must never modify claims or forge tokens.
- Client credentials **do not require refresh tokens**; request a new token via client authentication when needed.

### 7.1. Having the Scope Can Still Return `403`

`courses:read` is just one check. The resource server may also verify tenant membership, object-level permissions, course visibility, and service tier.

### 7.2. Do Not Impersonate End Users with Client Credentials

An endpoint returning personal certificates may require **end-user authorization**. Backends must never treat client credentials as license to pass arbitrary `learnerId` parameters to view anyone's records.

## 8. OAuth Authorization Code + PKCE When End Users Are Involved

Web and mobile apps acting on behalf of users typically need the **authorization code flow with PKCE** when supported:

1. Client generates a random `code_verifier`, `code_challenge`, and `state` to bind the flow.
2. Redirects the user to the authorization endpoint via an appropriate browser mechanism.
3. Authorization server authenticates the user and obtains consent.
4. Redirects back to the registered `redirect_uri` with `code` and `state`.
5. Client verifies `state` and exchanges the code for tokens using `code_verifier`.
6. Calls the API with the access token under granted scopes and audience.

`PKCE` protects the authorization code exchange, yet does not make access tokens safe to log. In public SPA/mobile clients, **never embed long-lived client secrets**; they cannot be kept confidential. Confidential backends can authenticate using provider-approved methods.

### 8.1. When Not to Use a User Flow

A nightly batch job at 2:00 AM syncing an organization's own catalog usually fits client credentials better if no end-user identity is needed. Pick flows by **who is authorizing whom**, not by whichever command is easiest in cURL.

## 9. Sandbox and Production Must Stay Isolated in Configuration

Suppose a provider publishes:

| Attribute | Sandbox (hypothetical) | Production (hypothetical) |
| --- | --- | --- |
| API URL | `https://sandbox.api.example.test` | `https://api.example.test` |
| Auth URL | `https://sandbox.auth.example.test` | `https://auth.example.test` |
| Client registration | Separate sandbox client | Separate production client |
| Data | Synthetic/seeded; may reset | Real business data |
| Issuer/audience | Sandbox-scoped | Production-scoped |
| Quotas | Testing caps | Production contract limits |
| Callbacks/webhooks | Test callbacks or mocks | Registered production callbacks |
| Side effects | Per sandbox policy | May incur real effects or charges |

Never assume sandboxes are always free or **incapable** of firing real SMS, emails, transactions, or webhooks. Some test environments talk to real upstream providers or callbacks. Always read simulation and limit policies.

### 9.1. Crucial Invariants

- Sandbox tokens/secrets must never work against production.
- Production secrets must never be sent to sandbox.
- Sandboxes must have no access to production data.
- Test scripts must **never fall back to production** when an environment variable is unset.
- Never copy real learner personal data into sandbox unless explicitly authorized.
- Never disable TLS hostname or certificate validation for sandbox.
- Region, tenant, and organization must match the environment and data residency rules.

### 9.2. Config Files Hold Only Non-Sensitive Settings

```yaml
api:
  environment: sandbox
  base_url: https://sandbox.api.example.test
  auth_url: https://sandbox.auth.example.test
  version: v1
  timeout_ms: 10000
  credential_source: secret-manager
```

Fetch real credentials from your organization's secret manager, never from shared config files.

## 10. Preparing Synthetic Test Data with Right Permissions and Scopes

A first `GET` might return:

```json
{
  "items": [
    {
      "courseId": "course_demo_101",
      "title": "API Fundamentals",
      "status": "PUBLISHED"
    }
  ],
  "nextCursor": null
}
```

If that tenant currently has no visible courses, it may return:

```json
{
  "items": [],
  "nextCursor": null
}
```

**An empty array is not automatically an error.** It may mean filters matched nothing, seed data was not loaded, or permissions expose only a subset. Never "fix" it by grabbing an admin token or probing another tenant's IDs. Use fixtures published by the provider.

### 10.1. Choose a Low-Risk First Endpoint

A good starting point is `GET /v1/courses?limit=2` with `courses:read`. Never use `POST /payments/refunds`, `DELETE /users`, or `POST /notifications/send` as your initial connectivity check.

## 11. Managing Secrets from the Start

Information that must stay protected includes:
- API keys;
- OAuth client secrets;
- Access and refresh tokens;
- mTLS private keys;
- Cookies and session tokens;
- Webhook signing secrets;
- Signed URLs granting resource access.

Keep them out of:
- Source code and commit history;
- URL query strings;
- Documentation guides and copy-paste snippets;
- Support tickets and screenshots;
- Logs, traces, and metrics;
- Frontend bundles or mobile binaries (for confidential secrets).

Environment variables are convenient yet **are not a secret vault on their own**; they can leak via process inspection, shell history, or CI logs. Use a secret manager with least-privilege scoping per environment.

### 11.1. Rotation and Revocation

Know who can rotate secrets, overlap windows between old and new secrets, revocation procedures, leak incident response, and auditing. If a secret leaks, **removing it from a README is insufficient**: revoke/rotate it and audit impact.

## 12. The First HTTP GET Request

```http
GET /v1/courses?limit=2 HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_ACCESS_TOKEN_REDACTED
Accept: application/json
User-Agent: example-learning-client/1.0
```

Breakdown:

| Component | Role | Common mistakes |
| --- | --- | --- |
| `GET` | Method to retrieve resources. | Sending POST to a GET-only route. |
| `/v1/courses` | Path and API version. | Reading v2 docs while calling v1. |
| `limit=2` | Bounded query parameter. | Misspelled param name or exceeding maximum. |
| `Host` | Sandbox domain. | Hitting production or wrong region. |
| `Authorization` | Bearer token from the right flow. | Expired, mismatched issuer/audience. |
| `Accept` | Desired JSON response format. | Requesting an unsupported media type. |
| `User-Agent` | Client identifier per policy. | Treating it as authentication proof. |

For a standard bodyless GET, **you do not need `Content-Type: application/json`**. `Accept` states **what the client wants to receive**, whereas `Content-Type` describes **the request body being sent** when a body exists.

### 12.1. Inspecting the Response

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-Id: req_demo_002
Cache-Control: private, no-store

{
  "items": [
    {
      "courseId": "course_demo_101",
      "title": "API Fundamentals",
      "status": "PUBLISHED"
    }
  ],
  "nextCursor": null
}
```

`200` confirms the read succeeded. Verify:
- `Content-Type` and schema;
- `items` is an array with documented fields/enums;
- `nextCursor` matches the contract;
- No other tenant's data appears;
- `X-Request-Id` if supported by the provider;
- No caching headers allowing cross-user leakage.

Never rely on JSON object key ordering. Never assume `200` always carries a JSON body: `204 No Content` and other statuses need dedicated handling per contract.

## 13. Running Your First cURL Safely

Ensure these variables come from an approved source beforehand:
- `API_BASE_URL` = verified sandbox API URL.
- `ACCESS_TOKEN` = valid token managed securely.

Bash-style shell example:

```bash
# Never print the ACCESS_TOKEN value.
test -n "$API_BASE_URL" || {
  echo "Missing API_BASE_URL" >&2
  exit 1
}
test -n "$ACCESS_TOKEN" || {
  echo "Missing ACCESS_TOKEN" >&2
  exit 1
}

curl --request GET \
  --url "$API_BASE_URL/v1/courses?limit=2" \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header "Accept: application/json" \
  --include \
  --show-error
```

`--include` prints status and headers alongside the body. `--show-error` surfaces transport errors. **cURL can exit with code `0` even on HTTP `401/403/500`**, depending on flags; inspect the HTTP status or use `--fail-with-body` if supported by your cURL version.

### 13.1. Guard the Target Environment Before Calling

Serious scripts should enforce an **environment allowlist** and refuse to run if the base URL is unrecognized. Never default `API_BASE_URL` to production when unset.

### 13.2. Avoid Leaking Secrets into Support Output

Verbose cURL traces expose headers and sensitive data. Only share **redacted** logs with support—stripping `Authorization`, cookies, raw PII, and client secrets.

## 14. PowerShell on Windows: `curl.exe` Differs from the `curl` Alias

In Windows PowerShell 5.1, `curl` is an alias for `Invoke-WebRequest`, not the cURL CLI. If docs show standard cURL flags, invoke `curl.exe` explicitly when installed.

PowerShell single-command example:

```powershell
$apiBase = $env:API_BASE_URL
$token = $env:ACCESS_TOKEN
if ([string]::IsNullOrWhiteSpace($apiBase)) { throw "Missing API_BASE_URL" }
if ([string]::IsNullOrWhiteSpace($token)) { throw "Missing ACCESS_TOKEN" }
if ($apiBase -ne "https://sandbox.api.example.test") {
  throw "Refusing an unapproved target environment"
}
curl.exe --request GET --url "$apiBase/v1/courses?limit=2" --header "Authorization: Bearer $token" --header "Accept: application/json" --include --show-error
```

The domain in this check is **synthetic**; real integrations configure allowlists from the provider per environment.

Or using PowerShell cmdlets:

```powershell
$headers = @{
  Authorization = "Bearer $env:ACCESS_TOKEN"
  Accept = "application/json"
}
$result = Invoke-RestMethod -Method Get -Uri "$env:API_BASE_URL/v1/courses?limit=2" -Headers $headers
$result.items | Select-Object courseId, title, status
```

Non-2xx error handling and status/header extraction from `Invoke-RestMethod` vary across PowerShell versions; handle exceptions or use `Invoke-WebRequest` when full diagnostic headers are needed.

## 15. Backend JavaScript Client: Sending and Checking Responses

**Backend Node.js** example using global `fetch` and `AbortSignal.timeout`, reading tokens securely from the environment—never embed client secrets in browser frontends:

```js
const apiBase = process.env.API_BASE_URL;
const token = process.env.ACCESS_TOKEN;
const sandboxAllowlist = ["https://sandbox.api.example.test"];

async function listCourses() {
  if (!apiBase || !token) throw new Error("Missing API configuration");
  if (!sandboxAllowlist.includes(apiBase)) {
    throw new Error("Unapproved environment");
  }

  const url = new URL("/v1/courses", apiBase);
  url.searchParams.set("limit", "2");

  const response = await fetch(url, {
    method: "GET",
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json"
    },
    signal: AbortSignal.timeout(10_000)
  });

  const requestId = response.headers.get("x-request-id");
  const contentType = response.headers.get("content-type") || "";
  const raw = await response.text();

  let body = null;
  if (raw.length > 0 && contentType.includes("json")) {
    try {
      body = JSON.parse(raw);
    } catch {
      throw new Error("Invalid response JSON; requestId=" + requestId);
    }
  }

  if (!response.ok) {
    const code = body?.code || "HTTP_ERROR";
    throw new Error(
      "API failure: " + response.status +
      ", code=" + code + ", requestId=" + requestId
    );
  }

  if (!body || !Array.isArray(body.items)) {
    throw new Error("Unexpected courses schema; requestId=" + requestId);
  }
  return { items: body.items, nextCursor: body.nextCursor ?? null };
}
```

This is **illustrative**. It omits token refresh, per-operation monitoring, backoff, full schema validation, strict media-type parsing, retry policies, and `AbortError` differentiation. In production, use an approved SDK/client and never log tokens or raw PII bodies.

### 15.1. Do Not Parse Every `2xx` as JSON

`204` has no body; `304` relates to conditional caching; download endpoints can emit PDFs or binary streams. Parsers must check **status and media type** before parsing.

### 15.2. Do Not Mistake Sample Code for a Live API

These commands will fail against `example.test` and `REDACTED` tokens. Use your provider's **official** sandbox and credentials.

## 16. How Authentication and Permissions Flow Along the Request Path

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant A as Resource Server
    participant P as Authorization / Policy
    participant DB as Data Store
    C->>G: GET + Bearer token
    G->>A: Route to API version/environment
    A->>P: Validate token issuer/audience/expiry/scope
    P-->>A: Verified principal and claims
    A->>P: Check action, tenant, resource
    P-->>A: Permit/Deny
    alt Permit
        A->>DB: Query scoped to tenant/resource
        DB-->>A: Authorized data
        A-->>C: 200 + JSON
    else Deny
        A-->>C: 401/403/404 per policy
    end
```

Even when a gateway validates tokens, the resource server must enforce **object-level authorization**, tenant isolation, field-level privacy, and resource state checks. Never accept an arbitrary `tenantId` from query/headers as proof of access.

## 17. Reading OpenAPI to Determine Valid Requests

An **abbreviated, synthetic** spec illustrating how a provider documents the first call:

```yaml
openapi: 3.1.0
info:
  title: Example Learning API
  version: 1.0.0
servers:
  - url: https://sandbox.api.example.test
    description: Sandbox, synthetic data
  - url: https://api.example.test
    description: Production
paths:
  /v1/courses:
    get:
      operationId: listCourses
      summary: Read accessible courses
      security:
        - ClientCredentials:
            - courses:read
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Paginated list of courses
          headers:
            X-Request-Id:
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [items, nextCursor]
                properties:
                  items:
                    type: array
                    items:
                      type: object
                      required: [courseId, title, status]
                      properties:
                        courseId: {type: string}
                        title: {type: string}
                        status:
                          type: string
                          enum: [DRAFT, PUBLISHED, ARCHIVED]
                  nextCursor:
                    type:
                      - string
                      - "null"
        "400":
          description: Invalid query
        "401":
          description: Missing or invalid credential
        "403":
          description: Insufficient permission
        "429":
          description: Rate limit exceeded
components:
  securitySchemes:
    ClientCredentials:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://sandbox.auth.example.test/oauth2/token
          scopes:
            courses:read: Read courses within granted scope
```

### 17.1. Finding the Right Details in the Spec

- `servers[].url`: base URL list; pick the right environment and never mix tokens across them.
- `paths./v1/courses.get`: endpoint, method, operation ID, summary.
- `security`: OAuth client credentials and `courses:read` scope.
- `components.securitySchemes`: token issuance mechanism and `tokenUrl`.
- `parameters`: `limit`/`cursor` with bounds and default.
- `responses.200.content.application/json`: response body and schema.
- `responses.401`/`403`/`429`: error branches clients must handle.
- `info.version` is the **specification document version**, not necessarily the API major URL path.

### 17.2. Specs Do Not Replace Sandbox Testing

OpenAPI does not guarantee:
- Seeded courses exist in sandbox;
- Your token has tenant permissions;
- Quotas and latencies match production;
- All live responses match the schema;
- Returned data actually enforces object-level authorization.

Your first call tests both **consumer config** and potential **provider contract drift**. Record discrepancies safely rather than loosening parsers blindly to accept unexpected shapes.

## 18. Distinguishing HTTP Errors to Fix the Right Issue

| HTTP status | Likely causes | First thing to check |
| --- | --- | --- |
| **`400 Bad Request`** | Query/header/body violates syntax contract. | Types, bounds, defaults, required fields. |
| **`401 Unauthorized`** | Missing, invalid, or expired credential. | Auth scheme, token source, issuer/audience/expiry. |
| **`403 Forbidden`** | Caller lacks permission for action/resource. | Scopes, roles, tenant, object ownership. |
| **`404 Not Found`** | Wrong path/version/ID or hidden resource. | Base URL, route, tenant, permissions, test fixtures. |
| **`405 Method Not Allowed`** | Method unsupported on URI. | Confirm GET/POST/PATCH matches OpenAPI. |
| **`406 Not Acceptable`** | Response media type cannot satisfy `Accept`. | `Accept`/version/format. |
| **`409 Conflict`** | Business state or idempotency conflict. | Business state or duplicate intent. |
| **`412 Precondition Failed`** | `If-Match` or precondition unmet. | Representation ETag / concurrent edit. |
| **`415 Unsupported Media Type`** | Server rejects request `Content-Type`. | `Content-Type` / encoding. |
| **`422 Unprocessable Content`** | Valid syntax failing semantic constraints. | Business validation per API rules. |
| **`429 Too Many Requests`** | Rate/quota/concurrency limit hit. | `Retry-After` and granted quota. |
| **`500 Internal Server Error`** | Internal server failure. | Request ID, provider support. |
| **`502 Bad Gateway`** | Gateway received invalid upstream response. | Dependency/gateway health. |
| **`503 Service Unavailable`** | Provider temporarily unavailable. | Service health / overload. |
| **`504 Gateway Timeout`** | Gateway timed out waiting for upstream. | Deadlines and uncertain POST outcomes. |

**This is a diagnostic guide, not a guarantee every API maps every failure to one fixed code.** Providers should publish consistent taxonomies; consumers follow API-specific docs.

### 18.1. `401`: Fix Authentication Without Weakening Security

Bearer challenge example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="learning-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://sandbox.api.example.test/problems/invalid-token",
  "title": "Authentication failed",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN",
  "requestId": "req_demo_401"
}
```

Check:
1. Is `Authorization: Bearer ...` formatted and sent properly?
2. Is the token still within its validity window?
3. Do issuer and audience match this sandbox?
4. Do token type and scheme match the provider?
5. Was the credential revoked or rotated?
6. Did a proxy or client middleware strip the header?

Never paste live tokens into support tickets to "let support test it," disable TLS, or skip token validation.

### 18.2. `403`: Check Both Scopes and Tenant/Resource Grants

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://sandbox.api.example.test/problems/forbidden",
  "title": "Insufficient permission",
  "status": 403,
  "code": "INSUFFICIENT_PERMISSION",
  "requestId": "req_demo_403"
}
```

A token carrying `courses:read` still cannot read another tenant's course. When authenticated callers lack permissions, **fetching an identical new token will not fix the error**. Check client registration, scope grants, tenant membership, object ownership, and resource state.

### 18.3. `404`: Do Not Probe Unauthorized IDs

APIs return `404` when resources do not exist **or** to conceal existence of unauthorized resources. Verify route/version and official fixture IDs against valid permissions rather than brute-forcing IDs.

## 19. JSON Responses, Metadata, and Business Errors

Example response payload:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-Id: req_demo_012
Cache-Control: private, no-store

{
  "items": [],
  "nextCursor": null
}
```

Clients should check:
- **Status:** `200` confirms the read request succeeded.
- **Content-Type:** server returned a format matching `Accept`.
- **Schema:** `items` is an array; cursor nullability matches contract.
- **Business meaning:** `items=[]` is valid in several scenarios.
- **Permissions:** returned items stay within caller scope.
- **Metadata:** request ID and rate-limit headers if provided.
- **Caching:** honor `Cache-Control` for private data.

### 19.1. Never Rely on JSON Field Order

JSON objects must never be parsed by fixed field position. Read by field name, check types, and handle optional/`null` fields per contract.

### 19.2. `application/problem+json` Differs from Success Responses

Error responses may use Problem Details with `type`, `title`, `status`, `detail`, and extensions like `code`/`requestId`. Never attempt to parse `401/403` bodies as `CourseList`, and never log raw error bodies containing private info.

### 19.3. Watch Out for HTTP `204` and `304`

`204 No Content` has no body. `304 Not Modified` pertains to conditional caching. An HTTP client unconditionally calling `response.json()` on either will throw; that is a client bug, not an auth failure.

## 20. Moving from GET to Controlled Sandbox POSTs

Once your first GET succeeds, you can test a **sandbox write operation** when granted write permissions, fixtures, and cleanup policies.

Example certificate issuance request:

```http
POST /v1/certificate-requests HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_ISSUE_TOKEN_REDACTED
Content-Type: application/json
Accept: application/json
Idempotency-Key: demo-cert-cmp-8245-01

{
  "completionAttemptId": "cmp_demo_8245",
  "templateId": "tmpl_demo_1"
}
```

Hypothetical response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/certificate-requests/cerq_demo_8245
X-Request-Id: req_demo_202
Cache-Control: no-store

{
  "operationId": "cerq_demo_8245",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/certificate-requests/cerq_demo_8245"
}
```

**`202` does not mean the certificate was issued**: it confirms only that the request was accepted for processing per contract. If an API creates a resource immediately, `201 Created` may fit better. Choose status by **completion point**, not simply because the method is POST.

### 20.1. Why Is an Idempotency Key Necessary?

Suppose the server accepted the POST, yet the response dropped on the network. The consumer does not know whether the operation was recorded. When retrying **the same intent**:
- Keep **the same key** within the provider's retention and scope.
- Never mint a fresh key simply because of a timeout.
- Never reuse an old key for a **different** intent.
- Reusing a key with a different payload should trigger a clear conflict policy.
- Persist the operation/business ID once received.

`Idempotency-Key` is a common header name, yet **behavior is not identical across all providers**; follow your contract on TTL, scope, deduplication, and payload fingerprinting.

### 20.2. Verify Before Sending Your First POST

- Token carries write/issuance scopes, not just `courses:read`.
- Tenant, attempt, and template IDs are authorized synthetic test data.
- Operation will not send real emails/SMS/notifications unintentionally.
- Quotas, rate limits, and cleanup/retention rules are understood.
- A lookup/reconciliation path exists if the response drops.
- Caller has read permission for the operation status/result.
- Retries are bounded on failures.

## 21. Interpreting Asynchronous Operation Statuses

Poll the operation at its provided URL:

```http
GET /v1/certificate-requests/cerq_demo_8245 HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_ACCESS_TOKEN_REDACTED
Accept: application/json
```

Terminal success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "cerq_demo_8245",
  "processingStatus": "SUCCEEDED",
  "result": {
    "certificateId": "cert_demo_8245",
    "href": "/v1/certificates/cert_demo_8245"
  }
}
```

Distinguish two layers of success:
- `HTTP 200`: reading **the operation status** succeeded.
- `processingStatus=SUCCEEDED`: the background job reached its **provider-defined terminal success state**.

If the response is `200` with `processingStatus=FAILED`, the business task **failed**. While `PENDING`/`RUNNING`, keep waiting per contract rather than reporting the certificate issued.

### 21.1. Bounded Polling

- Honor suggested polling intervals or `Retry-After` where meaningful.
- Apply backoff/jitter and an overall deadline.
- Distinguish `429`, `503` from `401`/`403`.
- Stop once a terminal state is reached.
- Reaching the polling deadline means **outcome unknown**, not guaranteed failure.
- Never resend the original POST simply because status is still `PENDING`.

If webhooks exist, verify signatures and deduplicate; webhooks arrive as **separate HTTP requests** from the provider, not the response to the initial POST. Keep a `GET` status endpoint to reconcile missed webhooks.

## 22. First Collection Call and Pagination

A list GET may return:

```json
{
  "items": [
    {"courseId": "course_demo_101", "title": "API Fundamentals"}
  ],
  "nextCursor": "opaque_demo_cursor"
}
```

Next page:

```http
GET /v1/courses?limit=2&cursor=opaque_demo_cursor HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_ACCESS_TOKEN_REDACTED
Accept: application/json
```

Rules:
- Treat cursors as **opaque** if the contract says so; never decode or edit them.
- Keep filters, sort, and tenant context consistent per provider rules.
- Never treat cursors as authorization credentials.
- Respect maximum page sizes; never demand unbounded "all" pages.
- Eventual collections can shift during traversal; cursors do not guarantee snapshots.
- `nextCursor=null` and an omitted field are equivalent only if the schema defines them so.

An initial quickstart may inspect a single page; full synchronization must follow pagination and consistency contracts.

## 23. Token and Permission Lifecycles: Failures Happen After the First Call

Common scenarios:
- Token expires;
- Credentials get rotated or revoked;
- Clients cache stale tokens across deployments;
- Issuer/audience mismatches when switching regions/environments;
- Tenant permissions are revoked;
- Clock skew causes premature or late expiry checks;
- Concurrent requests trigger a token-refresh stampede.

### 23.1. Handling Guidelines

1. Track `expires_in` or published expiry rules.
2. Refresh/reacquire tokens early with a margin for clock skew and network latency.
3. For client credentials, request a fresh token via the token endpoint; **never assume refresh tokens exist**.
4. Coalesce concurrent refresh requests behind a safe token cache.
5. Never infinitely retry `401` with the same rejected credential.
6. When a scope or tenant grant is revoked, **never** reuse stale cached permits to bypass access controls.
7. Log failure categories safely without recording raw tokens or sensitive credential metadata.

### 23.2. Low-Privilege Tokens Still Require Protection

A token holding only `courses:read` can still expose private organizational catalogs. Never treat read-only tokens as "safe to ignore."

## 24. Rate Limits, Retries, and Timeouts

Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3

{
  "type": "https://sandbox.api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED"
}
```

`Retry-After: 3` hints waiting (in seconds) per HTTP semantics; it **does not guarantee** requests after three seconds will succeed. Consumers need:
- Retry budgets and total deadlines;
- Exponential backoff with jitter where appropriate;
- Concurrency caps;
- Separation of non-retryable errors (`401` without refresh capability, `403`, validation `400/422`) from transient ones;
- Idempotency checks on write attempts.

### 24.1. Timeouts After GET vs Timeouts After POST Differ

Read-only GETs are typically safer to retry under HTTP semantics and infrastructure conditions, whereas side-effecting POSTs may **have already committed** before the client timed out.

`502`/`503`/`504` or connection resets after POST never prove rollback. Reconcile by idempotency key, operation ID, or business ID before issuing a new command.

### 24.2. Never Turn a Quickstart into a Load Test

A single valid GET proves connectivity, auth, and schema. Never blast thousands of requests per second just to "make sure the API works"; load testing requires dedicated plans, authorized environments, and safety gates.

## 25. DNS, TLS, Proxy, and CORS Errors Are Distinct Layers

Failures can happen **before any HTTP response arrives**:
- DNS fails to resolve the host;
- Connection refused;
- TLS certificate validation fails;
- Proxy blocks or rejects auth;
- Connection reset;
- Network timeout before response headers.

### 25.1. Diagnostic Order

1. Verify base URL and region.
2. Check DNS, VPN, firewall, and provider IP allowlists.
3. Verify HTTPS/TLS hostname and certificate trust chain.
4. If mTLS is required, verify client certificate/key and scope.
5. Check proxy forwarding headers and credentials.
6. Once transport succeeds, debug tokens and authorization.
7. Capture **redacted** errors and request IDs, then escalate via the right channel.

**Never use `curl --insecure`/`-k` to bypass certificate errors** in standard workflows. Disabling server verification exposes bearer tokens and secrets to spoofed endpoints. If sandbox uses an internal CA, configure the official trust store/CA bundle.

### 25.2. CORS Applies Only in Browser Contexts

A backend calling an API via cURL or Node.js is not blocked by the **browser same-origin policy**. If cURL works while an SPA hits CORS errors, check:
- Does `Access-Control-Allow-Origin` match the allowed origin?
- Are preflight methods and headers permitted?
- Are `Authorization` and custom version headers allowed?
- Are credential modes, cookie flags, and CSRF defenses configured properly for sessions?
- Avoid wildcards alongside credentialed requests.

Never enable wildcard CORS or disable authentication just to "make the browser work."

## 26. Sandbox Mocks Have Limits: One `200` GET Is Not Production Readiness

Sandboxes often:
- Return fixed seed data or mock responses;
- Reset data periodically;
- Omit real webhook delivery;
- Skip real certificate-signing workers;
- Enforce lower or different quotas than production;
- Skip full external provider validations;
- Include endpoints that still trigger real side effects per policy.

### 26.1. What Does a `200` Result Prove?

A schema-valid `200` GET proves your **sandbox first-call configuration** works for that identity, tenant, and fixture. It **does not prove**:
- Production tokens, issuers, audiences, and IAM are ready;
- Production DNS, firewalls, and regions are configured;
- Production quotas suffice;
- PII handling meets compliance;
- Async workflows, webhooks, and real load work;
- Your SDK handles all statuses, errors, and edge cases.

### 26.2. Quickstarts Must Document Sandbox Boundaries

Providers should clearly document seed data, mocked actions, reset schedules, retention, quotas, and troubleshooting. Consumers must never assume the "sandbox" label guarantees SMS, refunds, or user deletions are harmless.

## 27. Secret-Free Evidence Packs for Support

A helpful support ticket can include:

```json
{
  "environment": "sandbox",
  "apiVersion": "v1",
  "method": "GET",
  "routeTemplate": "/v1/courses",
  "queryShape": "limit=2",
  "utcObservedAt": "2026-11-27T08:00:00Z",
  "httpStatus": 403,
  "errorCode": "INSUFFICIENT_PERMISSION",
  "requestId": "req_demo_403",
  "authMethod": "oauth2-client-credentials",
  "clientCategory": "backend-service",
  "expected": "200 for an authorized tenant",
  "actual": "403 from sandbox resource server"
}
```

Never attach to tickets:
- `Authorization` headers, access tokens, client secrets, or API keys;
- Cookies or session IDs;
- Raw learner PII;
- Private keys or certificates;
- Full signed download URLs;
- Other tenants' data.

### 27.1. Request ID Is Not Operation ID

- **Request ID:** identifies a single HTTP attempt for log tracing.
- **Idempotency key:** ties retries of the same intent together per policy.
- **Operation ID:** identifies an accepted long-running job with business state.

When a POST times out, the request ID helps trace **that HTTP attempt**, yet cannot confirm whether the business operation committed without further reconciliation.

### 27.2. When Docs and Runtime Disagree

Record the OpenAPI/spec version, route/method, environment, non-sensitive headers, status, schema summary, timestamp, and request ID. Providers should fix **contract drift**; consumers must not silently relax validation on financial, credential, or permission-sensitive flows.

## 28. Example Walkthrough: LMS Partner Calling Courses API

**Hypothetical scenario:** an LMS backend needs to sync courses belonging to an authorized tenant.

Provider publishes:
- Sandbox API: `https://sandbox.api.example.test`.
- Sandbox OAuth: `https://sandbox.auth.example.test/oauth2/token`.
- API contract: `v1` in URL.
- Client type: confidential backend.
- OAuth grant: `client_credentials`.
- Scope: `courses:read`.
- First endpoint: `GET /v1/courses?limit=2`.
- Response: JSON `items` and `nextCursor`.
- Tenant ID: `tenant_demo_a` bound server-side via verified permissions.
- Error body includes `code` and `requestId`.

### 28.1. Correct Sequence

1. Read docs and verify version and environment.
2. Register sandbox client with `courses:read` in the test tenant.
3. Store the client secret in a secret vault.
4. Fetch a Bearer token from the sandbox issuer.
5. Send GET with `Accept: application/json`.
6. Receive `200`, parse `items`, verify schema and tenant scope.
7. Log status, request ID, and duration—without logging the token.
8. Test expired-token and missing-scope error paths if permitted.
9. Test pagination and empty-data cases.
10. With evidence verified, build the SDK wrapper and separate production readiness checks.

### 28.2. Hitting `401` First

Consumer accidentally sent a production-issuer token to sandbox. The resource server rejects it on issuer/audience mismatch. Never "fix" this by disabling audience checks; obtain a properly registered sandbox token.

### 28.3. Hitting `403` Next

Valid token holds `courses:read`, yet the client was not granted access to `tenant_demo_a`. Request proper tenant authorization; never escalate to blanket admin scopes.

### 28.4. Receiving `200` with an Empty Array

There may be no visible courses, a filter mismatch, or subset visibility rules. Ask the provider for sandbox fixtures instead of guessing another organization's IDs.

### 28.5. Meeting First-Call Criteria

GET returns schema-valid `200` JSON, courses belong to the authorized tenant, request IDs correlate cleanly, and the script repeats reliably without exposing secrets. This milestone **clears you to start building the integration**, not to skip production readiness.

## 29. Promoting from Sandbox to Production

A production readiness checklist requires:
- Dedicated production client registration and separate secret;
- Correct production token issuer and audience;
- Production region, IP allowlists/mTLS, and tenant grants;
- Pinned API version and SDK release;
- Configured timeouts, retries, backoff, and idempotency;
- Pagination, consistency handling, and schema validation;
- Complete `401/403/404/429/5xx` handling;
- Error monitoring, p95/p99 latency tracking, and correlation IDs;
- Webhook signature verification and retention if applicable;
- PII privacy, encryption, and log retention compliance;
- Confirmed provider quotas and SLAs/SLOs;
- Runbooks, support channels, rollback, and incident response;
- Negative tests and permission isolation tests;
- Written verification of how sandbox mocks differ from live production.

**Never simply swap `sandbox.api` to `api` in config** and call it done. Credentials, networking, data policies, and upstream behavior can differ substantially.

## 30. Quick Symptom-Based Triage Table

| Observation | What to check | What to avoid |
| --- | --- | --- |
| Host fails to resolve | Base URL, DNS, proxy, VPN. | Blindly switching to production. |
| TLS validation fails | Hostname, cert chain, trust store. | `--insecure`. |
| `400` | Query/headers/body/version. | Retrying identical invalid input. |
| `401` | Bearer/API key, token expiry, issuer/audience. | Disabling auth or pasting secrets in tickets. |
| `403` | Scope, role, tenant/resource grant. | Requesting unneeded admin privileges. |
| `404` | ID/path/version, visibility, policy. | Probing other resource IDs. |
| `405` | HTTP method. | Sending GET to POST-only routes. |
| `406` | `Accept`/media type. | Removing negotiation blindly. |
| `415` | Request `Content-Type`. | Guessing body serialization. |
| `422` | Business validation. | Bypassing constraints. |
| `429` | Rate limits/quotas. | Increasing concurrency or retry storms. |
| `502/503/504` | Gateway/dependency unavailability. | Assuming POST rolled back. |
| `200` + empty `items` | Test fixtures, filters, tenant scope. | Creating live production test data. |
| `202` + `PENDING` | Operation status. | Reporting business task complete. |
| `200` with unexpected schema | Version, content negotiation, contract drift. | Silencing schema errors blindly. |
| Browser CORS error | Preflight, origin, allowed headers, credentials. | Wildcard CORS without controls. |

## 31. Acceptance Criteria (Given–When–Then)

### AC-01 — Quickstart Provides Everything Needed for First Call

```gherkin
Given a new consumer with the API documentation
When the consumer looks up the first-call guide
Then sandbox URL, API version, method/path, and expected response are clear
And security scheme, scopes, and test data fixtures are documented
And no guessing of production credentials or tenants is needed
```

### AC-02 — Credentials Do Not Cross Environments

```gherkin
Given sandbox and production have separate issuers and audiences
When a client sends a sandbox token to the production API
Then the resource server rejects it per authentication policy
And never auto-switches environments or skips validation
```

### AC-03 — First GET Succeeds with Proper Permissions

```gherkin
Given the client holds a valid sandbox token with courses:read
And the client is granted read access to tenant A
When calling GET /v1/courses?limit=2 in sandbox
Then response 200 contains schema-valid JSON
And returned records never exceed tenant/resource permissions
```

### AC-04 — Empty Collections Are Valid

```gherkin
Given a tenant with no visible courses
When an authorized client calls GET list
Then the API may return 200 with an empty items array per contract
And the client does not treat an empty list as an auth error
```

### AC-05 — Missing Credentials Must Yield `401`

```gherkin
Given GET requires a Bearer access token
When the client sends missing or invalid credentials
Then the API rejects per the authentication contract
And returns no protected data
```

### AC-06 — Expired Tokens Are Not Retried Infinitely

```gherkin
Given the client's token has expired
When the API returns 401 invalid_token
Then the client stops retrying endlessly with the same token
And uses the provider-supported token acquisition flow where appropriate
```

### AC-07 — Valid Token Missing Required Scope

```gherkin
Given a valid token carrying only courses:read
When the caller invokes a POST requiring certificates:issue
Then the API denies access per authorization policy
And does not equate authentication success with write permission
```

### AC-08 — Tenant Isolation

```gherkin
Given the caller is authorized only for tenant A
When the caller attempts to GET a resource belonging to tenant B
Then the API reveals no tenant B data
And never trusts a self-declared tenantId as permission proof
```

### AC-09 — JSON Inputs Require Exact `Content-Type`

```gherkin
Given POST is documented to accept application/json
When a client sends an unsupported body media type
Then the API rejects per contract with the appropriate status
And never guesses body schemas from untrusted content
```

### AC-10 — `Accept` Negotiates Response, Not Request Body

```gherkin
Given a GET endpoint returning JSON
When the client sends Accept: application/json with no request body
Then the successful response carries an appropriate JSON Content-Type
And the client is not forced to send Content-Type: application/json on bodyless GETs
```

### AC-11 — Rate Limits Are Respected

```gherkin
Given sandbox enforces caller request limits
When the caller exceeds quota
Then the API may return 429 per contract
And the client applies retry budgets/backoff instead of flooding traffic
```

### AC-12 — Support Errors Include Request IDs

```gherkin
Given a valid request encounters 5xx and the provider supports requestId
When the consumer prepares a support report
Then timestamp, route, HTTP status, errorCode, and requestId are captured
And no secrets or raw PII are shared
```

### AC-13 — POST Timeouts Do Not Duplicate Business Effects

```gherkin
Given a POST with idempotency key K was accepted by the server
And the HTTP response was lost
When the client retries the same intent within supported scope/TTL
Then the API resolves to the original result/operation per contract
And creates no duplicate side effects on retry
```

### AC-14 — `202` Is Not Terminal Business Success

```gherkin
Given a POST certificate request returns 202 with operationId
When the client sees processingStatus PENDING
Then the client does not treat the certificate as issued
And tracks the operation until SUCCEEDED or FAILED
```

### AC-15 — Operation Status Requires Authorization

```gherkin
Given an operation belongs to tenant A
And a tenant B client knows the operationId
When client B calls GET on the operation
Then no sensitive status or result leaks outside permissions
And active operation/resource access policies apply
```

### AC-16 — Never Disable TLS Verification

```gherkin
Given sandbox uses HTTPS
When the server certificate fails trust verification
Then the client refuses to treat the connection as secure
And never transmits credentials with certificate verification disabled
```

### AC-17 — Support Evidence Is Redacted

```gherkin
Given a failed request returns a requestId
When the consumer opens a support ticket
Then the ticket includes environment, version, method/path, status, errorCode, and timestamp
And excludes Authorization headers, client secrets, cookies, or PII
```

### AC-18 — OpenAPI Matches Runtime

```gherkin
Given the provider publishes OpenAPI for GET courses
When authorized contract tests run against sandbox
Then method, parameters, auth, and response schema match the spec
And any discrepancy is logged to resolve contract drift
```

### AC-19 — Tests Never Accidentally Hit Production

```gherkin
Given an integration test script lacks explicit environment selection
When executed
Then the script fails fast or requires approved sandbox configuration
And never falls back to production URLs automatically
```

### AC-20 — Safe Credential Rotation

```gherkin
Given client credentials require rotation
When the integration receives the new secret
Then it stores the secret in an approved secret vault
And never commits secrets to repos, logs, or support tickets
```

### AC-21 — Intentional CORS Configuration

```gherkin
Given a browser frontend wants to send Authorization cross-origin
When preflight fails
Then the team verifies allowed origins, methods, headers, and credential modes
And never enables open wildcards or drops authentication arbitrarily
```

### AC-22 — Cursors Respect Scoping

```gherkin
Given GET list returns a cursor for tenant A
When the client fetches the next page
Then filters, sort, and permissions remain enforced per contract
And cursors never become a cross-tenant data access vector
```

### AC-23 — Sandbox Mocks Are Disclosed

```gherkin
Given sandbox mocks external certificate signing
When a client tests issuing certificates
Then documentation states which side effects are mocked and verification limits
And never claims the entire production workflow has been proven
```

### AC-24 — Production Readiness Assessed Independently

```gherkin
Given the first sandbox call passed
When the team prepares for production go-live
Then production identities, token issuers/audiences, permissions, and networking are configured
And monitoring, error paths, quotas, and security are verified prior to launch
```

## 32. Practical Exercise: Integrating an LMS with Learning API

**Context:** An LMS backend must sync courses for one organization. The provider supports OAuth client credentials in sandbox, returns paginated JSON, and requires `courses:read`.

### 32.1. Practice Tasks

1. Build an onboarding table listing doc version, API base URL, auth server, scope, test tenant, fixtures, quotas, and support.
2. Explain why backend catalog sync fits client credentials, and when authorization code + PKCE is required instead.
3. Diagram the flow: fetch token → GET `/v1/courses` → parse JSON → store request ID.
4. Write a cURL command using environment variables without hardcoded tokens.
5. Handle valid `items=[]` and distinguish it from `401`/`403`.
6. List at least three causes of `401` and three causes of `403`.
7. Design configuration safeguards so test scripts cannot hit production by mistake.
8. Write illustrative `400`, `401`, `403`, and `429` responses with `errorCode` and `requestId`.
9. Explain how to request official sandbox fixtures if no visible courses appear.
10. If testing a POST certificate request, specify scope, synthetic data, idempotency key, and operation polling.
11. Describe recovery when a POST response is lost mid-network.
12. Design a retry budget/backoff strategy for `429` and a token expiry/refresh policy.
13. Draft a secret-free evidence pack to report a schema mismatch against docs.
14. Write three Given–When–Then scenarios for successful GET, wrong tenant, and expired token.
15. Create a production readiness checklist separate from sandbox validation.

### 32.2. Guided Solution Outline

One solid approach:
- **First GET:** `GET /v1/courses?limit=2`.
- **Auth:** Bearer token from the **sandbox auth server** via client credentials with `courses:read`.
- **Permissions:** Server checks tenant and resource access, not scopes alone.
- **Expected result:** `200` JSON with `items`/`nextCursor`, including valid empty lists.
- **Error handling:** `401` checks identity/token; `403` checks scope/tenant/role; `429` uses budgeted backoff.
- **POST:** Uses idempotency key and status endpoint if authorized; `202` is not terminal completion.
- **Safety:** Secrets stay in vault; never pass `--insecure`; never test against production.
- **Support:** Request IDs and redacted schema summaries.
- **Go-live:** Production credentials, region, ACLs, quotas, and monitoring verified independently.

### 32.3. Interpreting a Progression of Outcomes

```text
Attempt 1: DNS/TLS failure
  -> Check URL, proxy, trust store; never disable TLS verification.

Attempt 2: 401 INVALID_ACCESS_TOKEN
  -> Check Bearer token, issuer/audience/expiry.

Attempt 3: 403 INSUFFICIENT_PERMISSION
  -> Check scopes and tenant/resource grants.

Attempt 4: 200 {"items":[],"nextCursor":null}
  -> Valid GET, though no visible courses currently exist.

Attempt 5: 200 {"items":[{"courseId":"course_demo_101"}],"nextCursor":null}
  -> Verified sample representation within test permissions.
```

Attempt 5 proves the **first call** against a specific fixture—not that the entire production API is bug-free or edge-case complete.

## 33. Common Misconceptions

| Misconception | Consequence | Accurate understanding |
| --- | --- | --- |
| "Having the URL means I can call it right away." | Missing version, auth, scope, tenant. | Read contract and prerequisites first. |
| "`401` and `403` are the same." | Refreshing tokens fails to fix missing grants. | Separate authentication from authorization. |
| "A valid token can read every resource." | Cross-tenant data exposure. | Enforce object and tenant permissions. |
| "Client credentials represent an end user." | Wrong delegation model for personal data. | Token represents the app, without user consent. |
| "Client secrets belong in SPAs/mobile apps." | Secrets get extracted from clients. | Use public-client flows; keep secrets server-side. |
| "Bearer tokens are just metadata." | Credentials leak in logs/URLs. | Treat tokens strictly as secrets. |
| "Basic Base64 is strong encryption." | Client credentials leak without TLS. | TLS and secret hygiene are mandatory. |
| "Sandboxes never cause real side effects." | Real emails/SMS or charges fire. | Read provider sandbox policies. |
| "Sandbox tokens work in production." | Mismatched issuers/audiences and permissions. | Separate client registrations by environment. |
| "GET always needs `Content-Type: application/json`." | Unnecessary header confusion. | `Accept` picks response type; `Content-Type` describes body. |
| "Empty `items` means the API is broken." | Creating fake prod data or over-requesting permissions. | Empty lists can be valid per filter/tenant. |
| "HTTP `200` always has a JSON body." | Crashes on `204/304`/streams. | Inspect status and media type before parsing. |
| "cURL exit `0` means HTTP succeeded." | Silently ignores `401/500`. | Inspect HTTP status explicitly. |
| "`curl` in Windows PowerShell is the cURL CLI." | Flag errors from alias. | Invoke `curl.exe` or PowerShell cmdlets. |
| "Fix TLS errors with `-k`." | Disables server identity checks. | Fix trust store and certificates instead. |
| "CORS blocks all HTTP clients." | Misdiagnosing network issues. | Browsers enforce CORS, not typical backend clients. |
| "On `403`, request admin privileges." | Violates least privilege. | Request only the exact action/tenant/resource grant. |
| "`202` means the certificate was issued." | Premature completion alerts. | Poll until terminal operation state. |
| "POST timeout means nothing was written." | Duplicate orders or issuances. | Use idempotency and reconciliation. |
| "Request ID equals operation ID." | Cannot track async jobs. | Distinguish HTTP attempt IDs from async job IDs. |
| "OpenAPI exists, so runtime matches it." | Contract drift goes unnoticed. | Run end-to-end verification tests. |
| "Sandbox first call passed, ready for production." | Misses quotas, regions, auth, monitoring. | Complete separate production readiness checks. |
| "Paste the token into support tickets for speed." | Credential compromise. | Share redacted evidence packs only. |

## 34. Quickstart and First-Call Handoff Checklist

- [ ] Clearly defined the goal and a **non-side-effecting** first GET endpoint per contract.
- [ ] Documented sandbox URL, production URL, API version, and deployment regions if applicable.
- [ ] OpenAPI/reference docs specify method/path/query/headers/schemas/statuses.
- [ ] Auth mechanism matches consumer type with secure credential onboarding instructions.
- [ ] OAuth flows, token URLs, scopes, and issuers/audiences are published by the provider.
- [ ] Zero real secrets or tokens appear in examples, code, tickets, or logs.
- [ ] Clear tenant, fixtures, synthetic data, and reset policies are documented.
- [ ] Sandbox docs clarify mocked vs real side effects.
- [ ] HTTP GET example includes proper `Authorization` and `Accept` headers.
- [ ] cURL snippets use environment variables, check HTTP status, and avoid logging tokens.
- [ ] Windows consumers get explicit notes on `curl.exe` vs `Invoke-RestMethod`.
- [ ] Guidance covers JSON schema checks and valid empty collections.
- [ ] Clearly distinguishes `401`, `403`, `404`, `429`, `5xx`, DNS/TLS, and CORS failures.
- [ ] Documents request IDs, error codes, and support evidence packs.
- [ ] Specifies rate limits, retry budgets, backoff/`Retry-After`, and timeouts.
- [ ] First GET requires no admin or write permissions solely to check connectivity.
- [ ] Client scripts fail fast instead of falling back to production when sandbox config is missing.
- [ ] TLS verification stays enabled; `--insecure` is never used as a workaround.
- [ ] Browser auth, CORS, PKCE, and cookie policies are covered where relevant.
- [ ] Sandbox POST trials enforce sandbox permissions, synthetic data, idempotency, and cleanup.
- [ ] `202` POST flows document operation IDs, status endpoints, and terminal states.
- [ ] Never assumes POST rolled back purely from timeouts or `5xx` errors.
- [ ] Covers pagination, filtering, data freshness, and default bounds.
- [ ] Covers token expiry, rotation, revocation, and leaked-secret response.
- [ ] Negative tests cover wrong tokens, wrong tenants, wrong scopes, and invalid inputs.
- [ ] Defines escalation for schema/runtime drift without silently dropping validation.
- [ ] Support channels, request ID usage, and PII protection are documented.
- [ ] Production readiness verifies auth, networking, quotas, privacy, and observability separately.
- [ ] Examples explicitly state domains and credentials are synthetic and non-callable.

**Key Takeaway:** Your first API call should start from the **right specification version**, the **right sandbox and tenant**, an **authentication mechanism suited to the consumer**, securely stored credentials, and a **least-privilege read-only GET**. Verify success across **HTTP status, media type, schema, data, and permission scope**; classify errors by status, error code, and request ID without leaking secrets. Only after locking in that first GET should you expand into **pagination, idempotent POSTs, async operations, retries, and production readiness checks**, preserving full contract integrity across data, security, reliability, performance, and compatibility.
