# Configuring Valid Input Data for Forms and APIs

## 1. Why Does DAST Need Valid Input Data?

**DAST (Dynamic Application Security Testing)** tests a **running** application by sending requests and observing responses, states, and side effects. To test an input entrypoint, a tool needs more than knowing the URL exists; it must craft **requests the application accepts as valid in a specific state**. When a request lacks required fields, fails format checks, carries an expired session, omits a CSRF token, or references nonexistent resources, the application may return `400`, `401`, `403`, or `422` **before** reaching the business logic branch under evaluation.

For example, an order API expects a `productId` present in the catalog, a positive integer `quantity`, a shipping address owned by the caller, and an authenticated account. If a scanner submits `productId: "unknown"` with `quantity: "text"`, every request gets rejected at validation. **Zero DAST alerts then does not mean order-processing code is secure**: the tool never reached the code under test.

Within the **DEVSECOPS_SAST_DAST** module, SAST tools like **Semgrep** and **CodeQL** identify routes, data sources, guards, sinks, and code branches worth checking. DAST via **OWASP ZAP** and API tests cross-check those branches against runtime behavior. Bridging both layers requires **valid synthetic datasets, session context, and executable workflows**.

Lesson objectives:

1. Define “valid input” across **syntax, schema, permissions, and business state**.
2. Build synthetic fixtures for HTML forms, JSON APIs, and multi-step workflows.
3. Use OpenAPI specs, schemas, and real test cases to define reproducible requests.
4. Set cookies, bearer tokens, CSRF tokens, headers, content types, and dynamic IDs accurately.
5. Feed valid inputs into **discovery → baseline → scoped security testing** with ZAP.
6. Interpret `2xx/3xx/4xx/5xx` outcomes accurately, distinguishing missing preconditions from security findings, and integrate into CI/CD.

## 2. “Valid” Has at Least Five Layers

A request valid to a JSON parser may fail schema validation; passing schema does not mean it is authorized or matches business state.

| Layer | Check question | Example with `POST /api/orders` | What happens when wrong |
|---|---|---|---|
| **HTTP transport** | Correct method, URL, headers, TLS, and content type? | `POST`, `Content-Type: application/json` | `404`, `405`, `415`, or gateway error |
| **Syntax & schema** | Valid JSON, required fields, and right types? | `quantity` is integer, `productId` is string | `400`/`422` before business controller |
| **Data rules** | Values within allowed domain? | `1 <= quantity <= 20` per example contract | Validation error, never reaches persistence |
| **Auth & authorization** | Valid actor session and permission on target resource? | Customer A uses A's address, not B's | `401`/`403`/`404` |
| **Business state** | Preconditions exist in database/workflow? | Product active, cart open, address active | Business conflict or validation failure |

**Valid does not mean “should succeed for every role.”** A schema-valid request referencing someone else's resource is a formally valid **negative authorization test**. When configuring a scanner, establish at least **one working positive flow** to prove processing code was reached, then vary one condition at a time to probe security controls.

### 2.1. Criteria for a strong baseline request

A *valid baseline request* should satisfy:

- **API/form contract compliance:** method, path, media type, field names, and boundary-valid values.
- **Identity accuracy:** logged-in synthetic account with verified role and tenant.
- **State accuracy:** referenced IDs exist, belong to the user's scope, and match workflow step.
- **Clear oracle:** expected status, response shape, data state, and side effects defined.
- **Repeatability:** fixtures seeded/reset, dynamic tokens refreshed as needed, zero reliance on leftover state from prior runs.
- **Safety:** never touches live payments, real email/SMS, customer data, or real secrets.

## 3. Running Example: An Order Creation API

Suppose an e-commerce staging app exposes authorized endpoints:

```text
GET  /api/me                 Verify current session and tenant
GET  /api/products           Fetch active test products
GET  /api/addresses          Fetch shipping addresses of logged-in user
POST /api/orders             Create synthetic order
GET  /api/orders/{id}        View authorized order
POST /api/orders/{id}/cancel Cancel order when status permits
```

An **illustrative** JSON contract (not a default schema for any specific product):

```json
{
  "productId": "product-demo-01",
  "quantity": 2,
  "shippingAddressId": "address-a-01",
  "couponCode": null,
  "note": "Synthetic DAST fixture"
}
```

Suppose Alice belongs to `tenant-blue`, `product-demo-01` is in stock, `address-a-01` belongs to Alice, and `quantity=2` is within range. Called with Alice's token, the contract returns `201 Created` and a new order ID. Called with the same body under Bob's account, `shippingAddressId` does not belong to Bob and **must be rejected**—a distinct authorization scenario, not a schema error.

| Field | Valid positive baseline input | Variants needing separate tests |
|---|---|---|
| `productId` | Active synthetic product | Nonexistent, inactive, out-of-scope |
| `quantity` | Integer within range | `0`, negative, over limit, string type |
| `shippingAddressId` | Caller's address ID | Address ID of another account/tenant |
| `couponCode` | `null` or valid contract code | Expired code, inapplicable code |
| `note` | Allowed-length string | Empty string, near max length, Unicode characters |
| Token/cookie | Valid test session of intended user | Missing token, expired token, other account's token |
| Inventory state | Sufficient stock, sellable | Out of stock or unmet precondition |

