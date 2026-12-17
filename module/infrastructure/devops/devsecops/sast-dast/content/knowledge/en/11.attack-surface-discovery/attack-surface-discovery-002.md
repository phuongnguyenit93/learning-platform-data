# Importing OpenAPI Specifications and Verifying Alignment with Deployment

## 1. Why Importing OpenAPI Does Not Mean the API Has Been Tested

A DevSecOps team receives the `openapi.yaml` file for an ordering service and imports it into OWASP ZAP. The tool displays dozens of endpoints, and seeing the import succeed without errors, the team assumes the API surface has been thoroughly tested. Yet in the staging environment:

- Some URLs in the spec use the `/api/v1` prefix, while the gateway routes to `/v2`.
- Endpoints require a Bearer token, but the scanner does not have a login session configured.
- Several POST methods can create orders, send emails, or modify data.
- A new internal route is running, but the specification has not been updated.
- A path returns `200 OK` with the SPA's default HTML page rather than API data.

**Importing a specification** only tells the tool *what the documentation claims exists*. **Verifying against the deployment** reveals which routes can actually be called in an authorized context, whether responses match the contract, and what gaps remain.

This lesson belongs to the **Attack Surface Discovery** chapter in the **DEVSECOPS_SAST_DAST** module. The module helps learners distinguish **SAST** (static security analysis on source code) from **DAST** (dynamic testing of a running application), choose appropriate techniques, read and verify results, handle false positives, and integrate tools like **Semgrep, CodeQL, and OWASP ZAP** in CI/CD. OpenAPI is especially valuable for DAST because APIs do not necessarily have HTML links for a spider to discover on its own.

### Learning Outcomes

After this lesson, learners can:

1. Read key OpenAPI components for surface discovery: `servers`, `paths`, HTTP methods, `parameters`, `requestBody`, `responses`, `components`, and `security`.
2. Import an OpenAPI specification into supporting tools like ZAP without confusing the import operation with active scanning.
3. Compare **documented routes** against **routes observed in staging**, considering method, base path, authentication, content type, status, and schema.
4. Distinguish `401/403/404/405/429/5xx` caused by auth, WAF, gateway, proxy, or backend from evidence that an endpoint is genuinely missing or present.
5. Design safe control checks with test accounts and test data to verify coverage and avoid side effects.
6. Integrate OpenAPI–runtime reconciliation into CI/CD and clearly record differences among **scanned**, **mismatched**, **unverifiable**, and **scan error**.

## 2. What Information Does OpenAPI Provide for DAST?

**OpenAPI Specification (OAS)** is a machine-readable format describing an HTTP API contract, typically stored in YAML or JSON. It can be used to generate documentation, clients, mock servers, tests, or import API lists into security tools.

An OpenAPI document provides an **intended description**, not automatic evidence that a specific server shares the same configuration, version, permissions, and behavior at scan time.

### 2.1. Fields to Understand Before Importing

| Component | Function in OpenAPI | Meaning for Discovery/DAST |
|---|---|---|
**`openapi`** | Specification version, e.g., `3.0.3`. | Choose a compatible parser/tool; avoid confusing with Swagger/OpenAPI 2.0. |
**`info`** | API name, specification version, metadata. | Relate documentation to release; `info.version` does not guarantee a match with the running build. |
**`servers`** | Server addresses and default/variant base URLs. | Construct full URLs; may be overridden or need mapping to staging. |
**`paths`** | URL paths such as `/orders/{id}`. | Enumerate endpoints and path parameters. |
**HTTP operations** | `get`, `post`, `put`, `patch`, `delete`... | The same path can have multiple behaviors and risk levels. |
**`parameters`** | Path/query/header/cookie parameters, data types, and constraints. | Know where values can be passed and what valid data to prepare. |
**`requestBody`** | Body schema and media types. | Needed to build properly formatted JSON/forms to avoid getting only 400/415. |
**`responses`** | Expected status codes, media types, and output schemas. | Cross-check actual responses against the contract, not just status. |
**`security`** | Authentication requirements at global/operation level. | Identify sessions/tokens to prepare; the description does not log in automatically. |
**`components`** | Reusable schemas, security schemes, and structures. | Recover types, object fields, auth, and payload examples. |
**`$ref`** | References to other structures in the same or external documents. | Parser must resolve completely; broken references can omit endpoints or models. |

In OpenAPI 3.x, `servers` can appear at the **root**, in a **path item**, or in an **operation**; a more specific value can override a higher-level value. Therefore, you should not simply concatenate a single `servers[0].url` with every path without checking overrides. A document may describe multiple servers or environments; the tester must **select the authorized URL**.

**Swagger/OpenAPI 2.0** typically uses `host`, `basePath`, `schemes`, and `definitions` instead of OAS 3 structures. Know the version to choose the right importer; do not assume one parser handles all formats uniformly.

## 3. Reading an Illustrative OpenAPI 3.0 Specification

Below is an example **for a hypothetical staging environment only**. `staging.example.test` is an illustrative address, not a system provided for real-world scanning:

