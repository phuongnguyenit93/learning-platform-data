# Data Flow Between Frontend, API, Services, and Database

When a user clicks **View Order**, the UI does not query the database itself. The browser sends an HTTP request to the API; the API authenticates the caller, validates data and access permissions, and forwards the request to the business service layer; the service retrieves data via the data access layer; and the result is serialized into an HTTP response for the UI to display. A seemingly simple action can cross multiple layers and multiple **trust boundaries**.

Understanding this flow is foundational for using **SAST** and **DAST** effectively: SAST (e.g., Semgrep, CodeQL) analyzes how data moves through code, whereas DAST (e.g., OWASP ZAP) observes the running application via requests and responses. This lesson belongs to the **Web Fundamentals** section of the DevSecOps SAST/DAST module, focusing on data paths and security verification points.

After this lesson, you will be able to:

- Describe the outbound and return data paths when reading or writing resources.
- Distinguish responsibilities across the frontend, API, service layer, data access layer, and database.
- Identify untrusted data sources and where authentication, authorization, input validation, and safe queries are required.
- Read an HTTP request/response pair and trace it to handler code, SQL queries, and database records.
- Choose where to apply SAST, DAST, and business testing, and explain each technique's coverage limits.

## 1. Components and Responsibilities

A web application can be as simple as a browser calling a monolithic API directly, or as complex as a frontend, API gateway, and multiple microservices. Regardless of deployment shape, the following logical roles commonly appear:

| Component | What It Receives | Primary Processing | What It Returns | Security Notes |
| --- | --- | --- | --- | --- |
| **Frontend** (browser/mobile UI) | User actions, form data, API responses | Collects input, manages UI state, renders results | HTTP requests or updated UI | All values sent by the client must be treated as untrusted; never embed DB credentials or server secrets |
| **API / HTTP controller** | URL, method, headers, cookie/token, body | Routing, authentication, parsing and request validation; delegates to use case | HTTP status, headers, JSON/body | Check caller permissions; bound input; never leak stack traces |
| **Service layer** (service/domain) | Interpreted request, identity/role, input data | Enforces business rules, orchestrates steps, defines transactions | Domain result or meaningful error | Object-level authorization, state constraints, and business rules |
| **Data access layer** (repository/DAO/ORM) | Search criteria, data to persist | Parameterized queries, reads/writes, row mapping | Records, lists, operation results | Never concatenate user data into SQL; limit DB account privileges |
| **Database** (DB) | Queries over an authorized connection | Reads, writes, constraint/key enforcement, maintains transactions | Rows, updated counts, DB errors | Enforce permissions, constraints, backups, and appropriate encryption |

**Important:** These layers are *architectural roles*, not necessarily five separate servers. The API, service, and repository may live in one process; a gateway, cache, message queue, or downstream services may sit in between. Not every request hits the DB: some return cached data, call another service, or publish background events.

```mermaid
flowchart LR
    U["User"] --> FE["Frontend / Browser"]
    FE -- "HTTPS request" --> GW["Reverse proxy / API gateway"]
    GW --> API["API: route, auth, validate"]
    API --> SVC["Service: business logic, authorization"]
    SVC --> REPO["Repository / ORM"]
    REPO -- "SQL + parameters" --> DB[("Database")]
    DB -- "Records / result" --> REPO
    REPO --> SVC
    SVC --> API
    API -- "HTTP response" --> FE
    FE --> U
```

Arrows from left to right depict the call path; return paths depict results flowing back. At each component boundary, data may be **transformed, enriched, validated, or filtered**.

## 2. Read Data Flow: Viewing an Order

Suppose logged-in user A clicks to view order `42` in a shopping application.

### 2.1. Path from Browser to API