**Practical rule:** when testing one field, keep **all other fields at valid baseline values**. Changing multiple conditions simultaneously makes it hard to tell whether a rejection came from validation, authorization, preconditions, or the control under test.

## 4. Designing Synthetic Fixtures and Relational Data

For DevSecOps, fixtures are more than random strings. They must capture **relationships between entities** so requests traverse real logic and authorization tests have clear oracles.

```mermaid
erDiagram
    TENANT ||--o{ TEST_USER : contains
    TEST_USER ||--o{ ADDRESS : owns
    TEST_USER ||--o{ TEST_ORDER : owns
    PRODUCT ||--o{ TEST_ORDER : referenced_by
    ADDRESS ||--o{ TEST_ORDER : ships_to
    TENANT {
        string id
        string name
    }
    TEST_USER {
        string id
        string tenant_id
        string role
    }
    PRODUCT {
        string id
        string status
        int stock
    }
    ADDRESS {
        string id
        string owner_id
    }
    TEST_ORDER {
        string id
        string owner_id
        string product_id
        string address_id
        string status
    }
```

Suggested fixture matrix:

| Fixture | Tenant | Role/owner | Purpose |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `CUSTOMER` | Positive flow, ownership A |
| `bob-blue` | `tenant-blue` | `CUSTOMER` | Cross-owner checks within same tenant |
| `carol-red` | `tenant-red` | `CUSTOMER` | Cross-tenant isolation checks |
| `product-demo-01` | Test catalog | Active, in stock | Positive order creation |
| `product-inactive-02` | Test catalog | Discontinued | Precondition rejection checks |
| `address-a-01` | `tenant-blue` | Alice | Valid address for A |
| `address-b-01` | `tenant-blue` | Bob | Negative ownership tests |
| `address-c-01` | `tenant-red` | Carol | Negative cross-tenant tests |
| `order-a-draft` | `tenant-blue` | Alice | Order update/cancel workflows |

All emails, addresses, phone numbers, names, and order IDs **must be synthetic**, clearly prefixed/labeled for testing. Use example domains such as `users.example.test`; never send real emails or SMS. Never clone production databases to “save setup effort.” When realistic structure is needed, synthesize data adhering to agreed schemas and constraints.

### 4.1. Prioritize determinism and reset capability

Fixtures should use **deterministic seeds and relations**, or expose lookup APIs for IDs created during the active run. Avoid depending on arbitrary leftover IDs. When parallel jobs run, isolate namespaces/run IDs or databases/schemas so two runs never mutate the same order and trigger false failures.

For side-effecting endpoints, follow testing with **rollback, approved deletion of synthetic resources, or environment rebuild**. Never trust a best-effort cleanup command that could silently fail and assume the environment is clean.

### 4.2. Standard-library Python JSON generator with domain validation

The snippet below builds a **valid payload** from fixed data without network calls or real PII:

```python
import json
from pathlib import Path

PRODUCT_IDS = {"product-demo-01", "product-demo-03"}
ADDRESS_BY_USER = {
    "alice-blue": {"address-a-01"},
    "bob-blue": {"address-b-01"},
    "carol-red": {"address-c-01"},
}


def valid_order_payload(user_id, product_id, quantity=2):
    if user_id not in ADDRESS_BY_USER:
        raise ValueError("Unknown synthetic test user")
    if product_id not in PRODUCT_IDS:
        raise ValueError("Product is not in approved test catalog")
    if not isinstance(quantity, int) or isinstance(quantity, bool):
        raise ValueError("quantity must be an integer")
    if not (1 <= quantity <= 20):
        raise ValueError("quantity outside approved domain")

    address_id = sorted(ADDRESS_BY_USER[user_id])[0]
    return {
        "productId": product_id,
        "quantity": quantity,
        "shippingAddressId": address_id,
        "couponCode": None,
        "note": "Synthetic DAST fixture",
    }


payload = valid_order_payload("alice-blue", "product-demo-01")
assert payload["shippingAddressId"] == "address-a-01"
assert payload["quantity"] == 2

out = Path("synthetic-valid-order.json")
out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
```

This example illustrates data-construction logic only; **it does not require executing Python**. In real projects, `PRODUCT_IDS` and address mappings must match **fixtures actually seeded on staging**. Hardcoded doc values do not guarantee records exist in another environment.

## 5. From API Docs / OpenAPI to Valid Requests

**OpenAPI** helps identify methods, paths, content types, required fields, schemas, and responses. Yet a spec rarely captures **ownership relations, workflow states, CSRF rules, and data preconditions**. Combine contracts with fixtures and working tests.

### 5.1. Illustrative OpenAPI contract excerpt