```yaml
openapi: 3.0.3
info:
  title: Orders API - Training
  version: "1.4.0"
servers:
  - url: https://staging.example.test
paths:
  /api/v1/orders:
    get:
      operationId: listOrders
      summary: List current user's orders
      security:
        - bearerAuth: []
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [draft, paid, cancelled]
      responses:
        "200":
          description: Orders visible to the current user
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: "#/components/schemas/Order"
        "401":
          description: Authentication required
    post:
      operationId: createOrder
      summary: Create a test order
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [productId, quantity]
              properties:
                productId:
                  type: string
                quantity:
                  type: integer
                  minimum: 1
      responses:
        "201":
          description: Order created
        "400":
          description: Invalid request
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: One authorized order
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "404":
          description: Order not found or not visible
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [draft, paid, cancelled]
```

This example explains OpenAPI fields and is **not a complete specification of a production system**. `bearerFormat: JWT` is a token format description; this field alone **does not generate tokens, verify JWTs, or configure authentication for ZAP**. `security` indicates the operation requires a bearer token per the documentation, but the tester must still prepare valid test accounts/credentials and verify permissions on the server.

### 3.1. Converting Document Structure into an Operation List

For the example above, the initially documented surface is:

| Operation | Expected Full URL | Main Inputs | Preconditions |
|---|---|---|---|
`GET /api/v1/orders` | `https://staging.example.test/api/v1/orders` | Optional query `status`. | Test user's Bearer token. |
`POST /api/v1/orders` | Same path as GET. | JSON `productId`, `quantity`. | Token + product fixture, modifies data. |
`GET /api/v1/orders/{orderId}` | URL with specific test order ID. | Path `orderId`. | Token and resource belonging to valid user/role. |

These are **three operations**, even though there are only **two path templates**. If a coverage report only counts two URL paths and calls it "100% API", the report ignores method and business logic differences.

### 3.2. Fields That Affect Testability

**`required` and schema.** A request missing `quantity` may receive `400`, but that does not prove the order creation endpoint reached the success handler branch. Valid input is needed when measuring reachability, and invalid inputs should be tested separately.

**`content` and media type.** If the API requires `application/json` and the tool sends `text/plain`, `415 Unsupported Media Type` does not mean the operation is missing.

**Per-operation `security`.** An operation can override global security requirements; some operations may declare `security: []` to require no authentication per the contract. That still must be verified against the deployment.

**`$ref` and schema composition.** `allOf`, `oneOf`, `anyOf`, discriminator, or external references can prevent a tool from automatically generating a valid request. In that case, explicit test data is required and import/schema logs must be checked.

**Examples/defaults.** Payload examples in documentation may be outdated or contain identifiers that do not exist in staging. Do not use examples containing real secrets or out-of-scope data-modifying actions.

## 4. Two Sets to Compare: Documentation and Running System

To avoid confusion, denote:

- **D — Documented operations:** operations declared in OpenAPI after resolving `servers`, `paths`, methods, and references.
- **O — Observed operations:** operations observed or confirmed via a valid method on the staging deployment, with explicit auth/context and inputs.
- **V — Verified contract cases:** cases executed and additionally verified for status, media type, schema, security, and required behavior.

These three sets are not automatically equal:

```text
D: which endpoints does the documentation describe?
O: which operations does the deployment actually respond to in the test context?
V: for the executed cases, does behavior satisfy the contract conditions?

OpenAPI import succeeds     ->  insufficient for O or V
Any single HTTP response    ->  insufficient to confirm all of V
Zero DAST findings          ->  does not prove D = O = V
```

### 4.1. Four Main Types of Discrepancy

| Signal | Initial Interpretation | Example |
|---|---|---|
**Documented, not observed** | Operation not yet confirmed in deployment; may be wrong URL/auth/fixture or missing route. | Spec has `POST /orders`, scanner only gets `401`. |
**Observed, not documented** | Deployment has an undocumented operation; must determine whether it is an allowed/public API. | Staging has `GET /api/v2/orders` while spec only has v1. |
**Documented + observed, contract mismatch** | Route is reachable, but status/body/schema/auth differs from contract. | Response is HTML instead of JSON, or missing a required field. |
**Documented + observed + verified** | Executed case matches the checked conditions. | Valid GET returns 200 JSON, matching schema, appropriate role. |

Do not hastily label **"API does not exist"** from a single `404` or **"API exists"** from a single `200`. Reverse proxies, API gateways, WAFs, caches, and SPA fallbacks can produce responses without the backend handling the corresponding operation.

### 4.2. Multi-Dimensional Contract Coverage

An operation may require different test cases across:

`(environment, host, path, method, content_type, parameter_set, role, resource_owner, state)`

For example, `GET /api/v1/orders/{orderId}`:

1. Customer A views **A's own order** using test data.
2. Customer B tries to view the same order **without permission**.
3. An unauthenticated user calls the same path.
4. A non-existent ID from fixtures.
5. Orders in `draft` and `paid` states when policy returns different data.

Passing case 1 with matching response schema does not automatically prove case 2 is protected. **BOLA/IDOR and business logic** typically require dedicated security API tests with distinct roles/data and cannot be left entirely to an OpenAPI import tool.

## 5. Preparing the Right Version and Environment of the Spec

### 5.1. Choosing a Traceable, Change-Managed Spec Source

Prefer specifications kept in version control/CI owned by the team, traceable to:

- Application commit or release tag.
- Build/image digest or deployment ID.
- OpenAPI language/version and spec generation tool.
- Corresponding API gateway routes, base paths, or rewrite policies.
- Time the spec was captured and the environment it represents.