1. The UI creates a `GET /api/orders/42` request and sends it over HTTPS. If the app uses session cookies, the browser automatically attaches matching cookies per domain, path, and `SameSite` rules; if using tokens, attachment follows the auth design.
2. A reverse proxy or API gateway receives the request and may apply TLS termination, routing, rate limiting, or preliminary checks.
3. The HTTP framework routes `GET /api/orders/{id}` to a handler; the parser extracts `id = 42` and checks data format.
4. Middleware/handler identifies the caller from credentials; if not validly logged in, the app typically returns `401 Unauthorized`.
5. The handler invokes the service with the **order ID and verified identity**. The service checks whether user A is allowed to view this order per ownership, role, or tenant policies.

### 2.2. Path to the DB and Back to the UI

6. The repository builds a safe query, e.g., selecting the row matching `id = 42` **and** `owner_id = A`, passing bound parameters to the driver/ORM.
7. The DB executes the query under the application account's privileges and returns the matching row or an empty result.
8. The service processes the result; the API picks permitted fields and builds JSON. Never expose internal columns, sensitive payment details, or other users' data unnecessarily.
9. The API returns the HTTP response with status and content type. The frontend parses JSON, updates state, and renders safely into the DOM.
10. On errors, the UI shows a user-friendly message; server logs retain technical diagnostics needed for investigation without exposing secrets or internal details.

```mermaid
sequenceDiagram
    autonumber
    actor U as User A
    participant F as Frontend
    participant A as API
    participant S as OrderService
    participant R as Repository
    participant D as Database
    U->>F: Click "View order 42"
    F->>A: GET /api/orders/42 + session
    A->>A: Route, authenticate, validate ID
    A->>S: getOrder(42, currentUser)
    S->>R: findOwnedOrder(42, userId)
    R->>D: SELECT ... WHERE id=? AND owner_id=?
    D-->>R: Row or empty
    R-->>S: Order or null
    S-->>A: DTO or not-found error
    A-->>F: 200 JSON or 4xx
    F-->>U: Render order or error state
```

### 2.3. Corresponding HTTP Request and Response

Illustrative request:

```http
GET /api/orders/42 HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: session=<redacted>
```

Illustrative success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, no-store

{
  "id": 42,
  "status": "PAID",
  "total_cents": 259000,
  "currency": "VND"
}
```

Values and hostnames are purely educational. Cookies are redacted; never copy real session credentials into examples, tickets, or scan reports. For private data, consider caching policy: `no-store` is a prudent default when responses hold sensitive info.

A database row may also store `owner_id`, `internal_note`, timestamps, and other metadata. The API should return an appropriate **DTO / response schema** rather than serializing raw DB rows directly without field control.

## 3. Write Data Flow: Creating an Order

Write paths usually involve more steps than reads because business rules and consistency must be checked.

For example, the user clicks **Place Order**:

1. The UI sends `POST /api/orders` with inputs such as product SKU, quantity, and an allowed shipping address.
2. The API authenticates the caller and validates body structure: valid JSON, positive integer quantity, bounded string lengths, required fields.
3. The service retrieves product prices from a **trusted server-side source**. Never trust a browser-computed total or a client-declared `user_id`.
4. The service checks permissions, product status, inventory, limits, and business rules.
5. The service opens an appropriate transaction; the repository inserts the order and line items while updating inventory with concurrency protection.
6. The DB enforces constraints such as foreign keys, unique constraints, and `NOT NULL`; on failure, the transaction must roll back cleanly.
7. The API returns `201 Created` with the assigned order ID and required fields; the frontend updates the screen.

```mermaid
sequenceDiagram
    autonumber
    participant F as Frontend
    participant A as API
    participant S as OrderService
    participant D as Database
    F->>A: POST /api/orders (items, address)
    A->>A: Auth + schema validation
    A->>S: createOrder(currentUser, input)
    S->>S: Compute price, check stock, policy
    S->>D: BEGIN / write order & items / update stock
    alt All conditions valid
        D-->>S: COMMIT + order_id
        S-->>A: Order DTO
        A-->>F: 201 Created
    else Invalid data / concurrency conflict
        D-->>S: ROLLBACK / controlled error
        S-->>A: Business error
        A-->>F: 409 or appropriate 4xx
    end