```yaml
openapi: 3.0.3
info:
  title: Synthetic Orders API
  version: 1.0.0
paths:
  /api/orders:
    post:
      summary: Create a synthetic order
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [productId, quantity, shippingAddressId]
              properties:
                productId:
                  type: string
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 20
                shippingAddressId:
                  type: string
                couponCode:
                  type: string
                  nullable: true
                note:
                  type: string
                  maxLength: 200
      responses:
        "201":
          description: Order created
        "400":
          description: Invalid input
        "401":
          description: Unauthenticated
        "403":
          description: Forbidden
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

This is a **minimal illustrative OpenAPI snippet**, not a production project schema. It constrains only certain types/ranges. Existence of `shippingAddressId`, caller ownership, and tenant policies **must be supplemented by fixtures and negative tests**.

### 5.2. Checklist for extracting data from schemas

| Contract element | How to derive input | Additional verification |
|---|---|---|
| `required` | Supply all mandatory fields | Are any fields conditionally required by business rules? |
| `type/format` | Match integer, boolean, date-time, UUID, etc. | Does the framework parser match the spec format? |
| `enum` | Pick a supported value | Is that value valid in the current state? |
| `minimum/maximum` | Pick an in-range value; test boundaries separately | Do `0` or negatives carry special semantics? |
| `minLength/maxLength` | Generate valid-length strings; consider Unicode | Does backend count characters or bytes? |
| `array/items` | Build arrays matching item schemas | Length bounds, uniqueness, and cross-item relations |
| `oneOf/anyOf` | Pick one explicit schema branch | Discriminators and cross-field constraints |
| `requestBody.content` | Send a supported media type | Does backend require specific headers/charsets? |
| `securitySchemes` | Prepare matching auth mechanism | Token valid, sufficient scope/audience/role? |
| `responses` | Define expected status/body oracles | Are side effects and permissions enforced properly? |

**Do not blindly run DAST using arbitrary `example` values from OpenAPI** when they hold stale IDs, invalid placeholder secrets, or missing records. Tie every example to provisionable fixtures.

## 6. Crafting Valid Requests for HTML Forms

An **HTML form** can use `GET` or `POST`, with required fields, hidden inputs, CSRF tokens, conditional fields, and JS-populated values. A traditional spider seeing a form rarely knows **valid business values to submit**.

Example staging shipping update form:

```html
<form action="/profile/shipping" method="post">
  <input type="hidden" name="_csrf" value="DYNAMIC_TEST_TOKEN">

  <label>Address ID
    <input name="addressId" value="address-a-01" required>
  </label>

  <label>Recipient name
    <input name="recipientName" value="Synthetic Customer A" maxlength="80" required>
  </label>

  <label>Region
    <select name="region">
      <option value="test-zone-1" selected>Test Zone 1</option>
    </select>
  </label>

  <button type="submit">Save</button>
</form>
```

This form uses a **dynamic CSRF token**. Replaying a stale token returns `403` before input handling runs. Conversely, stripping or disabling CSRF in staging makes the test unrepresentative of real production behavior.

### 6.1. Journey from loading the form to submitting

```mermaid
sequenceDiagram
    participant T as Test client / DAST
    participant A as Staging app
    participant S as Session/CSRF service
    T->>A: GET /profile/shipping with Alice's session
    A->>S: Fetch active token/values
    S-->>A: Session/form-bound token
    A-->>T: HTML + valid inputs + token
    T->>A: POST /profile/shipping with cookie, token, valid body
    A-->>T: Response per contract
    T->>A: GET /profile/shipping or state check API
    A-->>T: Updated fixture state
```

For protected forms, tests should **extract fresh tokens/hidden fields** within the same session prior to submission instead of hardcoding static values. When fields depend on UI selections or JavaScript, use browser automation or a test harness executing the full workflow rather than firing standalone POSTs.

### 6.2. Valid values do not authorize unrestricted submission

Some forms place orders, send emails, transfer funds, or delete resources. **Traditional Spider and Active Scan must never auto-submit every discovered form**, even with valid bodies. Restrict to authorized environments, use synthetic accounts/products, exclude out-of-scope side-effecting endpoints, cap submission counts, and ensure resets.

| Input type | Valid example | DAST considerations |
|---|---|---|
| `input type=email` | `alice@users.example.test` | Example domain; never send real email |
| `input type=number` | `quantity=2` | Server must re-validate, never trust HTML constraints alone |
| `select` | `region=test-zone-1` | Value must exist in current session's valid options |
| `checkbox` | `acceptTerms=true` | Understand true/false vs. omitted field HTML semantics |
| `date` | API-compliant date format | Timezone and effective-date constraints |
| Hidden `_csrf` | Token extracted from same-session form | Never leak tokens into reports |
| File upload | Contract-valid synthetic file | Control size, MIME, extension, and safe content |

## 7. HTTP Formatting Must Be Right Before Testing Payloads

For APIs, sending **the exact same field values** with the wrong method, header, or encoding can trigger immediate rejection at the gateway or parser.

### 7.1. Valid JSON API request

```http
POST /api/orders HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TEST_TOKEN>
Content-Type: application/json
Accept: application/json

{"productId":"product-demo-01","quantity":2,"shippingAddressId":"address-a-01","couponCode":null,"note":"Synthetic DAST fixture"}
```

The token is a **placeholder**; never put real credentials in documentation, commits, or CI artifacts. A syntactically valid request may return `201`, yet outcomes must still be checked against the intended account, fixture, and data state.

### 7.2. URL-encoded form

```http
POST /profile/shipping HTTP/1.1
Host: staging.example.test
Cookie: SESSION=<TEST_SESSION_COOKIE>
Content-Type: application/x-www-form-urlencoded