**Do not infer from `info.version` that the spec matches the running code.** That field may be updated manually. If the server exposes `/v3/api-docs` or a similar documentation endpoint, check **which environment this endpoint belongs to and whether it reflects the right schema after deployment**; do not assume every Spring Boot application exposes the exact same URL.

### 5.2. Reviewing the Specification Before Import

Basic checklist:

1. File is valid YAML/JSON, and the OpenAPI version is supported by the parser.
2. `paths` contains at least the critical operations per the inventory.
3. `$ref` resolves cleanly; do external reference files exist and are they permitted to be fetched?
4. `servers` points to staging, or there is an override/mapping option supported by the scanner.
5. Path/query/header parameters have appropriate types and `required` flags.
6. `requestBody` and `responses` describe current media types.
7. `securitySchemes` and `security` reflect the API's login/role mechanisms.
8. No real tokens, passwords, API keys, or customer data appear in `examples`, URLs, or the spec file.
9. Clear ownership exists when discrepancies are found so the spec can be updated.

If using external references (`$ref` to URLs), control the fetch sources and network reachability of the import tool, especially when running import in CI. An untrusted document must not be allowed to make a scanner or runner arbitrarily access internal resources.

### 5.3. Difference Between Document URL and Target URL

Suppose:

```text
Document location:
  https://docs.staging.example.test/openapi.json

Actual API base URL:
  https://staging.example.test/api/v1

Internal upstream route:
  http://orders-service:8080/
```

These three addresses serve different purposes. **Where the spec is downloaded from** is not by default **the server to send test requests to**. The scanner must have a verified base URL, rather than assuming the public API shares the documentation's host—and certainly never choosing an internal upstream address unprompted to bypass the gateway/WAF.

## 6. Importing OpenAPI into OWASP ZAP: Defining the Right Task

ZAP can import API descriptions (via the corresponding feature/add-on) to populate operations and request definitions into the Sites tree or endpoint list for testing. Menu names, OpenAPI version support, and base URL configuration depend on the ZAP/add-on version in use; check the actual import messages.

### 6.1. Workflow in the ZAP UI

On an **authorized** staging environment:

1. Prepare the OpenAPI file from a trusted source or an authorized spec URL.
2. Confirm the public base URL/route corresponding to staging. If the spec has multiple `servers`, select/override as supported by the add-on.
3. In ZAP, use **Import OpenAPI** or the add-on's equivalent option, and choose the file/URL.
4. Read the import log: count of recognized operations, `$ref` errors, schemas, versions, API URLs, and any skipped methods or parameters.
5. Inspect the **Sites tree / request definitions** after import: do host/path/method match the inventory?
6. Create a **Context / in-scope URLs** and exclusions per policy; do not expand scope to domains from out-of-scope examples/servers.
7. Configure the authentication session and test account; try a **safe read request** to verify route, role, and state before considering active scanning.
8. Only after reviewing side effects and obtaining approval, run active scanning on selected operations.

**Importing a description does not mean the entire API has been called or that security schemes have been enforced.** Depending on the import method and user options, requests may be generated/sent; inspect HTTP history and logs to see what the tool actually did.

### 6.2. How to Verify Import Results

For example:

| In Specification | After Import | What to Do |
|---|---|---|
`GET /api/v1/orders` | GET operation on correct host | Check auth and query `status` using a test user. |
`POST /api/v1/orders` | POST operation present | **Do not run automatically** without fixtures/cleanup and approval. |
`GET /api/v1/orders/{orderId}` | Path template present | Supply a real test order ID; do not send literal `{orderId}` as an actual ID. |
`GET /api/v1/report` | Skipped due to schema/reference error | Fix documentation/import; mark as uncovered. |
Server URL points to production | Different site appears | Stop testing, fix target/context before any requests. |

Seeing "the operation appears in the UI" is not evidence that the backend processed that method. Valid **HTTP requests/responses** and cross-checks are needed when assessing reachability.

## 7. ZAP API Scan: Import Combined with Active Scanning

ZAP includes the `zap-api-scan.py` script supporting API checks from several input formats, including OpenAPI. **API Scan is not just an import**: depending on mode and configuration, the script can send requests and perform **active scanning**.

Illustrative syntax example (only for approved staging; do not run verbatim against endpoints with side effects):

```bash
# Syntax illustration only. This can perform an ACTIVE scan!
# Scope, authentication, excludes, and side-effect protections must be configured first.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-api-scan.py \
  -t https://staging.example.test/openapi.json \
  -f openapi \
  -r zap-api-report.html
```

This is **not a CI/CD-ready command**: it does not yet reflect rate limits, skipping dangerous operations, contexts, or stop mechanisms. The target specified by `-t` is the **OpenAPI document**, which does not guarantee that all `servers` inside the document point to staging. Verify actual target URLs before running; pin a tested ZAP image version rather than relying indefinitely on a mutable tag.

**Key safety point:** if the immediate goal is only **importing and reconciling definitions**, use import and non-destructive smoke tests or policy-appropriate contract testing tools. Do not use active API Scan to "verify whether paths exist" when the specification includes operations that create orders, send emails, or delete data.

### 7.1. Baseline, API Scan, and Contract Testing Are Not the Same