```

### 3.1. Why Is Frontend Validation Not Enough?

The UI can check that quantity is positive to give fast feedback, yet callers can bypass the UI and send crafted HTTP requests directly. Therefore:

- **Frontend validation:** improves UX with immediate feedback; not a security boundary.
- **API validation:** enforces types, formats, sizes, basic ranges, and the request contract.
- **Business validation:** checks rules by role, order state, balance/inventory, status, and contextual limits.
- **DB constraints:** protect final data integrity, such as foreign keys, unique keys, and check constraints.

These layers **complement each other**. String length checks do not replace parameterized queries, type checks do not replace authorization, and DB constraints cannot express every business rule.

### 3.2. Multi-Step Writes Must Address Transactions and Duplicate Requests

Suppose an order spans an `orders` record and multiple `order_items` rows. If `orders` commits while `order_items` fails, the system can be left inconsistent without proper transaction management.

Also account for duplicate requests caused by double-clicks or frontend retries after connection drops. For operations like order creation or payment, systems can use a client-supplied **idempotency key** that is **validated and stored server-side under an appropriate scope** so retries do not repeat side effects. Simply sending an idempotency key header is not enough; bind the key to caller, payload, and processed result.

In multi-service architectures, a single DB transaction cannot span remote services. Where message brokers are used, the outbox pattern and idempotent consumers help; designs must explicitly specify consistency guarantees and failure recovery.

## 4. Which HTTP "Compartments" Carry Data?

An HTTP request has multiple input compartments, each capable of influencing processing:

| Location | Example | Typical Purpose | Can Any Caller Freely Modify It? |
| --- | --- | --- | --- |
| **URL path** | `/api/orders/42` | Resource identification | Yes, prior to sending the request |
| **Query string** | `?page=2&sort=created_at` | Filtering, pagination, sorting | Yes |
| **HTTP method** | `GET`, `POST`, `PATCH`, `DELETE` | Requested operation | Yes |
| **Request headers** | `Authorization`, `Accept`, `Content-Type` | Auth, content negotiation, body format | Yes; identity must be verified, never trust arbitrary headers |
| **Cookie** | `session=...` | Session and state per design | Browsers enforce cookie rules; server must still verify the session |
| **Request body** | `{"quantity":2}` | Creation/update payload | Yes |
| **Server-derived context** | `currentUser.id` from verified session | Identity, permission, and audit decisions | Never allow client-declared values to override this |

For example: when the frontend sends `{"owner_id": 9, "quantity": 2}`, the server **must not use `owner_id` merely because it appeared in JSON**. If a user is placing an order for themselves, `owner_id` must come from the verified identity unless an explicitly authorized administrative use case exists.

### 4.1. Status Codes Communicate Protocol Outcomes

| Status | Common Meaning in APIs | Example |
| --- | --- | --- |
| `200 OK` | Read or action succeeded with a body returned | Fetching order list |
| `201 Created` | New resource created | Creating an order |
| `204 No Content` | Succeeded with no body | Successful delete or update per contract |
| `400 Bad Request` | Request invalid per API convention | Malformed JSON body |
| `401 Unauthorized` | Missing or invalid authentication | No valid session |
| `403 Forbidden` | Identified caller lacks permission | Buyer calling an admin action |
| `404 Not Found` | Resource absent; sometimes used to avoid revealing existence of unauthorized resources | Order does not exist or is outside caller scope per policy |
| `409 Conflict` | Conflicts with current state | Duplicate request, disallowed order state |
| `422 Unprocessable Content` | Syntactically valid structure failing semantic checks (framework/contract dependent) | Invalid quantity |
| `429 Too Many Requests` | Traffic rate limited | Rate limit exceeded |
| `500 Internal Server Error` | Unhandled server error not mapped to a domain error | Internal failure; never return stack traces to clients |
| `503 Service Unavailable` | Service temporarily unavailable | Downstream dependency unreachable |

**HTTP status alone is not proof of security.** For instance, `403` on one request only shows that specific request was denied in that context; testing authorization requires probing across relevant objects, roles, states, and methods.

## 5. Trust Boundaries and Where Vulnerabilities Arise

Layers separate not only responsibilities, but also **privilege and trust**. Data from browsers or external services must be validated before influencing SQL, file systems, HTML, or authorization decisions.

```mermaid
flowchart LR
    U["Browser: untrusted data"] -->|HTTPS| API["API: auth, schema validation"]
    API --> S["Service: object authz, business logic"]
    S --> R["Repository: parameterized queries"]
    R --> D[("DB: least-privilege account")]
    S -. "May call" .-> X["External service / message queue"]