addressId=address-a-01&recipientName=Synthetic+Customer+A&region=test-zone-1&_csrf=<DYNAMIC_CSRF_TOKEN>
```

Form encoding differs from JSON. Plus signs (`+`), `%20`, Unicode characters, and repeated keys can be parsed differently by frameworks. **Never swap JSON for form-urlencoded or vice versa** when an endpoint supports only one media type.

### 7.3. Multipart/form-data

File uploads require valid **boundaries**, part names, approved synthetic files, sizes, and metadata. Use dedicated staging test files free of PII, malware, or proprietary business data. If an endpoint expects `multipart/form-data`, sending JSON instead will never exercise file-processing code.

### 7.4. Date/time and numeric formats

A `createdAt` field may require ISO 8601 with timezone; `amount` may require integer minor units rather than decimal floats. Follow **backend contract types and formats**, not merely how inputs appear in the UI. Security probes must reach target logic before assessing flaws.

## 8. Stateful APIs: Preconditions and Request Chains

Many APIs reject standalone calls; to invoke `POST /api/orders/{id}/cancel`, you must first **create or locate an order in a cancelable state**.

```mermaid
flowchart TD
    A["Seed synthetic fixtures + Alice account"] --> B["Verify /api/me user and tenant"]
    B --> C["Fetch valid product/address"]
    C --> D["POST /api/orders with valid body"]
    D --> E{"201 and orderId returned?"}
    E -- "No" --> F["BLOCKED: check data, schema, and session"]
    E -- "Yes" --> G["Store orderId for this run"]
    G --> H["GET /api/orders/{orderId} verify status"]
    H --> I["POST cancel while status permits"]
    I --> J["Verify response and side effects"]
    J --> K["Reset fixtures / environment"]
```

Calling `cancel` directly with an ID copied from an old report can yield `404`, `409`, or `403` unrelated to the security property under test. Prefer **capturing dynamic IDs** from verified responses within the same run and chaining them forward.

### 8.1. Distinguishing per-state preconditions

| Workflow | Precondition | Next valid request | Separate negative cases |
|---|---|---|---|
| Create order | Active user, product, and address | `POST /api/orders` | Missing field, foreign ID |
| View order | Order exists and caller has access | `GET /api/orders/{id}` | Cross-owner/cross-tenant read |
| Cancel order | Order currently in cancelable state | `POST /api/orders/{id}/cancel` | Cancel after locked state |
| Reset password | Valid, unused, unexpired test token | Submit per test contract | Expired/reused token; never send real email |
| Update profile | Valid login, fresh CSRF token if used | `POST /profile/shipping` | Missing CSRF, edit someone else's profile |
| Upload | Valid metadata/file, within quota | `POST multipart` | Unsupported file type, oversize file |

A rejection on an **invalid-precondition** branch says nothing about security on the **valid-precondition** branch. Record explicitly which variable was intentionally altered.

## 9. Run Baseline Requests Before Probing Unusual Inputs

The proper sequence is **valid path first, negative variations second**. For each endpoint, maintain two groups:

1. **Positive control:** valid inputs, permissions, and state; proves the expected code path executes.
2. **Negative controls / security tests:** vary one factor or control layer at a time to observe handling—missing fields, wrong types, foreign owners, missing CSRF, boundary values.

| Test ID | What changed? | Oracle to observe |
|---|---|---|
| `INPUT-BASE-01` | Nothing; standard request | `201` and test record created properly, or contract-defined success |
| `INPUT-TYPE-02` | `quantity` changed from integer to string | Controlled validation rejection, no data change |
| `INPUT-BOUNDARY-03` | `quantity` exceeds limit | Clean limit rejection, no order created |
| `INPUT-OWNER-04` | Bob's address used with Alice's token | Rejected per authorization policy |
| `INPUT-TENANT-05` | Tenant-red address used with tenant-blue token | No tenant-red data leaked, no side effects |
| `INPUT-CSRF-06` | Invalid CSRF token on protected form | Rejected at CSRF layer per contract |
| `INPUT-SESSION-07` | Expired session | Authentication rejected, never falls back to another user |
| `INPUT-STATE-08` | Cancel already-locked order | Business conflict rejection, state unchanged |

Never treat a generic `400` as proof all security checks passed. **A schema-validation `400` before reaching SQL code makes an injection check meaningless**; if testing SQL sinks, craft a request valid enough to pass validation and reach that handler.

### 9.1. Gherkin for valid and cross-owner flows

```gherkin
Feature: Valid input data for staging orders

  Scenario: Alice creates an order using valid fixtures
    Given Alice in tenant blue is logged in
    And product-demo-01 is active and in stock
    And address-a-01 belongs to Alice
    When Alice creates an order with quantity 2
    Then the API returns success per contract
    And the new order belongs to Alice and tenant blue

  Scenario: Alice cannot use Bob's address
    Given Bob owns address-b-01
    And Alice holds a valid session
    When Alice creates an order with shipping address address-b-01
    Then the API rejects per authorization policy
    And no new order is created using Bob's address

  Scenario: Missing session does not replace validation results
    Given a request without a valid session
    When the request sends a schema-valid order body
    Then the API rejects authentication
    And the result is labeled as an auth negative test