| Approach | What Question Does It Answer Well? | What Cannot Be Concluded From It Alone |
|---|---|---|
**ZAP OpenAPI import** | Which paths/methods/parameters did the tool parse from docs? | Does not prove routes run or return valid schemas. |
**ZAP Baseline** | Signals observable via passive analysis from discovered traffic. | Does not automatically test all business APIs or injection via active payloads. |
**ZAP API Scan** | Spec-driven DAST for APIs within configured scope. | Does not automatically understand business invariants, ownership, or side effects. |
**Smoke/contract tests** | With defined inputs and roles, does the implementation match the contract? | Does not automatically find all security vulnerabilities beyond test cases/rules. |
**Security API tests** | Authorization, abuse, and sensitive data scenarios per policy. | Does not automatically guarantee all endpoints were discovered. |

A good testing program combines multiple sources of evidence rather than trying to use a single script for every goal.

## 8. Verifying URLs, Routes, and Methods on Staging

After import, select **safe operations** with sufficient input data and approval to compare against the deployment. Do not blindly try all methods, especially state-changing actions.

### 8.1. Starting with Read Requests Using Test Data

Illustrative cURL example:

```bash
# TEST_TOKEN must be a test credential, never committed to the repository.
# Avoid enabling CI verbose/debug modes that could print auth headers.
curl --show-error --silent \
  --header "Authorization: Bearer $TEST_TOKEN" \
  --header "Accept: application/json" \
  --dump-header - \
  "https://staging.example.test/api/v1/orders?status=draft"
```

When storing hands-on evidence, **redact tokens and personal data** before putting output into tickets or artifacts. Putting a token in an environment variable does not guarantee it cannot leak (e.g., shell tracing, runner environment, process inspection); apply appropriate secrets management policies.

Cross-check:

1. **Host and protocol:** did the request actually reach staging HTTPS?
2. **Path and query:** does the public URL match `servers` + `paths`, and is there any gateway rewrite?
3. **Method:** is the response for this GET, not a POST or another redirect?
4. **Authentication:** is the token valid and for the right role?
5. **Status/body:** does the response match the expected scenario, media type, and schema?
6. **Trace/request ID:** if available, confirm the proxy/gateway and backend received the exact request.

### 8.2. Same Path, Different Methods

Suppose both GET and POST exist on `/api/v1/orders`. A GET returning `200` **does not prove POST is implemented**. When using a spec as an inventory, key entries by:

`(normalized_public_base_url, path_template, http_method)`

Other criteria such as role, content type, and state should be attributes of each operation check rather than collapsing methods on the same path into one entry.

**`405 Method Not Allowed`** can signal that a method is disallowed by the gateway/backend at that URL; it does not automatically prove all remaining methods exist. The **`Allow` header**, if present, is a clue, not a substitute for checking environment-specific routes/configs.

### 8.3. Path Parameters Require Fixtures

OpenAPI describes `/api/v1/orders/{orderId}` as a **template**, not a URI to call literally. To test it:

- Prepare an `orderId` belonging to Customer A in the test database.
- Call it using A's Bearer token.
- If testing authorization, call the same resource with B's token under an approved scenario and confirm **A's data is not disclosed**.
- Call an ID guaranteed not to exist from fixtures to observe the contract error code.

A `404` with an arbitrary ID does not prove the route is missing. The API may intentionally hide resources not owned by the caller.

## 9. Interpreting HTTP Status Codes During Reconciliation

This is where false conclusions frequently occur in DAST.

| Observation | Possible Causes | Additional Evidence Needed |
|---|---|---|
`200 OK` | Backend returned valid data; gateway mock/cache; SPA fallback returned HTML. | `Content-Type`, schema/body, route logs, request ID, data matching fixture. |
`201 Created` | POST created resource; proxy or mock stubbed it; response lacks contract fields. | Real test resource exists, location/schema, controlled side effects. |
`301/302/307/308` | HTTP→HTTPS, auth redirect, changed base path or route. | `Location` chain, final host, cookies/session, access rights. |
`400/422` | Input failed schema, validation, or invalid test data. | Types/required fields, body, content type, validation rules. |
`401 Unauthorized` | Unauthenticated, expired token, or gateway requires login. | Credentials, auth flow, token refresh, and correlated logs. |
`403 Forbidden` | WAF block, gateway policy block, or backend permission denial. | WAF action, gateway auth, service logs, test role. |
`404 Not Found` | Wrong base path, missing route, non-existent resource/tenant, or hidden for authz. | Route table and upstream logs, valid test ID. |
`405 Method Not Allowed` | Method disallowed, different route/mapping than expected. | Gateway/backend routing, `Allow` if present, right host/path. |
`406/415` | Wrong `Accept` or `Content-Type`. | Media types in spec and actual request content. |
`429 Too Many Requests` | WAF/API gateway/service rate limiting. | Request rate, thresholds, block rate, and impacted coverage. |
`502/503/504` | Proxy/upstream error or timeout; service overloaded. | Health, upstream connectivity, logs, and scan impact. |

No **single status code** proves an operation is implemented and complies with the contract. Cross-check status with method, valid data, body, schema, permissions, and response origin.

### 9.1. How Proxies and Gateways Alter Paths

For example:

```text
Public URL:
  https://staging.example.test/api/v1/orders

API gateway rewrite:
  /api/v1/orders  ->  /orders

Backend controller:
  GET /orders
```

If an importer sends a request to `http://orders-service:8080/api/v1/orders`, the backend may return 404 because it has no `/api/v1` prefix; that **does not mean** the public API is missing. Conversely, scanning upstream directly bypasses gateway authentication, rate limiting, and WAF behavior.