```

### 5.1. SQL Injection: Input Reaching a Query

Dangerous example (educational only, never use in production):

```python
def find_order_bad(conn, order_id):
    query = "SELECT id, owner_id, total_cents FROM orders WHERE id = " + order_id
    return conn.execute(query).fetchone()
```

Here `order_id` can flow from the URL path straight into a SQL string. A caller can alter query meaning if code concatenates raw input into SQL. This is a **source -> sink** path that SAST can catch when rules and data-flow analysis fit.

Use parameterized queries to separate SQL syntax from values:

```python
def find_owned_order(conn, order_id: int, current_user_id: int):
    return conn.execute(
        "SELECT id, owner_id, total_cents, status "
        "FROM orders WHERE id = ? AND owner_id = ?",
        (order_id, current_user_id),
    ).fetchone()
```

This uses `?` placeholders per `sqlite3`; other drivers/ORMs have their own placeholder syntax. The `owner_id = ?` predicate also scopes the query to the verified user, helping prevent object-level authorization flaws. In systems with shared orders or admin roles, implement proper business permission policies rather than assuming all roles share identical access.

**Do not rely on simple type casting as the sole substitute for parameterization**; valid types reduce malformed input without eliminating all injection vectors.

### 5.2. BOLA/IDOR: Right Query, Wrong Authorization

Suppose an API uses a parameterized query:

```sql
SELECT id, owner_id, total_cents
FROM orders
WHERE id = ?;
```

This is not necessarily vulnerable to SQL injection, yet without authorization checks elsewhere, user A can swap the ID in `/api/orders/42` to user B's ID and read B's data. This is **Broken Object Level Authorization (BOLA)**, often described as IDOR.

Verification requires at least two accounts and records with distinct owners. This flaw may **go undetected** if DAST scans with only one account or lacks cross-account scenarios. SAST is also not guaranteed to catch it when policies reside in middleware or depend on runtime context.

### 5.3. XSS: Returned Data Can Execute in the Browser

Data from a DB or API is not automatically safe just because it came from the server. For instance, a product name entered by a seller might contain unexpected HTML.

Avoid assigning untrusted strings to `innerHTML`:

```javascript
// Unsafe if title is untrusted data.
titleElement.innerHTML = order.title;
```

When plain text is intended, use:

```javascript
titleElement.textContent = order.title;
```

If a product genuinely needs to display user-entered rich HTML, use well-maintained context-aware sanitization and appropriate rendering policies; output encoding must match the exact insertion context (HTML text, attribute, URL, JavaScript, etc.), as there is no single universal escape function.

### 5.4. CSRF, CORS, and Authentication

- **CSRF** involves the browser automatically attaching cookie credentials on requests triggered from another context. For state-changing operations, use appropriate CSRF defenses such as tokens or origin checks per design; `SameSite` reduces risk but should not be treated as the sole control in every model.
- **CORS** is a browser mechanism controlling cross-origin response reads by JavaScript. Allowing an origin to read an API **does not replace authentication and authorization**; CORS is not an access blocker for non-browser HTTP clients.
- **Authentication** answers "who is calling?"; **authorization** answers "is that caller allowed to perform this action on this object?". Authorization must live on the server and apply consistently across all related endpoints.
- **Server secrets** such as DB passwords, internal API keys, and signing keys must never be bundled into browser JavaScript or sent to clients. Use secret management systems and least privilege.

### 5.5. Other Boundaries Worth Watching

| Boundary / Processing Point | Risk | Typical Control |
| --- | --- | --- |
| Client -> API | Out-of-bounds input, identity spoofing, malformed requests | Schema/size validation, auth, rate limiting, CSRF protection where appropriate |
| API -> service | Trusting client-supplied permissions, missing object checks | Derive identity from verified context; enforce business permissions |
| Service -> DB | SQL injection, excessive DB privileges, inconsistency | Proper parameterized queries/ORM, least privilege, transactions, constraints |
| API -> browser | PII exposure, XSS, mis-cached sensitive data | Response DTOs, field filtering, contextual encoding, cache policy |
| Service -> external URL | SSRF when users control target URLs | Destination allowlists, block internal networks, handle redirects and DNS per policy |
| Logs/traces | Leaking tokens, cookies, passwords, or personal data | Redaction, log access control, retention limits |

## 6. Short Example: Viewing the Same Request from Frontend and Backend

Let's use **an order-reading API** to show coordination clearly. The illustrative backend uses Python, FastAPI, and `sqlite3`; the frontend uses same-origin JavaScript. This is simplified code focused on data flow; real applications must separately implement login, DB configuration, operational error handling, and rate limiting.

### 6.1. Frontend Sending Request and Handling Result

```javascript
async function loadOrder(orderId, titleElement, errorElement) {
  errorElement.textContent = "";
  titleElement.textContent = "Loading...";

  const response = await fetch("/api/orders/" + encodeURIComponent(orderId), {
    method: "GET",
    credentials: "same-origin",
    headers: { Accept: "application/json" }
  });

  if (response.status === 401) {
    titleElement.textContent = "";
    errorElement.textContent = "Please log in.";
    return;
  }

  if (response.status === 404) {
    titleElement.textContent = "";
    errorElement.textContent = "Order not found.";
    return;
  }

  if (!response.ok) {
    titleElement.textContent = "";
    errorElement.textContent = "Unable to load order.";
    return;
  }

  const order = await response.json();
  titleElement.textContent = "Order #" + order.id + ": " + order.status;
}
```

If the network fails or `response.json()` throws, the function raises an exception; production code should catch errors at the caller level to report cleanly and keep UI state consistent. `credentials: "same-origin"` applies only when frontend and API share an origin; cross-origin deployments require aligned CORS, cookies/tokens, and CSRF protection.

### 6.2. API Translating Request into Domain Operations

```python
from contextlib import closing
import sqlite3
from fastapi import Depends, FastAPI, HTTPException

