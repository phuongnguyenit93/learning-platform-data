# Importing OpenAPI and Preparing Valid API Request Data

## Lesson Objectives

A **DAST** scan using OWASP ZAP can complete with very few alerts yet still **have tested zero critical APIs**. Often the cause is not missing attack rules, but preparation: the tester imported the wrong OpenAPI spec, the base URL points to an unauthorized environment, path parameters use non-existent IDs, tokens expired, request bodies lack required fields, or the scanner only received HTTP 400/401/403. If initial requests **never pass through valid business flows**, the scanner never reaches the code paths needing evaluation.

This lesson belongs to the **DAST with ZAP** chapter of module **DEVSECOPS_SAST_DAST**, which aims to distinguish SAST from DAST, practice analyzing source code and running apps with Semgrep, CodeQL, and ZAP, and integrate testing into CI/CD. The focus here is **importing an OpenAPI definition and preparing a valid, scoped, authenticated, and safe set of API test requests** before security evaluation.

After this lesson, you can:

- Explain why **OpenAPI is an API description, not proof that endpoints were tested**.
- Read key OpenAPI fields: **servers, paths, methods, parameters, requestBody, content, schemas, examples, securitySchemes, security**, and **$ref**.
- Prepare an OpenAPI definition with an **accurate staging base URL**, avoiding accidentally sending requests to production or third-party services.
- Import OpenAPI via **ZAP Desktop**, **Automation Framework**, or **ZAP API Scan** within approved scope.
- Prepare **path IDs, query values, headers, JSON bodies, tokens, and test accounts** to traverse valid flows.
- Distinguish **authentication**, **authorization**, **request validity**, and **coverage**; never treat an isolated HTTP 2xx as sufficient testing.
- Build an **operation × method × role × fixture** matrix, record coverage gaps, and diagnose 400/401/403/404/429/5xx errors.
- Configure preflight, allowlists, rate limits, read-only phases, data safety, and CI/CD gates.
- Combine SAST with DAST to verify findings and manage false positives/false negatives with evidence.

## 1. Why Are Valid Requests Needed Before DAST Has Value?

**SAST** inspects source code without sending HTTP requests; **DAST** evaluates the behavior of a running application. ZAP cannot test logic behind an operation if requests are always rejected immediately at the schema, authentication, or routing layer.

Example of a quoting API:

~~~http
POST /api/v1/quotes HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <TEST_TOKEN>

{"itemId":"item-0001","quantity":2}
~~~

Suppose in an **isolated, test-authorized staging environment**, `item-0001` is a valid synthetic product, the token belongs to a test USER account, and this POST endpoint is confirmed by the system owner **not to create orders or persistent side effects**. In that case, a 200 response with quote JSON can indicate the request reached the logic needing observation.

Conversely:

~~~http
POST /api/v1/quotes HTTP/1.1
Host: staging.example.test
Content-Type: application/json

{"itemId":"does-not-exist","quantity":"abc"}
~~~

If this request always receives 400 or 401, it may only exercise **validation/authentication** without passing into the core quoting logic. That provides insufficient grounds to claim ZAP tested the underlying logic.

### Two Different Objectives

| Phase | Question | Example Signal of Success |
| --- | --- | --- |
| **Preparing valid requests** | Did the scanner actually reach the valid code path? | Right host, right principal, existing ID, schema-valid body, contract-matching response |
| **Security testing** | When varying valid inputs/states, does the app exhibit security flaws? | DAST observation + impact inspection and triage |

This is an **orienting order**, not a claim that every security test must start from 200: **401/403, 400, and 404** can also be **expected outcomes** of **negative security tests**. What matters is that **each request is paired with an expected outcome**.

### Overall Workflow

~~~mermaid
flowchart TD
    A["Reviewed OpenAPI"] --> B["Confirm scope and staging target"]
    B --> C["Import definition into ZAP"]
    C --> D["Inventory operations/methods and parameters"]
    D --> E["Prepare synthetic fixtures, path IDs, bodies, auth"]
    E --> F["Preflight: right deploy, principal, response, side effects"]
    F --> G{"Baseline request valid and safe?"}
    G -->|No| H["Fix spec/fixture/auth; record coverage gap"]
    H --> F
    G -->|Yes| I["Passive observations / approved active checks"]
    I --> J["Triage findings and reconcile API coverage"]
    J --> K["CI/CD report + retest on exact revision"]
~~~

**Do not run an active scan immediately after importing an arbitrary OpenAPI file.** Importing can generate HTTP requests; active scanning can also send many input-mutating requests, including methods with side effects.

## 2. What Does OpenAPI Contain and Not Contain?

OpenAPI describes the **API interface contract**: relative URLs, HTTP methods, parameters, body schemas, responses, authentication schemes, and data examples. The ZAP OpenAPI add-on can use this information to **discover/import API requests**.

| Component | Contents | Role in DAST Preparation |
| --- | --- | --- |
| **openapi / info** | Spec version, API name and version | Know spec origin and compatibility |
| **servers** | Base URL, scheme, authority, base path | Identify target; check to avoid production |
| **paths** | List of paths | Build inventory, detect missing APIs |
| **get/post/put/patch/delete...** | Operations by HTTP method | Plan safe method policy |
| **parameters** | path, query, header, cookie | Construct requests with valid values |
| **requestBody** | Content type and body schema | Prepare JSON/multipart/form as required |
| **responses** | Status codes, body schemas, and content types | Check expected–observed |
| **components.schemas** | Data types and constraints | Create fixtures matching types/required/enums |
| **components.securitySchemes** | Bearer, API key, OAuth2... | Know which auth mechanisms to configure |
| **security** | Which operation requires which scheme | Design users/roles in ZAP and API tests |
| **$ref** | Schema/parameter/... references | Resolve safely for full definitions |
| **examples / example** | Sample data | Starting point for fixtures, but must be reviewed |

**OpenAPI does not fully describe business authorization policies**, such as USER A not reading USER B's objects or DELETE requiring approval. Nor does it supply valid passwords/tokens, session refresh flows, real fixture IDs, or side-effect safety rules. Those must be prepared separately.

### OpenAPI Versions

The ZAP OpenAPI add-on supports multiple Swagger/OpenAPI versions, including **2.0, 3.0, and 3.1** per add-on documentation, though exact features and real compatibility depend on ZAP version, add-on version, parser, specific schemas, and content types. Pin versions and check import warnings; do not look solely at the number of generated paths.