To draw conclusions reflecting external user experience, reconcile at the **public entry point**, then use internal routes/configs/logs to trace discrepancies.

### 9.2. SPA Fallbacks and Caching

A reverse proxy for an SPA may return `index.html` with status `200` for any unknown path. Therefore:

- Compare `Content-Type` and expected JSON body.
- Use a **known non-existent URL** as a control.
- If the response resembles SPA HTML or a WAF error page, do not treat the API operation as successful.
- Inspect cache policies and upstream logs to distinguish cached responses from fresh responses.

## 10. Verifying the Response Contract: Do Not Stop at Status

Suppose OpenAPI defines:

```yaml
responses:
  "200":
    description: Order details
    content:
      application/json:
        schema:
          type: object
          required: [id, status]
          properties:
            id:
              type: string
            status:
              type: string
              enum: [draft, paid, cancelled]
```

Runtime response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"order-test-17","status":"unknown"}
```

The status and media type generally match, yet **`status: "unknown"` is not in the enum** of the illustrative schema. This is a potential **contract mismatch**, requiring determination of whether the documentation or the implementation reflects the design decision.

### 10.1. Layers of Contract Verification

| Layer | What Is Checked | Example Mismatch |
|---|---|---|
Transport | TLS, URL, redirect, host, method. | Spec states HTTPS but request redirects to another out-of-scope host. |
Protocol | Status and related headers. | 200 response instead of 201 for resource creation per contract. |
Representation | `Content-Type` and body structure. | Server returns HTML when documentation requires JSON. |
Schema | Required fields, types, enums, object/array structure. | `id` is a number instead of a string. |
Input validation | How server handles required/range/media type. | Accepts negative quantity contrary to policy. |
Security | Authentication, roles, resource ownership, data minimization. | Customer B reads A's order. |
Business workflow | States and business invariants. | Cancelled order can still be paid via invalid flow. |

**A valid API contract does not guarantee security**: the schema can be valid while returning another user's data. Conversely, a response violating an enum is a contract quality issue to evaluate, not automatically a critical vulnerability.

### 10.2. Considering Error Statuses and Failure Cases

If the spec only lists `200` and `401`, the implementation may still return `403`, `404`, `429`, or `500` in other situations. Do not automatically classify every unlisted code as a vulnerability; determine whether **the API contract is under-documented, the implementation is wrong, or the chosen test case is invalid**.

For error responses, check:

- Does it leak stack traces, SQL queries, internal addresses, or secrets?
- Were the status and body generated by the backend, gateway, or WAF?
- Is sensitive data from the request reflected back?
- What fields does the error contract use, and is exposing exception messages allowed?

SAST can search source code for patterns returning `ex.getMessage()`; DAST/contract tests verify runtime responses. The two checks complement each other.

## 11. Classifying Discrepancies by Root Cause Instead of Just Marking FAIL

An OpenAPI-to-runtime reconciliation should have at least the following statuses:

| Status | Interpretation | Example |
|---|---|---|
`MATCH_VERIFIED` | In-scope test case ran with appropriate input/role and matched checked conditions. | Valid GET returns 200 JSON matching schema. |
`DOCUMENTED_NOT_OBSERVED` | Documentation has the operation, but it has not been verified in staging. | POST not yet permitted due to side effects. |
`OBSERVED_NOT_DOCUMENTED` | Evidence shows the route is running, but the spec does not describe it. | A v2 endpoint used by legitimate clients. |
`CONTRACT_MISMATCH` | Operation was reached, but response/input differs from specification. | Wrong enum or media type. |
`AUTH_OR_SCOPE_BLOCKED` | Session, WAF, or policy blocked intended observation. | `401` or WAF `403` when test context is missing. |
`SPEC_OR_IMPORT_ERROR` | Parser/schema/reference or base URL mapping error. | Importer failed to resolve `$ref`. |
`SCAN_ABORTED_SAFETY` | Stopped because load or side effects exceeded allowed limits. | Request rate caused spike in 5xx or queue depth. |
`NEEDS_TRIAGE` | Signal exists, but source and cause lack sufficient evidence. | 404 could be from gateway, auth, or backend. |

Do not turn `DOCUMENTED_NOT_OBSERVED` into "endpoint removed" when it simply **could not be tested yet**. Nor turn `AUTH_OR_SCOPE_BLOCKED` into "secure" simply because there were no alerts.

### 11.1. Distinguishing Three Categories of Issues

**Spec drift:** documentation differs from deployment behavior; documentation may be outdated, API changed incompatibly, wrong environment, or spec generated from the wrong build.

**Security issue:** implementation permits access/modification outside policy or leaks data, regardless of whether it matches the OpenAPI schema.

**Scanner/coverage issue:** the tool did not send the right request, lacked auth, lacked fixtures, or the parser did not understand the schema; not evidence of a service bug or security.

This separation helps assign tickets to the **right owner**: API contract team, gateway/DevOps, security testing, or application development team.

## 12. Reconciliation Test Matrix on a Hypothetical Application

Suppose an Orders API has three operations in the spec as in Section 3. After import, the team prepares Customer A, Customer B, and an order `order-test-17` owned by A.

| Operation/Test Case | Expectation from Spec and Policy | Illustrative Observation | Conclusion |
|---|---|---|---|
GET list with token A | 200 JSON array of orders A is allowed to view. | 200 JSON array matching schema. | `MATCH_VERIFIED` for executed case. |
GET list without token | 401 or auth response per contract. | 302 redirect to login. | Must inspect protocol/gateway and auth contract. |
GET order `order-test-17` as A | 200 JSON `Order` matching schema. | 200 JSON matching fixture. | `MATCH_VERIFIED` for owner A. |
GET that order as B | Must not return A's data. | 403 from service verified in logs. | Denial case tested; do not generalize to all IDs. |
GET `/api/v2/orders` | Absent from current spec. | 200 JSON from service, after route verification. | `OBSERVED_NOT_DOCUMENTED`. |
POST create order | 201 when input is valid and authorized. | Not executed due to lack of suitable sandbox. | `DOCUMENTED_NOT_OBSERVED`, not scanned. |
GET a non-existent path | No API operation expected. | 200 HTML SPA page. | Not treated as an existing API. |

These results are **simulated data for learning**. A single case and single role cannot be used to declare the entire Orders flow secure.

### 12.1. Measuring Coverage by Objective

Descriptive metrics can be calculated, for example:

```text
documented_operations = 3
operations_with_verified_valid_request = 2
operations_unverified_due_to_side_effect_risk = 1