```

## 10. Evaluating Responses in Context, Not by HTTP Status Alone

Status codes are an initial signal, not a complete oracle. Many apps return `200` for a login page, an SPA shell, or a JSON business error; others return `202 Accepted` for incomplete async tasks.

| Status / observation | Possible interpretation | What to verify |
|---|---|---|
| `200/201` | Request may have succeeded | Response body/schema, owner, data/side effects |
| `202` | Async job accepted | Track job ID and final outcome; do not assume completion |
| `302 /login` | Unauthenticated or session expired | Check cookies/headers and identity preflight |
| `400/422` | Validation/schema mismatch | Does body match template; which field failed? |
| `401` | Unauthenticated per contract | Token expired or auth flow broken? |
| `403` | Unauthorized, or rejected by CSRF/WAF | Distinguish defensive layer, role, and preconditions |
| `404` | Missing route/resource or access masking | Check route inventory and fixture existence |
| `409` | Business state conflict | Was expected state prepared beforehand? |
| `415` | Unsupported media type | Does `Content-Type` match contract? |
| `429` | Rate limit or quota | Throttle down, stop per policy; never bypass limits |
| `5xx` | Server or infrastructure error | Check reproducibility and env; not automatically exploitable |

**An expected negative test may legitimately return `4xx`.** Yet if all positive cases return `4xx`, DAST results on deep logic lack evidence. Mark `BLOCKED/INCOMPLETE` when the scanner fails to send valid requests reaching target logic.

## 11. Configuring ZAP to Receive Proper Inputs and Context

**OWASP ZAP** supports discovery and HTTP testing against running apps. Depending on version and add-ons, you can use **Contexts/Users, authentication, session management, Traditional/AJAX Spider, OpenAPI import, Automation Framework, and scripts**. Supplying a single URL does not guarantee subsequent requests carry valid inputs.

### 11.1. Conceptual ZAP preparation workflow

1. **Scope:** define allowed origins, paths, methods, roles, and excluded endpoints; prevent scanners from following redirects out of bounds.
2. **Seed/API inventory:** load approved OpenAPI specs or collections to supply endpoints an HTML spider cannot find.
3. **Context/User:** configure login mechanisms, cookies/tokens, and CSRF if applicable; run an identity preflight such as `GET /api/me`.
4. **Valid request samples:** supply valid JSON/form/multipart requests per workflow using a test harness or supported request-generation mechanisms.
5. **State preparation:** seed fixtures, create carts/orders/addresses, and retain fresh IDs per run.
6. **Discovery:** run scoped spiders; for SPAs or UI-driven actions, use browser-based workflows where appropriate.
7. **Safety:** run active scanning only with explicit approval for scope, load, and side effects; never probe live payments, data deletion, or real notifications.
8. **Verification:** confirm the scanner used valid inputs/sessions and reached business logic before trusting alerts or “0 findings.”

**Importing OpenAPI reveals endpoint structure, not all valid data relationships.** A `shippingAddressId` cannot be chosen reliably from a generic string schema without fixtures or record lookups.

### 11.2. Form input data in ZAP

Scanners may offer form-value generators, auto-submission, or script hooks depending on config. **Do not assume default auto-filled values are business-valid.** When needed, build a browser automation or test flow supplying verified values and proxy those valid requests through ZAP or run them via a controlled harness.

For CSRF tokens in particular, values bind to a single session or submission; **never hardcode them in rule files**. For multipart uploads, file fields must reference real staging test fixtures, not dummy path strings.

### 11.3. Bounded ZAP Baseline example

Illustrative command on authorized staging:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 2 \
  -r zap-baseline.html \
  -J zap-baseline.json
```

ZAP Baseline runs a spider for the configured duration and **passive scan**, yet discovery requests can still trigger side effects if the app misuses GET. This command **does not configure login, import fixtures/API schemas, or prove order creation works**. Run this verbatim only if every seed and reachable link is confirmed safe; real apps require Contexts, exclusions, and version-appropriate setup.

In CI, **pin an approved image version or digest** for reproducible runs, and inspect exit codes and flags for your exact tool version. Generating a report file does not automatically mean scan coverage was sufficient.

### 11.4. When is dedicated automation or scripting required?

| Situation | Why generic scans stall | Supplement |
|---|---|---|
| OAuth/OIDC login | Multi-step redirects, token scope/expiry | Authorized browser/test harness, per-user Context |
| Per-form rotating CSRF tokens | Replaying old requests gets rejected | Fetch fresh token in same session before submit |
| IDs generated in prior step | Static inputs reference missing records | Capture ID from response for subsequent requests |
| `oneOf`/cross-field schema rules | Random generators violate constraints | Explicit fixtures per valid schema variant |
| Pagination cursors | Fabricated cursors fail | Extract cursor from prior response per contract |
| File uploads | Require valid binary parts and metadata | Synthetic valid files within size and content-type rules |
| Async jobs | `202` is not the final result | Bounded polling or waiting for defined state |
| Multi-tenant | Same ID/path across different scopes | Isolated clients/users/tenants plus negative authz tests |

Automation grants no extra authority: scripts may interact only with **approved** endpoints, accounts, and environments, and must never disable auth/CSRF or emit real-impact requests.

## 12. Automating Positive Control Checks Before Starting DAST

An API test harness can execute preflight checks and **abort early when baseline conditions fail**, avoiding thousands of noisy alerts or false green reports.