Reference: [ZAP OpenAPI Support Documentation](https://www.zaproxy.org/docs/desktop/addons/openapi-support/).

## 3. Minimal OpenAPI 3.0.3 for a Test Environment

This is a **hypothetical definition for a lab**, using a hostname under example domain **staging.example.test**, not representing a live system. It describes three operations: listing a catalog, viewing an item, and calculating a **test price quote**. It excludes data-deletion APIs.

~~~yaml
openapi: 3.0.3
info:
  title: Synthetic Catalog & Quote API
  version: "1.0.0"
  description: "For isolated staging use only under approved testing"

servers:
  - url: https://staging.example.test/api/v1
    description: "Authorized staging target only"

paths:
  /items:
    get:
      operationId: listItems
      summary: "List test items"
      security: []
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 50
          example: 5
      responses:
        "200":
          description: "Sample list"
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: "#/components/schemas/Item"

  /items/{itemId}:
    get:
      operationId: getItem
      summary: "Test item details"
      security: []
      parameters:
        - name: itemId
          in: path
          required: true
          schema:
            type: string
            pattern: "^item-[a-z0-9]{4}$"
          example: item-0001
      responses:
        "200":
          description: "Item details"
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Item"
        "404":
          description: "Item not found"

  /quotes:
    post:
      operationId: calculateQuote
      summary: "Calculate test quote without persisting an order"
      security:
        - TestBearer: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/QuoteRequest"
            examples:
              validQuote:
                summary: "Quote using synthetic fixture"
                value:
                  itemId: item-0001
                  quantity: 2
      responses:
        "200":
          description: "Test quote"
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/QuoteResponse"
        "400":
          description: "Invalid input"
        "401":
          description: "Unauthenticated"

components:
  securitySchemes:
    TestBearer:
      type: http
      scheme: bearer
      bearerFormat: JWT

  schemas:
    Item:
      type: object
      required: [id, label]
      properties:
        id:
          type: string
          example: item-0001
        label:
          type: string
          example: Synthetic item

    QuoteRequest:
      type: object
      required: [itemId, quantity]
      additionalProperties: false
      properties:
        itemId:
          type: string
          example: item-0001
        quantity:
          type: integer
          minimum: 1
          maximum: 5
          example: 2

    QuoteResponse:
      type: object
      required: [itemId, quantity, total]
      properties:
        itemId:
          type: string
        quantity:
          type: integer
        total:
          type: number
          format: double
~~~

### Reading This Spec Properly

- **servers.url** points to hypothetical staging; if importing a real file, verify the URL is approved.
- **paths** append after base path **/api/v1**. Thus `GET /items` becomes **GET /api/v1/items** on that server.
- **{itemId}** is a placeholder, not a literal string to send verbatim. It needs an **existing** fixture ID.
- **example** helps construct samples but **does not guarantee the data exists** on staging.
- **security: []** in the two GETs is a **public hypothetical contract** example; never strip authentication from a real API just to simplify testing.
- **TestBearer** describes the bearer scheme; it **does not supply a token** to ZAP.
- **QuoteRequest.quantity** requires an integer from 1–5; a string `"2"` may be rejected by the application.
- **POST /quotes** is *assumed* not to persist data. Verify the implementation and obtain owner consent before letting tools call it automatically.

### A Small Edit Can Point a Scan at the Wrong Target

If a spec downloaded from production has:

~~~yaml
servers:
  - url: https://api.production.example.test/v1
~~~

**Do not import and run immediately.** Use a reviewed derived spec/target override for staging, check host/port/base path, and block egress outside the allowlist. The production URL in the example is still a **fictional hostname** illustrating the risk.

## 4. Distinguishing Import Success from Valid API Requests

These are two separate steps:

| Step | Output | Does Not Guarantee |
| --- | --- | --- |
| **Parse/import OpenAPI** | ZAP records paths, methods, and can build request messages/data-driven nodes | Host availability, ID existence, valid token, or request reaching core logic |
| **Send contract-valid request** | HTTP response matching expected schema/role/fixture | Absence of security vulnerabilities |
| **Security testing** | Observations under specific test conditions, with triage | Whole system has no vulnerabilities |

For example, having **30 operations imported** but **0 operations receiving contract-valid responses** cannot be reported as "DAST coverage 30/30." Separate:

1. **Imported operations**: the tool understood the definition.
2. **Attempted operations**: a request was sent.
3. **Valid-baseline operations**: passed a valid request/response exchange.
4. **Security-tested operations**: received appropriate security tests with reliable results.

An operation counts toward item 4 only with clear evidence it was tested—not merely because it appears in the Sites Tree.

## 5. Inspecting the OpenAPI Source Before Importing

Do not treat an arbitrary OpenAPI URL as trusted input. A spec can include **out-of-scope server URLs, multiple redirects, external $refs, admin endpoints, or side-effect-producing request bodies**.

### Document Preflight

1. Identify the **API owner**, spec version, publication date, and corresponding commit/deploy.
2. Check **schema validation** and completeness of paths/methods.
3. Audit **servers** at root/path/operation levels; confirm all environments are authorized.
4. Audit **$ref** for external HTTP or file references; resolve only along an approved allowlist.
5. Audit **security/securitySchemes**, especially public operations, differing roles, or session needs.
6. Classify **safe read / state-changing / administrative / destructive** by implementation, not HTTP method name alone.
7. Audit **examples**: must not contain tokens, credentials, PII, production IDs, or customer data.
8. Verify **base path, TLS, proxy, DNS, and network egress** from the runner/container.
9. Compare against the **actual route inventory** and flag endpoints missing from the spec.
10. Record the spec file version/SHA to reproduce results.

### Choosing File vs. URL Source?

| Source | Advantages | Risks to Mitigate |
| --- | --- | --- |
| **Local file pinned in artifact** | Stable version, easy to review/diff | Can drift stale; `$ref` paths and `servers` need review |
| **Staging OpenAPI URL** | Can stay synced with deploy | DNS/TLS/auth/redirects; content can change across runs |
| **Build-generated spec** | Tied cleanly to source revision | Build may not reflect runtime gateway/routing |
| **Production spec** | Describes live served API | Never scan production as the target automatically |

If **servers.url** must be adjusted for staging, prefer a **reviewed derived spec**, or use ZAP's **Target URL override** field when available. Never silently alter spec contents in a way that breaks provenance.

## 6. Importing OpenAPI via ZAP Desktop

Per the **OpenAPI Support** add-on docs, ZAP Desktop provides **Import → Import an OpenAPI definition**. Menu names can vary by UI/version; ensure the add-on is installed.

### Procedure

1. Open ZAP in an **authorized lab/staging environment** using a dedicated session.
2. Check **ZAP version and OpenAPI add-on**; verify network reachability from ZAP to staging.
3. Configure **Context**, include/exclude regexes for the authorized host/base path and operations.
4. Under **Import**, choose to import OpenAPI **from file** or **URL** after review.
5. Fill in **Target URL** to override staging accurately if the spec's server is unsuitable.
6. Select **Context** and **User** if appropriate and authentication is configured.
7. Set **Max Messages** according to request budget; do not rely on it as the sole load limiter.
8. Run the import and inspect **progress, warnings, request history, and Sites Tree**.
9. Verify hosts/methods/paths/path variables actually match the inventory.
10. **Stop to verify data and authorization** before running an active scan.

### Important Warnings About Import

OpenAPI Support documentation notes that importing generates messages and can **follow redirects**. The **Max Messages** field is a **soft limit**; actual messages can exceed it due to redirects. If a Context is selected, endpoints matching the context are added; excluded endpoints may not be imported, and path parameters can create **data-driven nodes**.

Thus **importing is not a purely offline operation**. Always protect with allowlists/egress/permissions rather than relying solely on the Max Messages number.

Reference: [ZAP OpenAPI Support — UI, Context, and Max Messages](https://www.zaproxy.org/docs/desktop/addons/openapi-support/).

## 7. Importing OpenAPI via Automation Framework

The ZAP Automation Framework supports the **openapi** job with parameters such as **apiFile, apiUrl, context, user, targetUrl, maxMessages**. This is suited for repeatable CI/CD workflows.

### 7.1. Import Job Skeleton

~~~yaml
# THIS IS ONLY A FRAGMENT of the jobs section in an Automation Framework plan.
# Context "staging-catalog" and user "qa-user" must be defined
# and tested separately in the environment/context section.
jobs:
  - type: openapi
    parameters:
      apiFile: "/zap/wrk/openapi-staging.yaml"
      context: "staging-catalog"
      user: "qa-user"
      targetUrl: "https://staging.example.test/api/v1"
      maxMessages: 30
~~~

This YAML snippet is an **illustrative fragment for the `openapi` job per add-on docs**, **not a complete Automation Framework plan**: you still need env/context/users, file paths, networking, config/secret policy, and version verification. Never assume **maxMessages: 30** is a hard limit or guarantees all requests are safe.

### 7.2. Job Sequencing in Automation

~~~mermaid
flowchart TD
    A["Environment + Context + Users"] --> B["OpenAPI import job"]
    B --> C["Check imported operation inventory"]
    C --> D["Baseline requests + authentication verification"]
    D --> E{"Coverage and safety achieved?"}
    E -->|No| F["Stop, report incomplete, fix fixtures"]
    E -->|Yes| G["Passive checks / approved active policy"]
    G --> H["Reports + gate + cleanup"]
~~~

Automation Framework **runs jobs in the configured order**. For authenticated scans, **defining User/Context in the plan does not guarantee login succeeds**; you need an appropriate preflight or test/health/verification step. An import with 0 warnings still does not confirm API coverage.

Reference: [ZAP OpenAPI Automation Framework](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/) and [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/).

## 8. ZAP API Scan Docker: Understand Defaults Before Running

ZAP provides the **API Scan packaged script**: **zap-api-scan.py**, which accepts an OpenAPI definition from a URL or file. Per official documentation, **its default mode imports the API definition and then runs Active Scan** against discovered URLs. This is **not a spec-read-only command** and **not a harmless health check**.

### 8.1. Command Used Only After Testing Authorization

~~~bash
# Example for Linux CI shell, applicable only to approved lab/staging.
# openapi-staging.yaml is prepared beforehand in dast-artifacts.
# -S: safe mode, skips Active Scan and runs a baseline-style scan.
docker run --rm \
  -v "$(pwd)/dast-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-api-scan.py \
    -t /zap/wrk/openapi-staging.yaml \
    -f openapi \
    -S \
    -r zap-api-report.html \
    -J zap-api-report.json
~~~

**Note:** this command is a **training example only**, not executed in this article. On Windows/PowerShell or other container runners, mount path syntax may need adjustment. The **stable** image tag is floating; production CI should **pin a reviewed image digest**. Although **-S skips Active Scan**, the import/discovery phase and certain processing requests can still interact with the target, so hosts/methods and fixtures must be constrained before running.

### 8.2. Meaning of Key Options

| Option | Meaning |
| --- | --- |
| **-t** | URL or file of the OpenAPI definition to import |
| **-f openapi** | Selects the API definition format |
| **-S** | Packaged script safe mode: skips active scan, performs baseline-style scan |
| **-r** | HTML report filename |
| **-J** | JSON report filename |
| **-n** | Context file when running an authenticated scan |
| **-U** | User defined in the context when supported by script/version |
| **-T** | Time limit to wait for ZAP startup and passive scan per script |

API Scan documentation describes exit codes **0 = success, 1 = at least one FAIL, 2 = WARN without FAIL, 3 = other error** within that script's context. **Do not confuse exit 2 with a scanner connection error**, and do not equate exit 0 with "100% secure API": inspect **alerts, scan completeness, operation coverage, and rule scope**. Options/exit codes depend on script version; verify against pinned CLI docs.

Reference: [ZAP API Scan — usage, safe mode, and exit codes](https://www.zaproxy.org/docs/docker/api-scan/).

### 8.3. Why Not Use Default Active Scan Immediately?

A real spec can contain:

- **POST /orders**, **POST /payments**, **POST /invitations** causing side effects.
- **PUT/PATCH** changing configuration or permissions.
- **DELETE** deleting records.
- **GET** with side effects from poor API design, such as report-triggering paths.
- Endpoints calling external services, sending emails/SMS, or queuing jobs.

Active Scan can mutate inputs and send many requests. Enable it only after establishing **explicit scope, rate/concurrency caps, fixture reset plans, service owner approval, a kill switch, and safety evidence**. Never treat a flag named *safe* as permission to scan production.

## 9. Importing via ZAP CLI and Comparing Three Execution Modes

Besides Desktop/Automation Framework/packaged API script, the OpenAPI add-on has **startup options** such as **-openapifile**, **-openapiurl**, and **-openapitargeturl** per docs. Each path serves a different purpose.

| Mode | Best Used When | Must Understand |
| --- | --- | --- |
| **Desktop import** | Initial exploration, inspecting Sites/History, debugging auth | Reviewer actively verifies target and messages |
| **OpenAPI add-on CLI import** | Loading spec into a ZAP session in custom automation | Import does not automatically wait for all security checks |
| **Automation Framework openapi job** | Workflows with contexts/users, requestor, tests, and reports | Requires configuring plan, job order, scope, and status checks |
| **Docker zap-api-scan.py** | Packaged API scan with reports/exit codes | **Active by default**; use `-S` when active is unauthorized |

Illustrative example of import options at ZAP startup (not packaged API Scan):

~~~bash
# Illustrative syntax; run from where ZAP is installed.
# Only import against an authorized target with controlled egress.
./zap.sh -cmd \
  -openapifile /approved/fixtures/openapi-staging.yaml \
  -openapitargeturl https://staging.example.test/api/v1
~~~

Getting import options to behave as desired and produce sessions/reports may require additional ZAP runtime flags. **Do not treat this illustration as a complete pipeline.** For multi-step CI, Automation Framework generally expresses jobs, contexts, tests, and reports more clearly.

## 10. From Schema to Valid Request: Specifying All Required Inputs

A valid request usually depends on more than **URL + method**:

\[
\text{Valid baseline} =
\text{Right target}
\land \text{Right method/path}
\land \text{Valid parameters}
\land \text{Valid body}
\land \text{Valid principal}
\land \text{Valid fixture/state}
\]

This is a **logical formula to remember**, not a sufficient condition for **security correctness**. For example, an API may return 200 yet return another tenant's data—an authorization flaw despite a schema-valid request.

### Parameter Types

| Type | Example | Common Mistake | How to Prepare |
| --- | --- | --- | --- |
| **Path** | `/items/{itemId}` | Sending literal `"{itemId}"` or non-existent ID | Create synthetic record, use actual returned ID |
| **Query** | `?limit=5` | Wrong type/range, wrong encoding | Derive from schema + boundary tests |
| **Header** | `Authorization`, `X-Request-Id` | Missing header or pasting real token into spec | Inject credentials from secret store, redact logs |
| **Cookie** | session cookie | Expired session or wrong domain/path | Tested ZAP Context/Session Management |
| **Request body** | JSON `itemId`/`quantity` | Missing required fields, wrong types, wrong content type | Use schema-compliant JSON fixtures |
| **Multipart** | file, form fields | Mock body with wrong encoding/part name | Synthetic file fixture and supported parser |

### Do Not Confuse Schema-Valid with Business-Valid

OpenAPI may state **itemId is a string**, while the backend requires the item to exist and be active for sale. Schema may state **quantity ≥ 1**, while quoting a specific item also requires quota, role, stock state, or tenant alignment. Thus you need **seeded fixtures** and actual response verification, not JSON schema validation alone.

## 11. Path Parameters: Create Resources First, Then Access Them

For path **/items/{itemId}**, ZAP can recognize it as a **data-driven** path, especially when imported into a selected Context. However, if ZAP uses a default placeholder, generating the URL **does not prove the item is valid**.

### Fixture Contract

~~~yaml
fixture_record:
  environment: "isolated-staging"
  dataset_version: "synthetic-catalog-v3"
  item:
    key: "catalog-item-main"
    id: "item-0001"
    label: "Synthetic item"
    active: true
  expected:
    method: "GET"
    path: "/api/v1/items/item-0001"
    status: 200
    response_fields: ["id", "label"]
    side_effect: "none"
~~~

This is an **internal fixture model**, not native ZAP config. It must be paired with a **seed/reset process and evidence that the ID exists in the staging database**.

### Preparation Flow

1. Seed the test item in the approved environment, or fetch the ID from a fixture-only read API.
2. Ensure the ID belongs to the intended **tenant/principal**.
3. Verify `GET /items/item-0001` with a low-impact request.
4. Confirm **200 + matching id + valid schema**, not merely 200 from an HTML login page.
5. Record the ID in the run's **fixture manifest**; never hard-code production IDs.
6. If substituting URLs in ZAP, use **data-driven nodes/Form Handler/requestor or an HTTP test harness** appropriate for your version.

### Common Mistake

~~~http
GET /api/v1/items/{itemId} HTTP/1.1
Host: staging.example.test
~~~

This is not a valid request if the API requires a concrete ID. A **404** response may just mean the placeholder was unreplaced; a scanner repeatedly hitting 404 cannot evaluate the underlying business logic.

## 12. Query Parameters and Boundary Values

OpenAPI defines **limit** as an integer from 1 to 50. Three data groups can be prepared:

| Group | Example | Goal |
| --- | --- | --- |
| **Valid baseline** | `limit=5` | Confirm API executes the success path |
| **Valid boundaries** | `limit=1`, `limit=50` | Verify proper behavior at boundaries |
| **Invalid negatives** | `limit=0`, `limit=51`, `limit=abc` | Verify validation, expecting 400 or matching contract error |

Note: this is **request correctness testing**, not automatically testing SQLi, SSRF, or other vulnerabilities. In active DAST, values may be mutated to probe security controls, but only with controlled **scope, side effects, and test budgets**.

### Encoding

Query strings with spaces, **&**, **?**, or Unicode require proper URL encoding. If a request fails due to encoding, the tester must fix **request assembly** rather than concluding the app resists injection.

Example URL with query:

~~~http
GET /api/v1/items?limit=5 HTTP/1.1
Host: staging.example.test
Accept: application/json
~~~

For complex query values, use an HTTP client with proper **parameter encoding** instead of manually concatenating unescaped fragments.

## 13. JSON Bodies: Right Types, All Required Fields, Right Content Type

For **POST /quotes**, sample valid body:

~~~json
{
  "itemId": "item-0001",
  "quantity": 2
}
~~~

Send:

~~~http
POST /api/v1/quotes HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN>
Content-Type: application/json
Accept: application/json

{"itemId":"item-0001","quantity":2}
~~~

### Common Failure Cases

| Request | Issue | Expectation in a Validation Test |
| --- | --- | --- |
| `{"itemId":"item-0001"}` | Missing `quantity` | 400 or corresponding schema error |
| `{"itemId":"item-0001","quantity":"2"}` | `quantity` is a string | May be rejected; depends on coercion policy |
| `{"itemId":"item-0001","quantity":0}` | Below minimum | Must match validation contract |
| `{"itemId":"missing","quantity":2}` | Valid schema, non-existent ID | 404/422/400 per API contract |
| Valid body, `Content-Type: text/plain` | Wrong content negotiation | Possibly 415 or contract error |
| Valid body, invalid token | Authentication failed | 401/403 depending on design |

**Do not assume a single status code** across all frameworks. OpenAPI responses are only the published contract; verify against the runtime implementation. If an API intentionally **coerces strings to integers**, the test suite must document that behavior and evaluate security implications rather than assuming every app returns 400.

### Multipart or XML Request Bodies

If an API uses file upload or XML, prepare matching fixtures and parsers. Never convert a file upload to **application/json** just so ZAP imports it easily. ZAP's OpenAPI add-on docs note limitations around **generating XML content** in certain features; verify version/add-on capabilities and supplement with recorded requests/test harnesses if needed.

## 14. $ref, Schema Composition, and Example Data

Real specs often reference multiple schemas via **$ref** and may use **allOf/oneOf/anyOf**, enums, nested objects, and arrays. If generated data omits a branch, the API may reject the request.

### Nested JSON Example

~~~yaml
components:
  schemas:
    QuoteRequest:
      type: object
      required: [itemId, quantity, delivery]
      properties:
        itemId:
          type: string
        quantity:
          type: integer
          minimum: 1
        delivery:
          $ref: "#/components/schemas/Delivery"

    Delivery:
      type: object
      required: [method]
      properties:
        method:
          type: string
          enum: [pickup, courier]
        note:
          type: string
          maxLength: 100
~~~

Valid request under **this schema**:

~~~json
{
  "itemId": "item-0001",
  "quantity": 2,
  "delivery": {
    "method": "pickup",
    "note": "Synthetic QA fixture"
  }
}
~~~

**Reminder:** this is an illustrative variant, not data for direct use against Section 3's OpenAPI without updating that schema. For **oneOf**, constructing an object combining all branches may be invalid; select one valid branch and matching discriminator/required fields. For external **$ref**, control fetch sources so you do not retrieve out-of-scope data or secrets.

### Do Not Trust Every Example in a Spec

Examples can contain:

- Expired IDs.
- Invalidated sample tokens.
- Real emails/names copied from production.
- External storage URLs or webhooks.
- Payloads that corrupt data if re-sent.

Include a **lint/scrub examples** step replacing them with synthetic data and recording **fixture owner/version**. Examples help start testing; they do not create or authorize backend resources.

## 15. Form Handler and ZAP Auto-Generated Values

Per **OpenAPI Support** docs, ZAP can use **default values** when importing definitions; the **Form Handler add-on** lets testers configure supplied values, including object/JSON values where applicable.

However:

- Form Handler fills parameters; it **does not replace authentication**.
- A single configured value may not fit **all users/tenants/operations**.
- Structured data must be verified against **content type, schema, and backend contract**.
- Verify the actual request in **History** rather than assuming ZAP used the exact value.
- Operations requiring an **ID created in a prior step** generally need a **test sequence or test harness**, not just a static value.

### Choosing the Right Data Provisioning Mechanism

| Scenario | Suggested Preparation |
| --- | --- |
| Fixed, low-impact query value | Form Handler or reviewed request template |
| Path ID must exist in staging | Seed fixture and map ID per run |
| Multi-level JSON body | Scrubbed OpenAPI example or requestor/test harness |
| POST creates resource then GET fetches it | Integration test sequence capturing dynamic ID with cleanup |
| Different roles/tokens | Context/User/Session Management and distinct test principals |
| Tenant/object-based authorization | Fixture ownership matrix, expected/observed assertions |

**A scanner auto-generating a schema-valid body can still be business-invalid.** Coverage must be measured by **responses and state checks**, not merely the ability to build requests.

## 16. Authentication: securitySchemes Does Not Make ZAP Log In Automatically

OpenAPI can declare:

~~~yaml
components:
  securitySchemes:
    TestBearer:
      type: http
      scheme: bearer
      bearerFormat: JWT

paths:
  /quotes:
    post:
      security:
        - TestBearer: []
~~~

This **only describes the bearer token requirement**; it does not hand ZAP a valid token, explain how to refresh it, or state its roles/scopes.

### Concepts to Distinguish

| Concept | Example | Must Verify |
| --- | --- | --- |
| **Authentication** | Token identifies test USER principal | Token valid, unexpired, right environment |
| **Authorization** | USER can create quote but not admin items | Permissions, tenant/resource scope accurate |
| **Session management** | Token refresh/cookie rotation | ZAP does not use expired sessions |
| **Authentication verification** | `GET /api/v1/me` returns expected principal | Scanner is genuinely authenticated |
| **Test identity isolation** | USER and ADMIN have separate credentials | Privileged account not used by mistake |

If every private API request gets **401**, DAST **has not tested the authenticated surface**. Using an ADMIN token for every route misses USER permission flaws and widens blast radius on bad requests.

### Implementation in ZAP

ZAP supports **Contexts, Authentication Methods, Session Management, and Users**. Depending on the app, you may use form/JSON/script/browser auth or an appropriate header mechanism. Once configured, verify the **authentication verification response**, not merely that import discovered paths.

For ZAP workflows, official docs recommend verifying authentication in **Desktop** before automating, inspecting requests from the selected user and authentication statistics where relevant.

Reference: [ZAP Automation Framework Authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/) and [ZAP Users](https://www.zaproxy.org/docs/desktop/start/features/users/).

## 17. Bearer Tokens, API Keys, and Cookies: Controlled Credential Injection

APIs may use **Authorization: Bearer**, **X-Api-Key**, session cookies, OAuth2, or custom schemes. Credential injection must match **application, ZAP version, and scope**.

### 17.1. Bearer Token for Test User

Probe request:

~~~http
GET /api/v1/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <USER_TEST_TOKEN>
Accept: application/json
~~~

**/api/v1/me is a hypothetical principal-check endpoint**, not included in Section 3's sample OpenAPI. If the app has no equivalent endpoint, use a safe operation with **identity evidence** approved by the system owner. Never add endpoints to production purely for scanner convenience.

Checks needed:

- Token issued by **staging identity provider**, not a production token.
- Audience, issuer, scope, expiry, and tenant match.
- Returns expected principal/role.
- Upon expiry, process does not silently fall back to anonymous.
- ZAP History stores only token-redacted evidence, or raw data in an access-restricted store.

### 17.2. ZAP Header Authentication

Depending on version, ZAP supports environment variables for **Authentication Headers**, such as **ZAP_AUTH_HEADER_VALUE**, **ZAP_AUTH_HEADER**, and **ZAP_AUTH_HEADER_SITE**. Automation Framework docs stress that these header variables must be set in the **system environment** of the ZAP process; placing them in the plan's **env section** does not automatically activate them.

If using this mechanism:

1. Supply values from a **CI secret store** per job; never write tokens into OpenAPI, scripts, manifests, or logs.
2. Scope **host/site** tightly so headers are never sent to out-of-scope targets.
3. Never share an ADMIN token with jobs running on untrusted PRs.
4. Verify the token was actually attached to intended requests using **redacted evidence**.
5. Verify principal/role and session expiry; header presence does not guarantee auth succeeded.

For multiple roles or refreshable tokens, **Context/Users/Authentication Method** or a dedicated test harness is often better than one global header applied to all requests.

### 17.3. API Keys and Cookies

| Mechanism | What to Prepare | Typical Failure |
| --- | --- | --- |
| Bearer | Staging test token with right issuer/audience/role | 401 from expired token |
| X-Api-Key | Staging-specific key, exact header name | 403 because key lacks scope |
| Cookie session | Login, session management, CSRF if needed | Wrong cookie domain/path, 302 to login |
| OAuth2 | Client/user flow, token/refresh, scopes | ZAP has token but lacks API permissions |
| Custom HMAC | Test signing key, timestamp/nonce | Request rejected for invalid signature |

**Never disable auth, CSRF, HMAC, or TLS validation on the application just to "let ZAP through."** That invalidates representativeness and can open new risks. Configure test identities and request signing properly.

## 18. Verifying Login via Expected–Observed, Not HTTP 200 Alone

An API may return:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<html><title>Login</title>...</html>
~~~

If the scanner expects **application/json** for a private endpoint yet receives a **login page**, **200 does not mean the authorized request succeeded**. Likewise, 302 to login, 401, and 403 on flows expected to succeed are signals needing triage.

### Preflight per Principal

| Account | Identity-Proving Operation | Expected Result | Evidence |
| --- | --- | --- | --- |
| Anonymous | GET public `/items` | 200 + JSON items | Public route works |
| USER-A | GET approved identity endpoint | 200 + principal USER-A | Test user authenticated |
| USER-B | GET identity endpoint | 200 + principal USER-B | Distinct from USER-A |
| ADMIN-QA | GET identity endpoint | 200 + approved role/scope | Not mistakenly using USER token |
| Expired token | GET private identity | 401 or auth-error contract | Scanner detects invalid session |

For each user, record **auth status, response type, principal, token expiry, and expected role/scope**. If no identity endpoint exists, reviewers can use another operation that reliably distinguishes principals.

### Testing Reauthentication

If ZAP runs longer than token lifetime:

1. Use test credentials supporting refresh or configure the proper authentication method.
2. Set up **logged-in/logged-out indicators** or a supported verification strategy.
3. Run a small batch of requests and wait/simulate token expiry in the lab.
4. Verify ZAP reauthenticates the exact same user without switching sessions.
5. Record **INCOMPLETE_AUTH** if private operations go unprocessed.

**Never fix 401 by using an unnecessarily higher-privileged account.** A USER scan must genuinely run as USER.

## 19. Preparing Synthetic Datasets and Fixture Lifecycles

A **schema-valid request** still fails if the resource does not exist. You need a fixture set created, used, and cleaned up cleanly.

### 19.1. Approved Fixture Set

~~~yaml
# Internal fixture manifest design, not native ZAP config.
fixtures:
  dataset_version: "api-dast-synthetic-v4"
  environment: "isolated-staging"
  owner: "catalog-qa"
  tenant_a:
    id: "tenant-qa-a"
    user: "qa-user-a"
    item_id: "item-0001"
    quote_input:
      itemId: "item-0001"
      quantity: 2
  tenant_b:
    id: "tenant-qa-b"
    user: "qa-user-b"
    item_id: "item-0002"
  admin:
    user: "qa-admin"
    scope: "approved-admin-test-only"
  cleanup:
    reset_required: true
    owner: "staging-service-owner"
  secrets:
    storage: "CI secret manager"
    record_in_report: false
~~~

IDs in the manifest are **synthetic illustrative data**, not real accounts or keys. In deployment, ensure fixtures are **actually seeded**, each account has accurate permissions, and state is isolated across parallel jobs.

### 19.2. Fixture Lifecycle

~~~mermaid
flowchart TD
    A["Create run-specific namespace/dataset"] --> B["Seed records and test principals"]
    B --> C["Verify owner/tenant/scope and state"]
    C --> D["Send valid baseline requests"]
    D --> E["Approved DAST/negative tests"]
    E --> F["Compare side effects with expected state"]
    F --> G["Cleanup or reset dataset"]
    G --> H["Store redacted report + provenance"]
~~~

### 19.3. When Static Fixtures Are Insufficient

- Server-generated resource IDs that change every run.
- Operations requiring an **idempotency key** or single-use token.
- Stateful workflows, e.g., quotes allowed only while an item is available.
- Data that cannot be shared between USER-A and USER-B without masking permission bugs.
- Requests sending emails or webhooks to external destinations.

In such cases, use a **setup/test/teardown sequence** via API integration tests or an owner-approved test harness. ZAP can proxy/observe that sequence's traffic to add coverage rather than forcing one hard-coded ID across every request.

## 20. Operation × Role × Test Data Matrix

An OpenAPI spec can hold many operations sharing a path with different methods. Coverage is meaningful only when **principal, fixture, and expected result** are known.

### Example Matrix for the Hypothetical API

| Operation | Principal | Fixture | Expected Baseline | Scope |
| --- | --- | --- | --- | --- |
| `GET /items` | Anonymous | `limit=5` | 200, JSON list | Allowed import and passive |
| `GET /items/{itemId}` | Anonymous | existing `item-0001` | 200, right item ID | Allowed import and passive |
| `GET /items/{itemId}` | Anonymous | `item-missing` | 404 per contract | Negative validation |
| `POST /quotes` | USER-A | `item-0001`, `qty=2` | 200 JSON quote | Only after confirming no side effects |
| `POST /quotes` | Anonymous | valid body | 401 per contract | Negative auth |
| `POST /quotes` | USER-B | item outside B's scope, if policy requires | 403/404 per policy | Separate authorization test |
| `DELETE /items/{itemId}` | ADMIN-QA | seeded item | Do not run by default | Needs separate approval/reset |

**The DELETE row is a hypothetical operation added to illustrate policy; it is not in Section 3's sample OpenAPI.** Similarly, USER-B being blocked from another tenant's item **applies only if business policy actually mandates ownership**. Never assume 403 is the expected outcome for a public catalog API.

### Request Categories

1. **Valid positive baseline:** ensures requests reach business logic.
2. **Invalid input:** verifies validation; do not mix into valid-baseline coverage.
3. **Unauthenticated negative:** verifies rejection without a token.
4. **Unauthorized negative:** authenticated principal lacking permission/object scope.
5. **Approved state-changing:** run only with fixtures, limits, and cleanup.

**Do not lump these categories into a single "requests returning 200" metric.** A **passing** negative auth test can return 401/403, while a **failing** positive baseline can also return 401/403.

## 21. Object-Level Authorization: OpenAPI Does Not Know Ownership

Example of a separate API:

~~~http
GET /api/v1/orders/order-qa-a HTTP/1.1
Host: staging.example.test
Authorization: Bearer <USER_A_TOKEN>
~~~

Assume **order-qa-a** belongs to USER-A. To test BOLA/IDOR under approved permissions, compare the same object with USER-B:

~~~http
GET /api/v1/orders/order-qa-a HTTP/1.1
Host: staging.example.test
Authorization: Bearer <USER_B_TOKEN>
~~~

If policy states USER-B cannot view USER-A's order, the expectation is **receiving no data belonging to USER-A**, whether via 403/404 or an agreed denial convention. Reviewers should also inspect **body, response size, logs, and side effects** to rule out data leaks despite denial status.

**This scenario illustrates a different API**, absent from Section 3's catalog OpenAPI; an authorization contract and corresponding ownership fixtures are needed before running.

### Why ZAP Import Does Not Solve Authorization Alone

A spec may only say:

~~~yaml
paths:
  /orders/{orderId}:
    get:
      security:
        - TestBearer: []
~~~

It does not define **which orderId belongs to USER-A**, **whether USER-B may view it**, or what audit records access creates. DAST needs a **role/tenant matrix and expected business assertions**, not just type-valid path parameters.

## 22. Distinguishing Safe Operations from Side-Effect Operations

You cannot judge safety from HTTP method alone:

| Operation Type | Risk When ZAP Sends Many Requests | Rule |
| --- | --- | --- |
| GET reading public catalog | Load/rate limit/cache, still possible bug side effects | Allowed within budget |
| GET downloading large file/export | Consumes CPU/bandwidth, may hold sensitive data | Confirm scope/quota |
| Pure-calculation POST | Can consume resources or write audit logs | Test only after verifying implementation |
| POST creating order/sending email | Creates records, emails/SMS, queue jobs | Exclude from active scan by default |
| PUT/PATCH configuration | Changes state or permissions | Test fixtures/rollback and owner approval |
| DELETE resource | Deletes data | Do not scan by default |
| POST payment/refund | Financial side effects, external transactions | Exclude from automated DAST except specialized lab |

### When State-Changing Operations Must Be Tested

- Require an **isolated environment**, mocking downstream services where appropriate.
- Have **synthetic records** and scoped execution authorization.
- Generate **idempotency keys** if supported and understand key semantics.
- Cap **RPS, concurrency, request count, and runtime**.
- Design **rollback/cleanup** and mechanisms to verify side effects.
- Stop if target 5xx/latency spikes abnormally or out-of-allowlist requests appear.
- Do not automatically retry a sent POST whose response was lost without verifying whether it already executed.

**Never send active payloads to live systems, external services, or user data without permission.** You can practice OpenAPI import and request validation completely using staging/mocks.

## 23. Valid Responses Require Checking More Than Status Code

A solid baseline checks all of:

- **HTTP status** per scenario.
- **Content-Type**, JSON schema, and required fields.
- **Principal/tenant/object identity** when accessing authorized data.
- **Business content**: fixture ID, quantity, total, status.
- **Redirect chain**: no silent redirect to login or out-of-scope hosts.
- **Side effects**: no unexpected records/jobs/emails created.
- **Deployment identity**: header/version/build digest or owner-provided evidence.
- **Errors/latency**: requests do not destabilize the app.

### Easily Misinterpreted Responses

~~~text
Request: POST /api/v1/quotes, expected 200 application/json

Case A: HTTP 200 + HTML login page
  -> INCOMPLETE_AUTH, do not count as valid baseline

Case B: HTTP 200 + JSON for another principal's item
  -> Possible authorization/data-integrity issue

Case C: HTTP 400 + schema error because quantity is string
  -> INVALID_INPUT for valid-baseline, not a vulnerability

Case D: HTTP 401 + expired token
  -> SESSION/AUTH_FAILURE, needs reconfiguration

Case E: HTTP 200 + right quote, no out-of-policy side effects
  -> Valid baseline in scope, not yet security certification
~~~

**A contract-matching response does not mean the system has no vulnerabilities.** It only shows the baseline request is valid; follow-on security checks remain necessary.

## 24. Measuring Real Coverage After Import

Recommended distinction across at least five levels:

| Level | Metric | Meaning |
| --- | --- | --- |
| **Spec inventory** | Mandatory operations per reviewed OpenAPI | Expected denominator |
| **Imported** | Operations recorded by ZAP from spec | Parser/discovery coverage |
| **Attempted** | Operations for which a request was actually sent | Request execution coverage |
| **Valid baseline** | Operations with schema/principal/business-state-valid requests | Reachable functional coverage |
| **Security tested** | Operations with appropriate security tests and evidence | Security test coverage |

### Coverage Calculation Example

Suppose there are **8 mandatory operations** in approved scope:

~~~text
Required API operations    : 8
Imported into ZAP          : 8
Requests attempted         : 8
Valid baseline achieved    : 6
Security tests completed   : 4
Remaining issues:
  - 1 operation returns 401 with expected USER credential
  - 1 operation returns 404 because fixture ID missing
  - 2 valid operations not covered by approved security tests yet
~~~

\[
\text{Valid baseline coverage} = \frac{6}{8} = 75\%
\]

\[
\text{Security-tested coverage} = \frac{4}{8} = 50\%
\]

Both are **internal metrics against a defined matrix**, not native ZAP metrics. Even with **8/8** imported, **full DAST coverage** is not yet achieved. When operations span multiple roles, the unit can be **operation × principal × fixture** rather than operation alone.

### Handling Endpoints Outside OpenAPI

ZAP may receive traffic from browsers, proxied API regression tests, or other discovery while the spec omits a new route. Categorize:

- **Documented and tested**.
- **Documented but not tested**.
- **Observed but undocumented**.
- **Out of scope by reviewed policy**.

Do not automatically add every observed endpoint to active scan; verify scope and owner. Any **documented operation excluded from testing** must also have a rationale rather than turning into 0 findings.

## 25. Diagnosing Failures During Import and API Calls

Errors from **OpenAPI parser**, **network**, **authentication**, **request assembly**, **business state**, and **scan policy** must be separated. Retrying a schema error will not make a body valid; raising RPS to bypass HTTP 429 can cause overload.

| Symptom | Possible Cause | First Verification Step | Suggested Status |
| --- | --- | --- | --- |
| OpenAPI fails to import | Broken YAML/JSON, unsupported spec version/feature | Validate spec, inspect add-on/import warnings | FAILED_IMPORT |
| Import misses some paths | Context excludes, unresolved `$ref`, invalid operation | Diff spec inventory with ZAP Sites/History | INCOMPLETE_IMPORT |
| URL duplicates `/api/v1` | Bad `servers` + target override/base path combination | Compare final URL in History | WRONG_TARGET_PATH |
| Requests hit non-staging host | Bad `servers`/redirect/`$ref`, ineffective override | Stop and inspect egress/proxy | STOPPED_FOR_SCOPE |
| DNS/TLS/connection refused | Runner cannot reach host, wrong cert/proxy | Health/DNS/TLS preflight | UNREACHABLE |
| HTTP 400 | Bad body/schema/query or expected validation | Compare actual request against OpenAPI/contract | INVALID_BASELINE or expected negative |
| HTTP 401 | Missing/expired token, wrong audience/issuer | Identity preflight, redacted auth logs | INCOMPLETE_AUTH |
| HTTP 403 | Missing scope/role/CSRF or expected authz denial | Check principal and operation matrix | AUTHZ_CHECK or INCOMPLETE_AUTHZ_SCOPE |
| HTTP 404 | Wrong base path, missing ID, permission-masked resource | Check route, seeded ID, role | MISSING_FIXTURE/WRONG_PATH or expected negative |
| HTTP 405 | Wrong HTTP method | Check paths + operation method | INVALID_REQUEST |
| HTTP 415 | Wrong Content-Type | Check `requestBody.content` | INVALID_CONTENT_TYPE |
| HTTP 429 | Rate limited | Stop/throttle down, consult owner | STOP_FOR_RATE_LIMIT |
| HTTP 5xx | App/staging error, possibly from malformed input | Correlation ID, staging logs, load/health | TARGET_ERROR, needs triage |
| HTML login instead of JSON | Redirect/auth session failure | Check final URL, content type, principal | INCOMPLETE_AUTH |
| ZAP reports 0 alerts, History only 401 | Authenticated routes never tested | Count valid baselines, check user | INCOMPLETE_COVERAGE |

**HTTP status alone does not carry a fixed verdict.** In a negative test without a token, 401 can be a **PASS for authorization expectations**; in a positive baseline with a valid token, the same 401 is a **failure**. Keep expected–observed per request.

### When Receiving HTTP 5xx

A server error does not automatically prove SQL injection, RCE, or a specific security flaw. It may come from unready staging, invalid fixtures, down dependencies, input-handling bugs, or scanner load. Reduce/stop load per threshold, capture **request ID**, inspect redacted logs, and verify root cause before assigning severity.

### When Receiving HTTP 429

Never tune the scanner to **bypass rate limits**. Stop/lower concurrency, honor `Retry-After` if policy allows, and review request budget with the service owner. If budget is insufficient to reach scope, report **PARTIAL_RESULTS** or **INCOMPLETE_COVERAGE**—never DAST clean.

## 26. Standard Runbook: From OpenAPI to Valid Scan Evidence

### P0 — Scope Approval

- Have written or ticketed **owner approval** for host, environment, base path, HTTP methods, roles, and window.
- Have **target allowlist, network egress**, rate limits, timeouts, concurrency, and stop conditions.
- Have a list of **excluded/destructive operations**, especially payment/delete/email/webhook.
- Have staging/mocks/synthetic dataset isolated from production and cleanup procedures.

### P1 — Validate Spec

- Verify **OpenAPI version**, JSON/YAML syntax, and `$ref` targets.
- Cross-check **servers/base path** against the authorized deployment.
- Cross-check spec operations against the service's route inventory.
- Audit **securitySchemes**, examples, headers, and any external `$ref`.
- Pin spec hash/version matching the release candidate.

### P2 — Import in ZAP

- Pick Desktop, API add-on, Automation Framework, or packaged scan suited to the goal.
- Configure Context/Users/Target URL override and scope limits prior to import.
- **Do not default to Active Scan**; with packaged scripts consider **-S** during import/baseline phases.
- Review import warnings, Sites Tree, and History; compare generated URLs/methods.
- Stop if redirects/targets leave the allowlist or unexpected state changes occur.

### P3 — Prepare Data and Authentication

- Seed **synthetic fixtures** with real IDs in staging.
- Configure separate TEST USER/ADMIN accounts; never use production secrets.
- Verify auth via a reliable identity/permission probe.
- Populate path/query/header/body matching schema and business state.
- With multiple tenants/roles, build an explicit ownership matrix.

### P4 — Valid Baseline

- Send a **small set** of approved requests and observe.
- Verify HTTP status, Content-Type, JSON/body, and resource ID/tenant.
- Compare before/after state for operations with potential effects.
- Count **valid-baseline coverage**, documenting failures/untested cases.
- Proceed only if target, auth, safety, and data quality pass.

### P5 — Approved Security Testing

- Passive checks can analyze collected messages.
- Enable active checks only on **safe, authorized operations** with explicit scope/limits.
- Combine negative auth/authz tests with expected outcomes.
- Collect evidence while **redacting Authorization/Cookie/PII** before sharing.
- Stop on overload, wrong principal token, out-of-scope traffic, or abnormal side effects.

### P6 — Review, Retest, and Report

- Separate **ZAP alerts**, **request validity**, **coverage**, and **runtime impact**.
- Retain findings from tested areas even when other areas failed.
- Link source revision, image/deploy digest, OpenAPI version, ZAP version, fixture dataset, principal, and artifacts.
- Triage true positives / false positives / needs information; accepted risk follows its own process.
- Retest the exact operation/role/object on the fix; clean up and close the run with evidence.

## 27. CI/CD: DAST Quality Is More Than Alert Count

A gate can combine **four conditions**:

1. **Import status**: OpenAPI parsed/imported for the exact revision under test.
2. **Valid baseline**: mandatory operations have valid requests per the matrix.
3. **Scan completeness**: approved security checks completed within scope.
4. **Finding policy**: issues reviewed under formal thresholds/exceptions.

### Example Internal Policy

~~~yaml
# Conceptual schema designed by the team; not native ZAP config.
dast_policy:
  version: "example-policy-v2"
  events:
    pull_request:
      required:
        - "OpenAPI schema validation"
        - "Synthetic API contract tests"
      optional:
        - "ZAP deep active scan"

    release_candidate:
      required:
        - "OpenAPI spec-to-deployment verification"
        - "Approved operation baseline"
        - "Authenticated DAST security checks"
        - "Evidence and coverage report"

    scheduled_deep:
      required:
        - "Approved ZAP scope and users"
        - "Full reviewed API inventory"
      on_incomplete: "alert-and-remediation-ticket"

  on_required_incomplete: "block-or-authorized-review"
  prohibit:
    - "Production scan without explicit authorization"
    - "Sending active requests outside approved scope"
    - "Unreviewed destructive operations"
~~~

These fields **are not Automation Framework properties**; corresponding evaluators/scripts must enforce them. If active testing is excluded from PR policy, it can be **NOT_SCHEDULED_BY_POLICY**, but must never display as scanned and PASSED.

### Illustrative CI Workflow

~~~yaml
name: api-dast-preflight-and-report

on:
  workflow_dispatch:
  schedule:
    - cron: "23 2 * * 6"

permissions:
  contents: read

jobs:
  dast-staging:
    runs-on: ubuntu-latest
    timeout-minutes: 50
    steps:
      - uses: actions/checkout@v4
      - name: Validate approved OpenAPI and target scope
        run: ./ci/security/check-api-spec-and-scope.sh
      - name: Seed synthetic fixtures and verify test users
        run: ./ci/security/prepare-api-fixtures.sh
      - name: Run approved ZAP import and passive checks
        run: ./ci/security/run-zap-approved-profile.sh
      - name: Check operation coverage, report and cleanup
        if: always()
        run: ./ci/security/evaluate-and-cleanup-dast.sh
~~~

**This is a reference workflow structure** and will not run unless a project provides those scripts, containers, secrets, contexts, allowlists, and fixtures. **`if: always()` does not guarantee cleanup/reporting runs if a runner dies or a job times out/cancels**; organizations need reset jobs/TTLs and missing-report monitoring. Pin actions/scanner images to approved SHAs/digests in production and avoid running untrusted PRs with privileged credentials.

### Why Not Rely Only on the Packaged Script's Exit Status?

Per API Scan docs, exit codes can reflect **WARN/FAIL classifications** of alerts or technical errors. They do not answer **whether each API operation had the right data and role**, how many requests hit business paths, or whether side effects occurred. Gates should inspect:

- **Packaged script exit reason** and log/import errors.
- **Report JSON/alerts** and scanner phase status.
- **Expected vs observed operations/fixtures/roles**.
- **Target/deployment/spec versions**.
- **Time/rate/safety budget compliance**.

A job with no report or only 401s must never turn into **0 findings, PASS**.

## 28. Evidence Manifest Needed for a ZAP API Test Run

A unified manifest links **the exact API build, fixtures, principals, and coverage**, rather than just alert counts. Example **team-designed internal report schema**, not native ZAP output:

~~~yaml
dast_run:
  schema_version: "example-v1"
  run_id: "staging-zap-demo-083"
  event: "release-candidate"
  tool: "OWASP ZAP"
  tool_version: "approved-pinned-version"
  openapi_version: "3.0.3"
  spec_artifact: "restricted://api-defs/catalog-v1"
  spec_revision: "example-commit-083"
  deployment_digest: "example-image-digest-083"
  target: "https://staging.example.test/api/v1"

  scope:
    required_operations: 8
    imported_operations: 8
    attempted_operations: 8
    valid_baseline_operations: 6
    security_tested_operations: 4
    excluded_operations: ["DELETE /items/{itemId}"]

  authentication:
    expected_principals: ["qa-user-a", "qa-user-b"]
    verified_principals: ["qa-user-a"]
    status: "partial"

  execution:
    import_status: "completed"
    request_validation_status: "partial"
    passive_scan_status: "completed"
    active_scan_status: "not-scheduled-by-policy"
    safety_stop_triggered: false

  findings:
    observed_alert_count: 2
    reviewed_count: 0
    incomplete_scope: true

  artifacts:
    report_json: "restricted://zap-demo-083/report"
    redacted_http_evidence: "restricted://zap-demo-083/http"

  gate:
    decision: "BLOCK"
    reason: "Required USER-B authentication/operation coverage incomplete"
    owner: "appsec-dast"
    next_action: "Repair USER-B test identity and rerun on same deployment"
~~~

**All figures/IDs above are hypothetical.** While observed alerts can be recorded for what was tested, **`incomplete_scope=true` must stop the gate from declaring a full pass** when missing checks are mandatory. Verify the **manifest matches the actual run ID and deployment**, rather than reusing an old report for the same hostname.

### Why Separate Findings from Request Failures?

A scanner might discover **a header issue on a public endpoint** while **failing to log into private APIs**. Do not discard the finding because the run was incomplete, and do not declare the private APIs clean. Reports must preserve both:

- Alerts on observed requests.
- Coverage gaps from missing authentication, fixtures, schema, or network issues.
- Triage/prioritization and owners for each group.

## 29. Correlating ZAP Evidence with SAST Without Over-Inferring

Semgrep/CodeQL analyze code for **data sources and sensitive sinks**. ZAP observes **HTTP messages and runtime behavior**. Both sides must share **the same revision/route/operation/principal** before correlating.

| Source | Observation | Does Not Automatically Prove |
| --- | --- | --- |
| **Semgrep** | A review-worthy HTML parsing/shell/SQL API call | The endpoint is reachable at runtime |
| **CodeQL** | A source → sink dataflow path per model | Real requests actually trigger the sink |
| **ZAP** | A response or alert on a specific URL/method | The exact source code line responsible |
| **API integration test** | Expected/observed with test principal and fixture | All security cases outside the matrix |

### Example: Investigating a SQL Injection Finding

1. SAST points out SQL text potentially influenced by HTTP input.
2. Inspect implementation, parameter binding, and related validation/guards.
3. Identify authorized endpoint/method and data object for testing.
4. Seed fixtures and verify **valid baseline** under the proper role.
5. Run DAST only in approved staging, keeping payloads/tests low-impact.
6. Compare evidence and inspect mechanisms; do not infer "HTTP 500 = SQLi" or "ZAP 0 alerts = SAST FP."
7. After fixing, retest both the **source code condition** and **runtime behavior** on corresponding builds.

This is a far more valuable way to combine SAST and DAST than summing alert counts across three tools.

## 30. Practice Exercise 1 — Reading OpenAPI and Building Valid Baseline Requests

Use the sample spec in Section 3 against a **hypothetical mock/staging**. No live service access is needed.

### Tasks

1. List all **operationId** values, HTTP methods, and resulting URLs when combining `servers.url` with `paths`.
2. Which operations per spec can be called **without a token**?
3. For `GET /items/{itemId}`, can you send the literal string **{itemId}**?
4. For `POST /quotes`, write a valid JSON body and indicate the `Content-Type`.
5. If ZAP imports 3 operations but `POST /quotes` always returns 401, how many valid baselines count?
6. If a reviewer discovers `POST /quotes` calls a real email service, can active scan be enabled immediately?

### Answers

**1.** There are three operations:

| OperationId | HTTP Method | Hypothetical URL |
| --- | --- | --- |
| `listItems` | GET | `https://staging.example.test/api/v1/items` |
| `getItem` | GET | `https://staging.example.test/api/v1/items/{itemId}` after substituting ID |
| `calculateQuote` | POST | `https://staging.example.test/api/v1/quotes` |

**2.** Under the **illustrative** contract, the two GETs have **security: []**, so no bearer token is needed. This says nothing about real API policies.

**3.** No. Replace with an actual ID in the fixture, e.g., **item-0001**, confirming the record is seeded and in scope.

**4.** Valid request:

~~~http
POST /api/v1/quotes HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <QA_USER_TEST_TOKEN>

{"itemId":"item-0001","quantity":2}
~~~

**5.** If the two GETs have valid baselines and POST returns 401 **against expectations**, there are **2/3 valid-baseline operations**, not 3/3, even though all three were imported/attempted.

**6.** No. Verify side effects, mock downstream services, add scope/cleanup, or exclude the operation from active scan. **Never assume a POST only calculates safely from its `operationId` name.**

## 31. Practice Exercise 2 — Diagnosing Three Different Responses

A team imported OpenAPI and prepared USER-A, then observed:

~~~text
Operation 1:
  Request  : GET /api/v1/items/item-0001
  Expected : 200 + JSON item
  Observed : 404

Operation 2:
  Request  : POST /api/v1/quotes with USER-A
  Expected : 200 + JSON quote
  Observed : 200 + HTML login page

Operation 3:
  Request  : GET /api/v1/items?limit=5
  Expected : 200 + JSON list
  Observed : 200 + schema-valid JSON list
~~~

### Questions

1. Why **cannot** all three operations be marked valid baselines?
2. List three possible causes for Operation 1's 404.
3. Why is Operation 2's 200 response still an authentication failure?
4. Name two actions you **should not** take to fix these errors.
5. Which operation can currently be used for passive HTTP observation analysis within authorized scope?

### Answers

**1.** Operation 1 does not prove the fixture/route works; Operation 2 returned an **HTML login page instead of quote JSON**; only Operation 3 achieved its expected baseline.

**2.** `item-0001` was not seeded; base path was joined incorrectly; the item is outside scope/principal; or the API uses 404 to mask resources. Check spec, deployment, data, and role.

**3.** HTTP 200 only describes the **login page's** status, not that a quote JSON was produced. Inspect **final URL, Content-Type, body identity, and ZAP authentication context**.

**4.** Do not disable TLS validation; do not use a production admin token or escalate privileges to force requests past the gate. Also do not strip 401/404 from reports to claim 0 findings.

**5.** Operation 3 has a valid baseline and can be reviewed for passive observations **on authorized traffic**; do not infer this completes all security checks.

## 32. Practice Exercise 3 — Designing a Role and Synthetic Data Matrix

Suppose there is a separate API **GET /orders/{orderId}** with policy:

- USER-A may view only orders belonging to `tenant-A`.
- USER-B may view only orders belonging to `tenant-B`.
- ADMIN-QA may view orders of both tenants in staging, but may not process payments or deletions.

Fixture:

~~~text
Tenant-A → order-qa-a → owner USER-A
Tenant-B → order-qa-b → owner USER-B
Principals: USER-A, USER-B, ADMIN-QA
Environment: isolated staging
~~~

### Task

Write an **operation × role × orderId × expected result** matrix testing both **allowed** and **denied** access.

### Sample Answer

| Principal | Resource | Expected | Must Verify |
| --- | --- | --- | --- |
| USER-A | `order-qa-a` | Allow | Right order/`tenant-A` |
| USER-A | `order-qa-b` | Deny | No body/side effect leaking `tenant-B` |
| USER-B | `order-qa-b` | Allow | Right order/`tenant-B` |
| USER-B | `order-qa-a` | Deny | No `tenant-A` leakage |
| ADMIN-QA | `order-qa-a` | Allow per scope | Right principal and audit |
| ADMIN-QA | `order-qa-b` | Allow per scope | No unauthorized mutation privileges |
| Anonymous | both | Deny per policy | No data leaked without token |

**Expected status** may be 200/403/404/401 per API contract, yet the verdict must also verify **returned data and side effects**. ZAP importing `/orders/{orderId}` does not generate this matrix automatically. A test harness, properly configured Users/Contexts, and verified fixture owner mappings are needed.

## 33. Practice Exercise 4 — Reporting Coverage and Gate Decisions

A hypothetical run returns:

~~~text
Required operations          : 12
OpenAPI imported             : 12
Requests sent                : 11
Valid baseline operations    : 8
Security-tested operations   : 6
Failures:
  - 2 authenticated operations returned 401
  - 1 path parameter lacked a fixture ID replacement
  - 1 operation unsent due to request budget limit
Observed alerts              : 0
CI script exit               : 0
~~~

### Questions

1. Can you report **"12/12 endpoints secure"**?
2. Calculate **valid baseline coverage** and **security-tested coverage** across the 12 required operations.
3. What does **0 alerts** prove?
4. If this is a release candidate requiring all 12 operations scanned, what should the gate decision be?
5. For a PR where policy does not require deep DAST, how should status be reported?

### Answers

**1.** No. Import only proves the parser read the description; four operations lack complete baselines/coverage per the summary.

**2.** Valid baseline = **8/12 ≈ 66.7%**; security tested = **6/12 = 50%**.

**3.** Zero alerts were found **within what the scanner observed and the rules that ran**. It does not prove the missing four operations are secure.

**4.** **BLOCK or authorized MANUAL_REVIEW per policy**, flagged **INCOMPLETE_DAST_COVERAGE** with an owner. Never PASS solely because script exit was 0.

**5.** Record **NOT_SCHEDULED_BY_POLICY** for deep DAST if PR policy genuinely omits it; the PR must still pass checks mandated by PR policy. Never pretend deep DAST finished.

## 34. Common Misconceptions

| Misconception | Consequence | Right Practice |
| --- | --- | --- |
| "Import OpenAPI = security scan done" | Zero valid requests | Separate imported, attempted, valid, and security-tested |
| "OpenAPI has BearerAuth so ZAP gets a token" | Gets 401s, loses private coverage | Configure Context/Users/auth and verify |
| "GET is always harmless" | Causes load or unintended side effects | Audit implementation and scope |
| "POST /quotes definitely writes no data" | Unexpected records/jobs created | Verify with service owner |
| "-S guarantees zero requests sent" | Confuses safe mode with offline mode | Import/discovery still need safety controls |
| "Max Messages is a hard limit" | Requests exceed budget via redirects | Enforce egress/rate limits and live monitoring |
| "Leave servers pointing to prod, override later" | May accidentally send prod requests | Review servers/target before import |
| "Context regex needs no testing" | Wrong include/exclude, lost coverage | Verify Sites/History and real URLs |
| "Swagger examples are surely valid" | Stale IDs, leaked tokens, missing data | Scrub and seed dedicated fixtures |
| "Schema valid means business valid" | Requests still get 404/403/422 | Prepare business-state/ownership fixtures |
| "200 means request succeeded" | Could be login HTML or wrong object | Check content type, principal, body |
| "401/403 always prove authz works" | Positive flow failed or state leaked | Compare expected–observed per role/operation |
| "404 means endpoint doesn't exist" | Could be wrong ID or auth masking | Check route, seed state, and principal |
| "HTTP 500 is definitely a vulnerability" | Confuses app bug with security flaw | Triage root cause and evidence |
| "Retry 429 with higher concurrency" | Causes overload and breaches limits | Stop/throttle down per owner |
| "Resend POST when response times out" | Creates duplicate side effects | Check state before retrying |
| "0 findings means clean API" | Hides incomplete auth/coverage | Report scan completion and gaps |
| "ZAP didn't alert so CodeQL is FP" | DAST may not have reached the sink | Cross-check source/deploy/route/role |
| "Use one ADMIN token for everything" | Misses USER permission flaws | Test multiple principals per role matrix |
| "Enable active scan on every method" | Can delete/modify data | Use approved allowlists + cleanup |
| "Print Authorization to logs for debugging" | Leaks tokens and sensitive data | Redact + enforce RBAC/retention |
| "Timed out, so mark PASS since no alerts" | False assurance | Mark TIMED_OUT/PARTIAL and rerun |
| "Only check ZAP exit status" | Unknown valid baseline | Gate inspects scope/requests/auth/evidence |

## 35. Checklist for Importing OpenAPI and Preparing Valid Data

**Scope and Safety**

- [ ] Authorized to test the exact **host/environment/base path/methods/roles**.
- [ ] Allowlists/egress restrictions and redirect controls in place.
- [ ] Request budget, timeouts, RPS/concurrency, and stop conditions defined.
- [ ] Side-effect operations identified and separated from passive/import or active policies.
- [ ] Synthetic fixtures, reset/cleanup, and owner assigned.
- [ ] No production credentials, PII, or customer data used.

**OpenAPI and Import**

- [ ] Spec version, source revision, servers, `$ref`, and paths reviewed.
- [ ] Target URL override verified before sending requests.
- [ ] Schemas, required fields, enums, Content-Type, and examples checked.
- [ ] Compatible ZAP OpenAPI add-on/version installed for the spec format.
- [ ] Context include/exclude accurate; no mandatory operations lost.
- [ ] Imported URLs/methods inspected in Sites/History.
- [ ] Verified no out-of-scope requests or abnormal redirects occurred.

**Data and Authentication**

- [ ] Path IDs exist, belong to the intended tenant/principal, and are seeded per run.
- [ ] Query values match types/ranges and proper encoding.
- [ ] JSON/multipart/form bodies match contract and business state.
- [ ] Headers/tokens/cookies injected from secret store and redacted in logs.
- [ ] Principal verification and session refresh/expiry tests exist.
- [ ] USER-A/USER-B/ADMIN matrix ready if scope requires authorization checks.
- [ ] Negative requests have explicit expected 400/401/403/404 outcomes.
- [ ] Positive baselines check **body/Content-Type/identity/state**, not status code alone.

**Reporting and CI/CD**

- [ ] Separate counts for **required/imported/attempted/valid/security-tested** operations.
- [ ] Version provenance captured for spec, ZAP, API deployment, and test dataset.
- [ ] ZAP alerts triaged; alerts are not treated as confirmed exploits automatically.
- [ ] Scanner errors, timeouts, dropped auth, or missing reports never pass automatically.
- [ ] ZAP API Scan's active-by-default behavior understood; safe mode and scan policy appropriate.
- [ ] Active DAST runs only with approval and explicit safety limits.
- [ ] Artifacts/HTTP traces enforce redaction, access control, and retention.
- [ ] Owner, next action, and retest plan assigned for every coverage gap.
- [ ] CI verifies the **exact run/revision/deployment**, never reusing stale results.

## Key Takeaways

**Importing OpenAPI only maps the API for ZAP; it does not prove the APIs were tested.** For DAST to deliver value, verify the **staging target and OpenAPI version**, replace **path placeholders** with real synthetic resources, prepare **queries/headers/bodies matching schema and business rules**, configure **Users/Contexts/Authentication** so requests run under the right principal, and inspect **responses/side effects** against expected outcomes. ZAP API Scan can **run Active Scan by default**, and import steps themselves generate traffic—so allowlists, approvals, rate limits, and fixture cleanup are always essential. Clearly separate **imported, attempted, valid baseline, and security-tested coverage**, never treating **0 alerts** or a green exit code as proof of system security. Combine **Semgrep/CodeQL** to inspect code paths with **ZAP/API tests** to observe runtime behavior within authorized scope, backed by provenance-tracked reports and CI/CD gates for uncovered gaps.

## References for Version Verification

- [OWASP ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/): importing specs, Context, Target URL, Max Messages, and data.
- [OWASP ZAP — OpenAPI Automation Framework](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/): `openapi` job and actual parameters.
- [OWASP ZAP — API Scan](https://www.zaproxy.org/docs/docker/api-scan/): `-f openapi`, `-S`, reporting, and exit codes.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/): job ordering, import, scanning, and reporting.
- [OWASP ZAP — Authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/): Context, Users, header auth, and validation.

When training or deploying, verify commands and options against the **exact ZAP, OpenAPI add-on, Automation Framework, and packaged scan script versions pinned in your project**. All domains, IDs, fixtures, accounts, and report numbers in this lesson are **synthetic examples**, not instructions to test live systems.