documented_operation_reachability_coverage = 2 / 3
```

The **2/3 ≈ 66.7%** ratio in the example only describes **operations verified by a valid request**. It does not measure how many inputs, roles, states, security flaws, or backend code paths were checked. For the unexecuted POST operation, the reason must be recorded rather than marking PASS or FAIL.

Other useful metrics include:

- Number of `path + method` pairs imported / expected from spec.
- Number of operations called successfully with valid fixtures and auth.
- Number of operations blocked by auth/WAF/rate limits.
- Number of cases with schema-valid responses, schema-invalid responses, or unverified responses.
- Number of routes **verified as actually active** but missing from the spec.
- Number of critical features needing a dedicated role/tenant matrix or state testing.

The denominator must come from the managed inventory/spec version; using only the routes the tool managed to discover can artificially inflate coverage ratios.

## 13. End-to-End Controlled Hands-On Workflow

### Step 1 — Identify the Build and OpenAPI Source

Record the staging environment, public base URL, commit/image tag, spec version, scanner version, and owner. Check that the spec comes from the same release or has compatibility evidence.

### Step 2 — Inspect the Spec Before Importing

Review syntax, version, `servers`, `paths`, `$ref`, content types, required schemas, and auth schemes. **Do not leave production URLs or real credentials in the file**.

### Step 3 — Import into ZAP, Read Import Logs

Cross-check operations in the Sites tree against the extracted inventory. If an operation is missing due to a parser error, mark `SPEC_OR_IMPORT_ERROR`; do not assume the endpoint is absent from the server.

### Step 4 — Lock Scope and Prepare Test Sessions

Set Context/scope strictly to the public staging host/path, configure test accounts, and verify login/refresh. Exclude endpoints with dangerous side effects from automated testing until dedicated fixtures and approvals are ready.

### Step 5 — Run Smoke Tests with Non-Destructive Requests

Select GET operations known to be safe in that specific system, supply valid path parameters and appropriate roles. Inspect status, content type, schema, and trace/request IDs.

### Step 6 — Cross-Check with Application/Gateway Logs

If receiving 401/403/404/405, verify where the request reached and why. Do not arbitrarily switch the target to an internal backend or disable the WAF to bypass blocks.

### Step 7 — Add Approved Security Tests

Execute intentional tests for JSON contracts, sensitive fields, two-account data, authorization, and states. Only run active scans on endpoints whose side effects have been evaluated and guarded.

### Step 8 — Produce an Evidence-Backed Discrepancy Report

Each finding includes spec version, endpoint/method, user/role, fixture, redacted request, response, log correlation, response source, reconciliation status, and assigned owner.

### Step 9 — Fix and Re-Run the Appropriate Check

If the spec is wrong, fix the contract generator/source. If the implementation is wrong, fix code/config and write a regression test. If the parser/scanner is wrong, fix configuration or models. Do not lump all three failures into one "DAST fail" label.

```mermaid
flowchart TD
    A["Spec version + staging build"] --> B["Validate schema, servers, refs"]
    B --> C["Import OpenAPI into ZAP"]
    C --> D["Compare path + method list"]
    D --> E["Auth, role, fixture, and scope"]
    E --> F["Non-destructive smoke/contract tests"]
    F --> G{"Matches runtime?"}
    G -- "Yes, in tested cases" --> H["Record MATCH_VERIFIED + coverage"]
    G -- "No or unclear" --> I["Triage route, gateway, auth, WAF, schema"]
    I --> J["Fix spec / implementation / test config"]
    J --> F
    H --> K["Security tests by role and state"]
    K --> L["Save report and CI/CD regression"]