```python
# Test harness pseudocode; api_client and fixtures are project-provided.
def verify_scan_preconditions(api_client, fixtures):
    identity = api_client.get("/api/me")
    if identity.status_code != 200:
        raise RuntimeError("BLOCKED: authentication/session invalid")

    actor = identity.json()
    if actor["userId"] != "alice-blue":
        raise RuntimeError("BLOCKED: wrong account")
    if actor["tenantId"] != "tenant-blue":
        raise RuntimeError("BLOCKED: wrong tenant")

    payload = fixtures.valid_order_payload_for("alice-blue")
    result = api_client.post("/api/orders", json=payload)
    if result.status_code != 201:
        raise RuntimeError("BLOCKED: valid order was not accepted")

    data = result.json()
    order_id = data.get("id")
    if not order_id:
        raise RuntimeError("BLOCKED: missing dynamic order ID")

    details = api_client.get("/api/orders/" + order_id)
    if details.status_code != 200:
        raise RuntimeError("BLOCKED: created order not accessible to owner")
    if details.json().get("ownerId") != "alice-blue":
        raise RuntimeError("BLOCKED: order ownership mismatch")

    return order_id
```

This is **pseudocode**, not runnable directly because `api_client` and `fixtures` are undefined. A real implementation also requires `try/finally` or environment resets, retry controls on side-effecting calls, and secret management. Never retry `POST /api/orders` endlessly on network errors: the server may have created the order even if the client lost the response.

### 12.1. Idempotency and retries

On resource-creating APIs, **retrying after a timeout can create duplicate records** unless the backend enforces idempotency. If the contract supports `Idempotency-Key`, generate a unique key per logical test operation and preserve the same key on retries **strictly per backend docs**. Never invent headers assuming the backend honors them.

Record run IDs and created record IDs in **sanitized artifacts** for cleanup and traceability. When uncertain whether an earlier request succeeded, mark `NEEDS_REVIEW/BLOCKED` and check state rather than blindly resending.

## 13. Designing Inputs for Targeted Security Testing

Once a baseline request works, design **authorized, controlled variations**, each targeting a specific defect class. Validating input checks or authorization does not necessarily require aggressive exploit payloads; this lesson prioritizes **path verification and evidence**.

| Target | Keep valid | Controlled change | Conclusion to avoid |
|---|---|---|---|
| Type validation | Auth, product, address, stock | `quantity` set to string | `400` proves injection is blocked on all routes |
| Range validation | Contract, role, and data | `quantity` = 0 or over cap | A UI error alone proves backend is safe |
| BOLA/IDOR | JSON, Alice session, valid product | Use `address-b-01` or `order-b` | CSRF `403` proves ownership enforcement |
| Multi-tenant | Schema-valid body, valid blue token | Resource ID from tenant red | Hiding one field means no side effect happened |
| XSS/HTML output | Valid form, session, workflow | Policy-approved benign probe string | No reflection proves all outputs are properly escaped |
| SQL query handling | Valid schema and route conditions | Approved unusual search value | HTTP `500` automatically proves SQL Injection |
| Session | Valid body and test resource | Omit/revoke test token | Auth rejection proves authorization is correct |
| CSRF | Valid session, form, other hidden fields | Missing/wrong CSRF token | CSRF `403` means role access is blocked |

**How does SAST help?** Semgrep/CodeQL can locate a dynamic query or HTML rendering sink; DAST must supply data **passing upstream guards to reach that sink**. If a validator blocks requests upfront, the test never reached the sink—record a coverage gap or craft contract-valid inputs within authorized scope.

## 14. Measuring Input Coverage Instead of Only Counting URLs

An endpoint may be crawled yet never receive a **valid request body** reaching business handlers. Reports should distinguish:

- **Discovered:** URL/method or route pattern found.
- **Schema-valid attempted:** at least one structurally contract-compliant request sent.
- **Authorized/state-valid reached:** valid actor and state drove the request to intended business logic.
- **Security scenarios executed:** selected variations ran with explicit oracles.
- **Findings triaged:** alerts verified or gaps/insufficient evidence documented.

| Metric | Appropriate denominator | Note |
|---|---|---|
| **Route discovery coverage** | Routes/methods in approved inventory | Says nothing about valid bodies or roles |
| **Valid-input coverage** | Routes requiring inputs needing positive controls | Needs matching status + body + side effects |
| **Role/tenant coverage** | Required route–role–tenant pairs | Different actors on the same route cannot be merged casually |
| **Workflow coverage** | Listed business state sequences | Do not test endpoints only in isolation |
| **Negative test coverage** | Defined type, authz, state, CSRF cases | Env-failed cases do not count as tested |

For instance, inventory lists 10 endpoints requiring bodies; 7 received contract-valid positive requests, 2 returned `4xx` due to missing fixtures, and 1 lacked a session. **Valid-input coverage is 7/10**, with three endpoints logged as **uncovered**. Never report 10/10 simply because all 10 URLs appeared in scanner logs.

## 15. Distinguishing False Positives, False Negatives, and Test Config Bugs

| Situation | Likely cause | Evidence to gather |
|---|---|---|
| Scanner flags “errors” on universal `400`s | Generator emits schema-invalid bodies | Sample requests, OpenAPI version, validation responses |
| ZAP finds nothing on a new endpoint | Endpoint unimported or scanner lacks session/inputs | Inventory, route, sent requests, preflight logs |
| API returns `403` on schema-valid request | Missing CSRF, expired token, wrong role, or WAF | Identify rejecting layer, account/tenant info |
| BOLA test gets `404` | Valid resource masking, or order never existed | Fixture ownership, ID existence, response contract |
| Order creation returns `409` | Inventory/workflow not in expected state | Before/after fixture state |
| Test passes yet no order exists | Client checked only HTTP `200` on page/proxy | Inspect response schema and database |
| Same test passes first run, fails next | Consumed fixture, expired token, non-idempotent test | Run ID, test ordering, and cleanup |
| SAST flags sink yet DAST never hits it | Guard/schema/workflow blocks before sink | Path conditions, source–sink trace, missing valid inputs |