app = FastAPI()

# Assumed to be implemented in the real authentication module.
# Never read user_id directly from client-declared query/body.
def get_current_user():
    raise NotImplementedError("Integrate application authentication system")

def find_order_for_user(order_id: int, user_id: int):
    with closing(sqlite3.connect("demo.db")) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT id, status, total_cents "
            "FROM orders WHERE id = ? AND owner_id = ?",
            (order_id, user_id),
        ).fetchone()
        return dict(row) if row else None

@app.get("/api/orders/{order_id}")
def get_order(order_id: int, user=Depends(get_current_user)):
    order = find_order_for_user(order_id, user.id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order
```

The `?` placeholders ensure parameters remain separated from SQL syntax in `sqlite3`. The `owner_id = ?` filter takes the ID from the authenticated user, preventing cross-order access when the rule is each user sees only their own orders. Returning `404` for out-of-scope objects avoids disclosing existence, though this must align with security policy and API contract.

**Example limitations:** `get_current_user` is intentionally unimplemented because session/token schemes depend on the system; do not run this endpoint as a production-ready app. Real DB accounts need proper privileges; connections, pooling, transaction management, and logging must fit the framework and expected load.

### 6.3. Mapping Inspection Points Along the Chain

| Location | What to Ask | Evidence |
| --- | --- | --- |
| Frontend `fetch` call | What URL is built? Is data inserted unsafely into HTML? | JS source, Network tab |
| Auth middleware | How are sessions/tokens verified? | Config, auth code, `401` responses |
| API handler | How is `order_id` parsed, validated, and error-handled? | Route/handler, valid and invalid requests |
| Service | Are business ownership/tenant checks enforced? | Multi-account tests; authorization code |
| Repository | Do values pass through placeholders? | Queries, driver API, SAST source-to-sink |
| DB | Are DB constraints and privileges sound? | Schema, DB grants, transaction tests |
| Response | Which fields return to client? Is private data cached? | JSON responses, headers, schema |

## 7. Observing Data Flow During Troubleshooting

When someone reports "unable to view order", trace the live path in logical order:

1. **In the browser:** open Developer Tools -> Network, inspect URL, method, status, and response. Never share real cookies/tokens in screenshots or logs.
2. **At API/gateway:** confirm the request reaches the right host and route; distinguish browser CORS errors from server HTTP responses; inspect routing and auth.
3. **In the service:** using request ID / trace ID, see which step returned a domain error or resource-not-found.
4. **In repository/DB:** verify parameter types, filters, transactions, query timing, and connection privileges. Never execute data-modifying queries on out-of-scope systems.
5. **On the return path:** check status, JSON contract, and frontend error handling.

Example `curl` on an authorized environment with an appropriate test identity:

```bash
curl -i -H "Accept: application/json" \
  https://staging.example.test/api/orders/42
```

If the API requires a session, the request above may return `401` as expected; that does not prove internal route logic was tested. `staging.example.test` is a placeholder.

### 7.1. Correlation IDs and Distributed Tracing

In multi-service architectures, one request may traverse frontend -> gateway -> order service -> payment service -> DB. Passing a **request ID** or trace context across hops links logs and latency. Distinguish:

- **Logs:** record discrete events like access denials, DB errors, and retries.
- **Metrics:** aggregate error rates, latency, request volume, and query duration.
- **Traces:** depict spans/segments belonging to a single request, pinpointing bottlenecks.

Request identifiers should not embed PII or credentials. Redact sensitive headers and personal data in bodies. HTTP traces help establish **the execution path that occurred**; by themselves they do not guarantee all behavior is secure.

### 7.2. Distinguishing Causes Behind Similar Symptoms

| Observation | Possibilities to Check | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Frontend reports network error | DNS, TLS, connectivity, CORS, timeout, JavaScript bug | Whether the request reached the handler |
| API returns `401` | Expired session, missing credential, invalid token | Post-authentication business logic remains untested |
| API returns `403` | Role/permission policy denied access | Whether all object-level authorization checks are sound |
| API returns `404` | Wrong route, non-existent resource, or hiding unauthorized resource | Whether the DB record exists |
| API returns `500` | Code bug, dependency outage, DB issue, misconfiguration | Root cause cannot be inferred from status alone |
| API returns `200` with wrong data | Wrong record lookup, cache bug, serializer leak, missing authz, frontend rendering bug | `200` is never proof of functional correctness or security |

## 8. Where Do SAST and DAST Inspect This Flow?

This directly connects web fundamentals with the DevSecOps SAST/DAST module goals.

### 8.1. SAST Perspective: Analyzing Data Paths in Code

A SAST rule may track:

```text
Source                            Transform                 Sink
order_id from URL   ───────────> service / repository ───> SQL execute
search from query   ───────────> render template ────────> HTML output
URL from request    ───────────> HTTP client ────────────> outbound request
```

With Semgrep or CodeQL, detection depends on **the source code actually scanned**, rules, data-flow capabilities, language, and framework. SQL built from untrusted input can be flagged before deployment. However, SAST may not see gateway routing, live cookie attributes, test session permissions, or runtime DB data.

**Action on a SAST finding:** trace from the flagged line back to the data source, examine execution branches and compensating controls; if confirmed, fix the code, add a regression test, and rescan. Never assume every automated alert is exploitable.

### 8.2. DAST Perspective: Probing Paths Externally

A DAST run can:

1. Send requests to `GET /api/orders/42` with test parameters within approved scope.
2. Observe status codes, bodies, headers, cookies, latency, and error signals on the running app.
3. Use accounts A and B with test fixtures to probe object-level authorization.
4. Exercise routes imported from OpenAPI and authenticated workflows.

OWASP ZAP helps discover and analyze HTTP applications. **Baseline/passive scans** offer early checks yet usually fall short of proving SQL injection or BOLA; targeted tests, accounts, fixtures, and approved active checks are needed.

DAST can catch bugs arising from code, gateways, or configuration combined, yet **cannot see every code path automatically**. Uncrawled APIs, unauthenticated flows, missing stateful preconditions, or queued background features may remain untouched.

### 8.3. Mapping Layers to Security Checks

| Point in Flow | Illustrative Risk | How SAST Helps | How DAST / Dynamic Testing Helps |
| --- | --- | --- | --- |
| Frontend renders API data | DOM XSS | Finds untrusted sources flowing to `innerHTML` / unsafe sinks | Tests inputs with special characters in lab and observes DOM |
| API parses request | Unsafe input, unvalidated params | Inspects validation and data handling | Sends requests with missing fields, wrong types, boundary values |
| API/session | Missing auth checks, weak cookie config | Audits middleware and session handling | Probes anonymous/expired sessions, inspects response headers/cookies |
| Service authorization | BOLA/IDOR, privilege escalation | Flags missing check patterns if rules understand code | Compares outcomes across A/B/admin on distinct objects |
| Repository/DB | SQL injection, faulty query predicates | Catches SQL concatenation, source-to-sink | Probes valid/anomalous inputs on covered endpoints; inspects results |
| Runtime infra | Header/CORS/redirect/config flaws | Can inspect if config falls under IaC/rule scope | Tests the live authorized deployment directly |
| Message queue / background jobs | Unsafe message payload handling | Traces data inside consumer code | Uses test harnesses or integration scenarios; web DAST may miss it |

**Never use one technique's clean result to dismiss the other.** DAST missing SQL injection may simply mean the endpoint wasn't called or lacked payloads; SAST missing BOLA may occur because business rules manifest only with multiple accounts.

## 9. Putting Flow-Based Checks into CI/CD

```mermaid
flowchart LR
    A["Commit / Pull Request"] --> B["SAST: Semgrep / CodeQL"]
    B --> C["Build + unit / integration tests"]
    C --> D["Deploy staging"]
    D --> E["DAST: ZAP / API scenarios"]
    E --> F["Verify, fix, retest"]
    F --> G["Risk-based release approval"]
```

A useful split for an orders API:

- **On pull requests:** run SAST across frontend, controller, service, and repository code; inspect queries, HTML output, resource handling, and authorization. Add unit tests for business rules and DB query integration tests.
- **After staging deployment:** run DAST against an authorized host; import the API contract, configure test accounts, sessions, A/B fixtures, and target workflows. Record environment, image version, HTTP methods, and tested roles.
- **When findings appear:** map DAST endpoints to handlers and source code, or map SAST findings to endpoints and reproduction cases. Classify false positives with evidence rather than disabling broad rules.
- **Before release:** confirm fixes landed, regression tests ran, and significant coverage gaps are documented.

Starter example commands (**do not substitute for explicit scope configuration**):

```bash
# Scan code at the chosen path; adjust to your actual repo layout.
semgrep scan --config auto services/order-api

# Baseline scan against an authorized staging target.
zap-baseline.py -t https://staging.example.test -J zap-report.json
```

CodeQL is another SAST option when matching languages, analysis databases, and query packs are available. For ZAP, baseline mainly crawls and runs passive checks; active checks require approved scope, accounts, and test conditions. Never run state-altering scans on unauthorized environments.

## 10. Exercises: Tracing Data and Locating Controls

### Exercise A: "Swapping the ID Reveals Someone Else's Order"

**Prompt:** User A views `/orders/42` normally. Changing the ID in the URL still returns user B's order.

**Analysis:** Data flows from the frontend path through handler, service, and repository. Even if the SQL query is parameterized, missing object-level authorization creates a BOLA flaw. Fix access policy to bind queries to the server-verified identity, and test A->A, A->B, B->A, plus special roles if applicable.

### Exercise B: "Special Characters Break Search"

**Prompt:** Entering a string with quotes into search causes the API to return `500`.

**Analysis:** Inspect the frontend request, API logs, and repository query. It may be escaping failure, missing validation, or unsafe SQL string concatenation; `500` alone does not prove SQL injection. Use SAST to trace source-to-sink, switch to parameterized queries, and add regression tests for special characters.

### Exercise C: "Scanner Reports Clean, Yet Admin Screen Leaks"

**Prompt:** ZAP ran unauthenticated and reported zero alerts; later an admin inspects `/admin/orders` and sees excess fields returned.

**Analysis:** DAST scope lacked admin access, leaving that feature unassessed. Add authenticated contexts, API contracts, authorized accounts, and role scenarios; use SAST to inspect serializers/DTOs and permission policies.

### Exercise D: "User Sends a Lower Total from the Frontend"

**Prompt:** Order creation sends `total_cents` computed by the frontend; a caller changes it to `1` and the server creates the order at that price.

**Analysis:** This violates the client–server trust boundary. The API may accept item SKUs/quantities, yet the service must look up real prices from server sources, apply valid discounts, and validate state before writing to the DB. Add negative tests with tampered totals.

### Exercise E: "UI Reports Failure, Yet DB Created the Order"

**Prompt:** On `POST /api/orders`, the frontend times out and the user clicks again; the DB ends up with two identical orders.

**Analysis:** The response may have been lost after the transaction committed. Separate transport errors from business outcomes, implement retry and idempotency controls for order creation, inspect logs/traces, and add tests for duplicate requests.

## 11. Checklist for Tracing a Web Data Flow

Use these questions during code review or test analysis:

1. **Entry point:** does data come from path, query, body, headers, cookies, DB, or external services? Who controls this value?
2. **Path:** which endpoint does the frontend call; how does the gateway rewrite it; which handler/service processes it; which repository/DB tables are touched?
3. **Identity and permissions:** where is the caller verified; where are role, owner/tenant, and business state checked?
4. **Input controls:** are type, length, and format validated; are parameterized queries and sink protections enforced?
5. **Data writes:** are transactions, constraints, concurrency controls, and retries handled properly?
6. **Return path:** which fields may be returned, how is output encoded/rendered, and could caches or logs leak data?
7. **Evidence:** which files/rules did SAST scan; which hosts/methods/roles/workflows did DAST cover; is the issue reproducible?
8. **Regression testing:** after fixing, do tests cover the triggering condition and affected objects/roles?

### Takeaways

- The frontend **collects and displays**, the API **receives requests and enforces contracts**, the service **executes domain logic and permissions**, the repository **accesses data**, and the DB **persists and enforces constraints**.
- Data flows both **outbound** (request -> processing -> DB) and **inbound** (DB -> DTO -> response -> UI). Flaws can arise in either direction.
- Client-sent data is **untrusted**, even after JavaScript validation or when a value looks like a valid ID.
- **SAST** traces data flows and risky patterns in code. **DAST** tests live deployment behavior externally. Both require clear scope and evidence.
- To verify an alert, **trace from HTTP request through handler, permissions, query, and response**, then retest after fixing.