```

## 14. Integrating OpenAPI–Runtime Verification into CI/CD

A good pipeline checks both **spec quality** and **deployment behavior**, without assuming a single job solves every aspect.

### 14.1. Separating Into Gates

| Stage | Check | Meaningful Success Condition |
|---|---|---|
Pull request | Lint/validate OpenAPI, resolve references, review breaking changes. | Valid document, no schema/reference errors, contract changes reviewed. |
Pull request | Semgrep/CodeQL on Java/Python/Node… code. | Source analyzed per rules/queries without silently skipping modules. |
Build | Generate artifacts and spec tied to build if workflow supports it. | Spec/commit/build ID is traceable. |
Deploy staging | Smoke test public URL, gateway rewrites, TLS, and health. | Correct host/path/environment; application and auth available. |
API discovery | Import spec into ZAP, compare path/method against inventory. | No operations missing due to parser/mapping errors. |
Contract tests | Send valid non-destructive requests by role/fixture. | Status, media type, and schema valid across executed cases. |
Security checks | Controlled ZAP passive/active, BOLA tests, and sensitive data checks. | Findings verified, coverage and side effects recorded. |
Release | Triage drift and findings; manage exceptions and owners. | Critical issues and gaps handled per policy. |

### 14.2. Do Not Treat Tool Errors as "0 Findings"

Example statuses:

```text
OPENAPI_INVALID       : document syntax/reference/schema error
IMPORT_INCOMPLETE     : parser failed to import all operations
DEPLOYMENT_UNREACHABLE: could not reach the right staging instance
AUTH_NOT_READY        : missing test session or expired token
CONTRACT_MISMATCH     : valid request received off-contract response
UNEXPECTED_OPERATION  : verified operation missing from spec
SECURITY_FINDING      : evidence of security issue requiring action
NOT_COVERED           : not tested due to side effects, role, fixture, or scope
MATCH_VERIFIED        : actually tested case matched criteria
```

A pipeline can record **multiple statuses simultaneously**: for instance, 20 operations MATCH, 2 NOT_COVERED, and 1 CONTRACT_MISMATCH. Do not force everything into a single PASS simply because a script returned exit code 0.

### 14.3. Limitations of Detecting "Added APIs" with the Wrong Method

Comparing `D` with `O` requires an **independent, reliable source** for runtime: API gateway route inventory, staging telemetry, integration tests, or authorized live traffic. Using OpenAPI to generate requests and then using those same requests as the denominator for `O` **will never find undocumented routes**.

Conversely, do not assume every `404`/gateway route is externally reachable surface; distinguish internal routing from public exposure by permissions.

### 14.4. Managing Contract Changes

Changes to review in PRs:

- Added/removed operations, changed paths or methods.
- Changed `servers`/base paths, versions, or routing.
- Added/removed `security`, scopes, and auth requirements.
- Changed required fields, enums, schemas, or content types.
- Added outputs containing PII/secrets or fields other roles should not see.
- Changes to external `$ref`, generators, or server-side validation.

A change can be **compatible** with existing clients yet still pose a security risk, such as adding a sensitive JSON field. Contract diffing and security review must therefore work together rather than replace each other.

## 15. Distinguishing OpenAPI, SAST, and DAST on the Same Problem

Consider `GET /api/v1/orders/{orderId}`. The spec states `orderId` is a string and the response returns an `Order` object.

**OpenAPI** can answer: what path/method it uses, what the body or response schema looks like, and whether a bearer token is required.

**SAST** with Semgrep/CodeQL can check whether request-handling code concatenates input unsafely into SQL, invokes dangerous APIs, or has access paths missing authorization checks per models/rules.

**DAST** with ZAP and API tests can observe what the deployed route actually returns for requests with an appropriate token; dedicated tests can use two users to verify authorization.

A BOLA flaw can occur **even when the OpenAPI schema matches completely**. A SQL injection flaw may exist in code while test requests through a WAF receive `403`. Conversely, an actual response can violate the schema even if SAST finds no security flaws in source code. These pieces of evidence serve different purposes and should be synthesized rather than substituted for one another.

## 16. Hands-On Exercise: Detecting Spec vs. Staging Drift

### 16.1. Hypothetical Scenario

You receive an OpenAPI document describing:

```text
GET    /api/v1/products
GET    /api/v1/products/{productId}
GET    /api/v1/orders
POST   /api/v1/orders
GET    /api/v1/orders/{orderId}
```

Staging produces the following simulated observations:

| Test Request | Result | Additional Context |
|---|---|---|
`GET /api/v1/products` | 200 JSON array | Returns valid schema on public entry point. |
`GET /api/v1/products/sku-1` | 200 JSON object | Fixture `sku-1` exists. |
`GET /api/v1/orders` without token | 302 to login | No authenticated session yet. |
`GET /api/v1/orders` with test token A | 200 JSON array | Service logs confirm request arrived. |
`GET /api/v1/orders/random-id` | 404 JSON | ID does not exist in test data. |
`POST /api/v1/orders` | Not sent | No suitable payment/cleanup sandbox. |
`GET /api/v2/products` | 200 JSON | v2 route confirmed by gateway and service. |
`GET /unknown-path` | 200 HTML | Reverse proxy returns SPA fallback. |

### 16.2. Tasks

1. Create an inventory table keyed by **`path + method`** and assign statuses `MATCH_VERIFIED`, `NOT_COVERED`, `NEEDS_TRIAGE`, or `OBSERVED_NOT_DOCUMENTED`.
2. Why is `GET /api/v1/orders` returning 302 without a token **insufficient** to conclude a contract mismatch?
3. Does `GET /api/v1/orders/random-id` returning 404 prove `/api/v1/orders/{orderId}` does not exist? What fixture needs to be created?
4. Should `GET /api/v2/products` initially be treated as a security finding or **spec drift**? What else needs investigation?
5. Why does `200 HTML` on `/unknown-path` not prove it is an API endpoint?
6. Before testing the POST create-order endpoint, what safety conditions must be in place?
7. If both OpenAPI and runtime return the right schema but Customer B can read A's order, what category of issue is that and what additional check is needed?

### 16.3. Solution Guide and Cross-Check

| Case | Initial Classification | Reason |
|---|---|---|
GET products list | `MATCH_VERIFIED` | Valid request and schema match in the specific case. |
GET product detail `sku-1` | `MATCH_VERIFIED` | Fixture exists, operation returned appropriate response. |
GET orders without token | `AUTH_OR_SCOPE_BLOCKED` for this request | Could not verify authenticated functionality with that request. |
GET orders with token A | `MATCH_VERIFIED` for role A | Does not yet cover all roles/tenants. |
GET order by `random-id` | `NEEDS_TRIAGE` or valid not-found case | Verifying retrieval of a real order requires an ID owned by the test account. |
POST create order | `DOCUMENTED_NOT_OBSERVED` | Not tested due to side effects; neither PASS nor FAIL. |
GET products v2 | `OBSERVED_NOT_DOCUMENTED` | Active route observed but missing from current spec; must verify ownership/exposure. |
GET unknown path | Not treated as a new API operation | HTML SPA fallback is not evidence of API existence. |

### 16.4. Extended Exercise with ZAP

On an **isolated staging environment within authorized scope**:

1. Use an OpenAPI file whose origin the team has verified; record spec version and build ID.
2. Import the specification into ZAP, capture the operation count and any import errors.
3. Choose a safe GET endpoint, configure a test token, and verify status/content type/schema.
4. Repeat with a path parameter using a valid fixture.
5. Correlate the request ID with gateway/service logs to confirm the response source.
6. Record how many operations are verified, how many lacked auth, and how many were skipped for side effects.
7. Include a hypothetical discrepancy in a report with evidence and owner, avoiding exporting real tokens.

The goal is not to make ZAP generate many alerts, but to **clearly identify which parts of the contract have been reconciled against the deployment using real test-environment data**.

## 17. Common Misconceptions

**"OpenAPI import succeeded, so all endpoints were scanned."** False. Import may only create request definitions; coverage must be verified from actual traffic and test cases.

**"`info.version` matches the release, so the documentation is definitely accurate."** False. Metadata can be updated manually, or the spec generated from another branch; tie it to commit/build and verify.

**"The API returned 404, meaning the route was deleted."** False. It could be a missing real ID, wrong permissions, wrong base path, or gateway rewrite.

**"401/403 proves the endpoint is fully protected."** False. Not all roles, objects, and business flows are guaranteed tested; the response could come from a WAF/gateway.

**"All imported operations can be active-scanned immediately."** False. OpenAPI may include endpoints that create/delete data, send emails, process payments, or call external systems; classify side effects and establish guardrails first.

**"A valid JSON contract means no security flaws."** False. An API can satisfy its schema while leaking another user's resources or lacking business rules.

**"Looking only at OpenAPI-generated traffic is enough to find undocumented APIs."** False. Independent inventory/telemetry/deployment sources are needed to detect undocumented operations.

**"Simply using ZAP API Scan constitutes complete contract testing."** False. ZAP focuses on DAST and security checks; validating all schema constraints and business invariants requires dedicated contract/API tests.

## 18. Checklist Before Concluding an OpenAPI Import and Verification Run

| Item | What Evidence Exists? |
|---|---|
Spec source and commit/build identified | Spec name, version, commit, and running image. |
Valid format/version, references resolve | Parser/linter output, counts of parsed/skipped operations. |
Target is an authorized public staging host | Base URL, `servers` mapping, routing/gateway. |
Operations tracked by path **and method** | Complete inventory, not merging GET and POST. |
Auth/session/role checked | Test accounts, test credentials, and confirmation logs. |
Valid fixtures exist for paths/bodies | Test resource IDs, parameters, and right media types. |
Side-effect endpoints classified | Exclusion list, active scan approval, and cleanup. |
Status/body/schema recorded from real requests | Redacted sensitive-data evidence. |
Gateway/WAF and SPA fallback reconciled | Response source and request ID/logs when available. |
Undocumented operations evaluated via independent sources | Route inventory/telemetry/contracts beyond the spec. |
NOT_COVERED/ERROR states recorded separately | Not confused with PASS or zero vulnerabilities. |
Owner and regression test exist for drift | Ticket, spec/code/config changes, release decision. |

## 19. Summary

**OpenAPI is an intended map of the API, not an automatic measurement of the running system.** Importing the spec into ZAP helps discover paths, methods, parameters, schemas, and security requirements, but an operation is only verified when backed by actual requests/responses in the **right environment, role, session, and data state**.

The proper workflow is **identify spec source and version → inspect `servers` and references → import into tool → compare paths/methods → run safe smoke/contract tests → correlate gateway/service logs → classify discrepancies → perform security and regression testing**. Record operations left untested due to authentication, WAF, missing fixtures, or side-effect risks separately; never convert them into safe results.

In the **DEVSECOPS_SAST_DAST** module, combining OpenAPI discovery with **SAST via Semgrep/CodeQL**, **DAST via OWASP ZAP**, and **API security/contract tests** provides visibility into both source code and runtime behavior. The value of a scan lies not in how many endpoints the tool displays, but in **contract-matching evidence, explainable coverage, and transparently disclosed gaps**.