### 15.1. Evidence-based alert triage

1. Record rule/query ID, file/URL, commit/build, actor/tenant, environment, and scanner config.
2. Confirm **the valid baseline request succeeded** within the same workflow.
3. Inspect responses, database state, audit/logs, and when validation/authorization execute.
4. If the test failed to reach the sink due to missing body/CSRF/auth, mark `BLOCKED/INCOMPLETE`, not false positive.
5. For false positives, document **why the tool's assumption failed** (e.g., parameterized binding at sink), backed by code and test evidence.
6. For confirmed flaws, fix root cause, add regression tests, and re-verify using recorded version/fixtures.

**Never disable security rules because one sample request returned `400`.** Conclusions hold only when tests genuinely reach the targeted function and data path.

## 16. Combining Semgrep and CodeQL with DAST Input Data

A Java/Spring route might look like:

```java
@PostMapping("/api/orders")
ResponseEntity<OrderDto> create(
        @Valid @RequestBody CreateOrderRequest request,
        Principal principal) {
    return ResponseEntity.status(201).body(
        orderService.createOrder(principal, request)
    );
}
```

**Semgrep** can scan patterns for endpoints, input sources, or notable API sinks. **CodeQL** provides call/data-flow relationships modeled for the language and framework. Yet `@Valid` alone does not prove safety; it shows only that validation annotations may run. Analysts must check:

- What fields does `CreateOrderRequest` require, and at which layer is validation enforced?
- How does `orderService` verify products, addresses, tenants, and quantities?
- Does data reach SQL/JPQL, templates, or side effects?
- Are branches reachable only with valid coupons, sufficient stock, or specific roles?
- Does DAST have fixtures exercising those branches?

Correlation flow:

```text
Semgrep/CodeQL: candidate route and suspicious sink
   → OpenAPI / DTO / domain rules: valid input shape
   → Synthetic fixtures + authenticated preflight
   → Positive request accepted
   → Controlled negative/security variations
   → DAST/API tests + code review
   → Triage, fix, regression, CI gate
```

SAST and DAST **measure different coverages**. Source code routes may not be deployed, while proxied or third-party APIs may sit outside the scanned repository. Cross-check **build artifacts, runtime configs, OpenAPI specs, and route inventories** before claiming a branch is tested.

## 17. CI/CD: Automating Valid Inputs Without Turning Scans Into Risk

A pipeline can separate **seed → positive preflight → DAST/security tests → cleanup → evidence**:

```mermaid
flowchart TD
    A["PR / commit"] --> B["SAST Semgrep/CodeQL + unit tests"]
    B --> C["Deploy isolated staging"]
    C --> D["Seed synthetic users/products/addresses/orders"]
    D --> E["Auth + schema + state preflight"]
    E --> F{"Valid positive request succeeds?"}
    F -- "No" --> X["BLOCKED: fix fixtures/schema/auth"]
    F -- "Yes" --> G["ZAP discovery + scoped API workflows"]
    G --> H["Risk-based security negative tests"]
    H --> I["Verify responses and side effects"]
    I --> J["Cleanup/reset synthetic fixtures"]
    J --> K{"Coverage and gate pass?"}
    K -- "No" --> L["FAIL/NEEDS_REVIEW/BLOCKED with owner"]
    K -- "Yes" --> M["Redacted report + release decision"]
```

### 17.1. Job matrix and acceptance criteria

| Job | Checks | Required evidence |
|---|---|---|
| `fixtures-seed` | Accounts, tenants, products, addresses exist with proper relations | Fixture version, seed/run ID, zero credentials stored |
| `auth-preflight` | `/api/me` confirms user/tenant and valid token | Actor label, status, PASS/BLOCKED verdict |
| `positive-contract` | Forms/APIs accept valid requests with expected side effects | Method, route, status, schema, test record |
| `dast-discovery` | Scoped ZAP Spider/API import | URLs, methods, missing routes, session status |
| `security-verification` | Validation/authz/CSRF negative tests and targeted scans | Scenarios, oracles, redacted responses |
| `cleanup` | Synthetic resources reset/deleted cleanly | Test run ID, post-cleanup state |
| `release-gate` | Aggregates findings and coverage gaps | `PASS/FAIL/NEEDS_REVIEW/BLOCKED`, owner, time-bound exceptions |

Never treat mere creation of a report file as PASS. When login fails, fixtures are missing, OpenAPI fails to parse, or workflows hit repeated `400/409`s, **prerequisites failed**—mark `BLOCKED` or `INCOMPLETE` per policy.

### 17.2. Data and scanner governance

- Run strictly against **approved staging/test environments**; never turn on active scanning against production.
- Use **synthetic data** and least-privilege test accounts only; never send real emails/SMS/payments.
- Pull credentials from the **test environment's secret store**; never hardcode in YAML/Markdown/logs.
- Enforce host/path/method allowlists; exclude logout and out-of-scope side-effecting endpoints.
- Cap concurrency/rate/duration; halt on `429`, sustained `5xx`, or session loss per policy.
- Pin tool, image, and rule/query pack versions; record commit SHA, OpenAPI/fixture version, scope, and timestamps.
- Redact tokens, cookies, sensitive IDs, and PII from requests/responses before sharing artifacts.
- Ensure mid-run failures still **inventory and clean up** created synthetic records.

## 18. Practice Exercise: Diagnosing Why DAST Never Reaches the Handler

A team runs ZAP against `POST /api/orders` on staging and observes:

```text
Run A:
  actor = alice-blue
  Content-Type = text/plain
  body = {"productId":"product-demo-01","quantity":2,"shippingAddressId":"address-a-01"}
  result = 415 Unsupported Media Type

Run B:
  actor = alice-blue
  Content-Type = application/json
  body = {"productId":"unknown","quantity":"2","shippingAddressId":"address-a-01"}
  result = 422 Unprocessable Content

Run C:
  actor = alice-blue
  Content-Type = application/json
  body = {"productId":"product-demo-01","quantity":2,"shippingAddressId":"address-b-01"}
  result = 403 Forbidden

Run D:
  actor = alice-blue
  Content-Type = application/json
  body = {"productId":"product-demo-01","quantity":2,"shippingAddressId":"address-a-01"}
  result = 201 Created; orderId = synthetic-order-123
```

### 18.1. Tasks

1. Distinguish the **HTTP transport, schema, and permission causes** behind each run.
2. Which run proves requests traverse the positive flow per our illustrative contract? What else must be verified beyond `201`?
3. If a SAST finding targets an SQL query inside `orderService.createOrder`, which run serves as the best baseline for evaluating that branch?
4. Explain why Run C may show proper authorization enforcement yet is **insufficient** to verify Alice's order-creation path is safe from injection.
5. Design a `quantity=0` negative test and a cross-tenant test using Carol's account in a fixture-ready environment.
6. Describe capturing `orderId` from Run D, executing permitted read/cancel requests, and resetting the environment.
7. Define `PASS/FAIL/BLOCKED` criteria so CI does not report green when only Runs A/B executed.

### 18.2. Solution Guidelines

- **A:** `415` is a wrong media type. Fix `Content-Type` before evaluating business logic.
- **B:** invalid field type and nonexistent product ID; `422` reflects validation, not security sink execution.
- **C:** structurally valid request referencing Bob's address; once identity, fixtures, and rejecting layer are confirmed, this is a valid negative authorization check.
- **D:** **positive control candidate**. Confirm `orderId` exists, `ownerId`/tenant match, quantity/address match, and no unplanned side effects occur—then use it as the base for controlled security variations.
- **CI:** if no positive request succeeds, mark `BLOCKED` for checks requiring business-handler execution. A properly rejected negative case can pass individually without replacing positive coverage.

## 19. Checklist Before Accepting DAST Input Data

- [ ] Endpoint inventory and contract exist for methods, paths, media types, schemas, and expected responses.
- [ ] A working **positive request** exists for each workflow under test, or uncovered gaps are documented.
- [ ] Data is **100% synthetic**, including users, addresses, products, orders, and test tokens.
- [ ] Referenced IDs exist, match owner/tenant, and sit in the right business state.
- [ ] Fields satisfy type/format/enum/range/length rules; conditional fields and arrays hold valid values.
- [ ] HTTP headers, content type, form encoding/multipart, and timezones match the contract.
- [ ] Session is active, `/api/me` confirms actor/tenant, and tokens never leak across jobs.
- [ ] CSRF tokens and hidden fields are fetched dynamically from the right form, session, and moment.
- [ ] Multi-step workflows capture dynamic IDs/cursors from current-run responses.
- [ ] Side-effecting requests are controlled via fixtures, budgets, and contract-compliant resets/idempotency.
- [ ] ZAP Spider/API discovery stays in scope and never assumes random generated values are business-valid.
- [ ] OpenAPI imports are supplemented with permission and business preconditions via test harnesses.
- [ ] Each security negative case mutates purposefully and checks an oracle beyond HTTP status.
- [ ] `400/401/403/409/415/422` classified by rejecting layer; never infer security from status codes alone.
- [ ] Unreachable routes marked `BLOCKED/INCOMPLETE` with assigned owners.
- [ ] SAST Semgrep/CodeQL inspects source–sink paths/guards DAST may not have reached.
- [ ] CI archives commit, tools, fixtures, OpenAPI, scope, actors, and redacted outcomes.
- [ ] Post-test checks verify cleanup, side effects, regressions, and synthetic data integrity.

## 20. Summary

**Configuring valid input data for forms and APIs** is foundational to reliable DAST. A scanner hitting the right URL with an invalid schema, expired session, missing CSRF token, or nonexistent fixture never exercises the business branch it aims to assess. Design inputs across **syntax, types, relationships, permissions, and state**, build resettable synthetic fixtures, and prove **positive flows** before testing security variations.

Within **DEVSECOPS_SAST_DAST**, combine **OpenAPI/HTML forms, ZAP, and API tests** with **Semgrep/CodeQL** to connect runtime surfaces with investigable code paths. Embed valid inputs, session verification, stateful workflows, and negative tests into CI/CD, retain scoped evidence, resolve false positives by root cause, and **never treat a run yielding only `4xx` or `0 findings` as proof that an application is secure**.
