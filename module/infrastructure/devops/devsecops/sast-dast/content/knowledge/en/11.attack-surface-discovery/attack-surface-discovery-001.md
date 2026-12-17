# Collecting URLs, Endpoints, and HTTP Methods from an Application

## Lesson Objectives

Before dynamically testing an application, the DevSecOps team needs to know **what entry points the application has** and **which HTTP methods each entry point accepts**. If a tool only opens the home page and collects a few links, many APIs, paths requiring login, multi-step business workflows, and actions that only appear when JavaScript runs may go untested. Conversely, unbounded collection can also send the scanner to third-party systems or accidentally trigger data-modifying actions.

This lesson belongs to the **Attack Surface Discovery** chapter of the **DEVSECOPS_SAST_DAST** module. The focus is on building an inventory of **URLs, endpoints, HTTP methods, and access contexts** from a running application as input for **DAST with OWASP ZAP**. Information from source code and SAST results from **Semgrep/CodeQL** can supplement missing entry points; however, a record from source code does not yet prove that the endpoint is deployed or reachable.

After this lesson, you will be able to:

- Distinguish between a concrete URL, route/endpoint, HTTP method, and business operation.
- Collect entry points from HTML crawling, browsers, proxies, OpenAPI documentation, test traffic, and application inventories.
- Verify that an endpoint is actually active, its authentication state, and permissions per role.
- Normalize, deduplicate, and store evidence without losing the distinction between methods or routes.
- Track coverage, unobserved points, and the limitations of discovery tools.
- Export an inventory for ZAP/CI/CD within the approved scope.

## 1. The Attack Surface Is a Set of Entry Points, Not Just a List of Web Pages

An e-commerce application may contain:

- Home page and product pages accessed via **GET**.
- APIs to retrieve the cart via **GET** and update the cart via **POST/PATCH/DELETE**.
- Login, token refresh, and logout APIs.
- Administrative endpoints reserved for appropriate roles.
- Callbacks/webhooks, upload endpoints, and asynchronous jobs.
- GraphQL operations sharing the same HTTP URL.

All of these form data pathways from the outside into the system. During surface discovery, it is necessary to distinguish:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Concrete URL** | https://staging-shop.example.test/products/42?view=full | An address consisting of scheme, host, path, and optionally query |
| **Route/endpoint** | /products/{id} | Path pattern handled by the application, which can accept multiple IDs |
| **HTTP method** | GET, POST, PUT, PATCH, DELETE | Protocol action on a resource; must be paired with the endpoint |
| **Operation** | POST /api/cart/items | Method + route pair, a useful unit for managing API coverage |
| **Parameters** | id in path, q in query, JSON body | Places where the application receives data to be tested |
| **Role/session** | anonymous, customer, staff | Conditions required to observe or invoke the operation |
| **Business workflow** | login → create cart → add product | Sequence and state required for the endpoint to function |
| **Host/environment** | staging-api.example.test | Deployment boundary and testing authorization |

**GET /api/orders and POST /api/orders are two different operations**, even though they use the same path. Similarly, two URLs /products/42 and /products/43 can often belong to the same route /products/{id}, but the values 42 and 43 may belong to different tenants or permission states. To understand risk, both the **route pattern** and **observed examples** must be preserved.

## 2. Defining Scope Before Collection

Surface discovery can send requests to a running system, even when active scanning is not enabled. Before crawling, there must be authorization to test and clear boundaries.

| Scope Component | Illustrative Example | Why It Is Needed |
| --- | --- | --- |
| Hostname and port | staging-shop.example.test:443 | Avoid accidentally accessing a partner domain or another host |
| Scheme | HTTPS | Ensure testing targets the correct serving path |
| Path prefix | /, /api/v1/ | Limit the functionality being discovered |
| Allowed methods | GET and POST only on synthetic data | Avoid invoking actions with unintended side effects |
| Environment | isolated staging | Do not affect production users |
| Accounts and tenants | customer-test-a, customer-test-b | Test coverage across roles and ownership |
| Rate and concurrency | limits approved by service owner | Avoid causing overload |
| Duration and total requests | stop when threshold is reached | Do not let the spider run unbounded |
| Excluded paths | real payments, data deletion | Protect business state |
| Redirect handling | do not follow to hosts outside allowlist | Maintain testing authorization boundaries |

**A hostname in HTML, JavaScript, DNS, or a configuration file does not prove authorization to scan.** If the application redirects to a payment gateway, CDN, identity provider, or partner API, only record it as a dependency. To send tests to that destination, separate authorization and scope are required.

The URLs and hostnames in this lesson use the **example.test** domain for illustration, not a real scan target.

## 3. Sources for Collecting URLs, Endpoints, and Methods

No single source guarantees completeness. A good inventory must cross-reference **expected documentation**, **observed traffic**, and **information from the application**.

| Source | What Is Obtained | Limitations to Record |
| --- | --- | --- |
| HTML link crawling | URLs present in anchors, forms, and visited pages | Misses unlinked APIs, routes requiring login, or JavaScript-generated routes |
| Controlled browser interaction | Navigation URLs, Fetch/XHR, methods, and request bodies | Only sees executed flows; risks triggering write actions |
| ZAP proxy / HTTP history | Requests/responses actually passing through the proxy | Depends on application/client using the proxy and valid session |
| OpenAPI specification | Expected paths, methods, parameters, request/response schemas | Spec may be out of sync with deployment and does not guarantee requests succeed |
| GraphQL schema or operation inventory | Queries, mutations, operation names, and data types | Multiple operations share one HTTP URL; introspection may be restricted |
| API collection / test suite | Tested operations and request templates | Reflects only the current test suite; may lack branches and roles |
| Authorized access logs / gateway telemetry | Endpoints, methods, status codes from real traffic | Sensitive data, may mask routes; does not automatically prove permission to scan |
| Route definitions from source | Routes declared in controllers, routers | May not be deployed yet or may be blocked by feature flags, gateway, or auth |
| Sitemap/robots.txt | Hints of paths that may exist | Not a complete list and **not permission to test** |
| System inventory and service contracts | Managed hosts, service owners, and APIs | May be outdated; must cross-check with runtime version |

An endpoint present in OpenAPI but absent from traffic may be **undiscovered**, not necessarily removed. An endpoint appearing in traffic but missing from documentation may be **undocumented** or an obsolete entry point. Both cases must be clearly recorded.

## 4. Controlled Discovery Lifecycle

~~~mermaid
flowchart TD
    A["Finalize target, authorization, and budget"] --> B["Obtain approved inventory and API spec"]
    B --> C["Record browser/API flows with test accounts"]
    C --> D["Supplementary crawl within allowlist"]
    D --> E["Export requests, URLs, methods, and responses"]
    E --> F["Normalize routes, methods, parameters, roles"]
    F --> G["Cross-check expected sources with observations"]
    G --> H{"Missing critical endpoints, roles, or flows?"}
    H -->|Yes| I["Add fixtures/sessions/docs, verify scope"]
    I --> C
    H -->|No or remaining recorded limits| J["Finalize surface baseline for DAST"]
    J --> K["Scan per policy, store evidence, and update inventory"]
~~~

### Step 1 — Prepare the Environment

Confirm the deployment under test, root URL, health, owner, and access permissions. Create **synthetic data**, test roles, and reset mechanisms when operations change state. Block destructive routes and unauthorized destinations at the tool or environment level.

### Step 2 — Import Expected Sources

Gather OpenAPI specs, route inventories, and approved business flows. Record the spec version alongside the application version to avoid comparing new documentation against an old deployment.

### Step 3 — Record Valid Requests

Use a browser or test client to execute **allowed flows**. Save the method, path, response status, and role used. Do not record cookies, tokens, or real user data into reports.

### Step 4 — Supplementary Crawl

Run a crawler to find additional links within the allowlist. For SPA applications, use an appropriate JavaScript/browser-based discovery mechanism, while restricting data-modifying actions.

### Step 5 — Normalize and Cross-Check

Group multiple URLs sharing the same route pattern where appropriate, while keeping method, role, query schema, and API version separate. Tag the evidence source: spec, observed traffic, UI flow, or source.

### Step 6 — Verify Coverage

Confirm requests reached the **right backend**, with the right account, rather than just returning a login page or auth error. Record untested status rather than assuming the scanner covered everything.

## 5. Collecting from HTTP Requests and Responses

An actual request passing through a proxy reveals **the method that was used**, not necessarily **all methods the endpoint supports**.

~~~http
GET /api/v1/products/42?currency=VND HTTP/1.1
Host: staging-shop.example.test
Accept: application/json
Authorization: Bearer REDACTED_TEST_TOKEN
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"42","name":"Sample product","currency":"VND"}
~~~

From these two messages, we can record:

- Observed URL: https://staging-shop.example.test/api/v1/products/42?currency=VND.
- Method: GET.
- Candidate route: /api/v1/products/{id}.
- Query parameter: currency.
- Role/identity: a test user with a Bearer token.
- Status: 200 at the time of observation.
- Evidence: request ID or link to the token-redacted record.

**Do not automatically record POST/PUT/DELETE as supported** just because the GET path returned 200. To know other methods, prioritize router/OpenAPI documentation and observed valid calls; if further verification via requests is needed, only do so within approved scope, with appropriate accounts and data.

### HTML Forms

A form may specify its action and method:

~~~html
<form action="/search" method="get">
  <input name="q">
  <button type="submit">Search</button>
</form>
~~~

It suggests **GET /search** with parameter q. Another form using POST may carry a CSRF token and create data; do not submit automatically in bulk just because an action attribute is seen.

In HTML, if a form's method is not declared, the form defaults to **GET** per standard HTML behavior. However, JavaScript may intercept the submit event and send a different request; actual traffic must be observed to know the method used at runtime.

### Fetch/XHR in SPAs

~~~javascript
// Hypothetical frontend example, only for identifying the operation.
fetch("/api/v1/cart/items", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ productId: "sample-42", quantity: 1 })
});
~~~

This code suggests **POST /api/v1/cart/items** with a JSON body. It is necessary to observe the response and check which origin the URL resolves against, whether the request actually executes in an approved flow, and whether the endpoint requires an identity/CSRF token.

## 6. Distinguishing Concrete URLs and Route Patterns

In a real API, the following URLs may be handled by the same route:

~~~text
GET /api/v1/products/42
GET /api/v1/products/43
GET /api/v1/products/43?currency=USD
~~~

A balanced inventory should record:

~~~text
Host: staging-shop.example.test
Operation: GET /api/v1/products/{productId}
Path parameter: productId
Query parameter: currency
Observed examples: /42, /43, /43?currency=USD
Observed roles: anonymous, customer-test
Evidence: ZAP history + approved OpenAPI
~~~

However, **do not indiscriminately merge** routes with different security semantics:

- /api/v1/users/me and /api/v1/users/{id} may have different authorization rules.
- /api/v1/orders/current and /api/v1/orders/{orderId} may differ in data types.
- /api/v1/files/export and /api/v1/files/{name} may have different handling logic.
- /admin/users/{id} and /api/v1/users/{id} may belong to different services and policies.

Without a router spec, inferring a route pattern from two URLs is only a **hypothesis**, not a certainty. Preserve the raw URL and source information to avoid losing evidence.

### URL Components to Pay Attention To

| Component | How to Handle |
| --- | --- |
| Scheme | Keep HTTPS and HTTP separate if both are in scope; do not automatically scan the HTTP version if unauthorized |
| Hostname | Normalize to lowercase per hostname rules, but preserve host boundaries |
| Port | Distinguish services by port; do not automatically scan all ports |
| Path | Preserve the path and meaningful delimiters; avoid arbitrarily changing case |
| Query key | Record parameter names and types instead of only storing current values |
| Query value | Keep synthetic/redacted examples when needed for reproduction; avoid storing secrets |
| Fragment | The part after # is not sent in standard HTTP requests; can be important for client-side SPA routing |
| Percent-encoding | Decode/canonicalize carefully; avoid altering route meaning or bypassing controls |

A query string can contain parameter order, repeated keys, and encoded characters that carry meaning for the application. **Do not over-sanitize and replace it with a non-equivalent URL.** Store the secret-redacted raw URL alongside the normalized route information.

## 7. How to Identify HTTP Methods

Commonly used HTTP methods:

| Method | Common Meaning | Notes During Discovery |
| --- | --- | --- |
| GET | Read a resource | By standard should have no business-state-changing side effects, though an application may implement it improperly |
| HEAD | Retrieve response metadata similar to GET without a body | Do not assume every router/middleware handles HEAD identically to GET |
| POST | Submit data, create, or trigger an action | May change state, send emails, start background jobs, or perform transactions |
| PUT | Create/replace a resource at a URI | Usually has write effects; requires test data and authorization |
| PATCH | Partial update | May produce different states across repeated calls |
| DELETE | Delete a resource | Do not trigger by default in automated scans without a plan |
| OPTIONS | Capability negotiation or CORS preflight | Allow headers/CORS responses are not a complete list of permissions or actual methods |

**A method having safe/idempotent semantics in HTTP is not enough to conclude an endpoint is implemented safely.** GET can accidentally trigger write operations; PUT/DELETE are considered idempotent in standard semantics yet still cause side effects. Do not use idempotency as an excuse to test on production.

### How Can Supported Methods Be Determined?

Evidence priority should be ordered as:

1. **Official route/OpenAPI for the exact deployed build**.
2. **Valid requests observed** in browsers, test suites, or authorized gateway logs.
3. **Controlled verification** using a test client on an approved environment.
4. Secondary signals such as HTTP 405 responses and the Allow header, or OPTIONS/CORS; these signals are **not guaranteed to be complete** and may be decided by a gateway.

For example, **405 Method Not Allowed** can indicate the sent method is not accepted at one layer. It does not automatically prove that all other methods will be processed by the application after passing authentication, feature flags, or a reverse proxy. **OPTIONS** used for CORS preflight typically only describes methods/headers allowed in a cross-origin context, not all business operations.

### Method Override and Special APIs

Some systems use a **method override** mechanism via a header or form field. An HTTP POST at the network layer can be interpreted by the framework as a PUT/DELETE operation inside the application if that mechanism is enabled. Record both the **wire method** and the **logical router method** when they differ.

With GraphQL, many queries and mutations can go through the same **POST /graphql**; counting URLs/HTTP methods does not reflect the number of operations. It is necessary to also inventory operation names, query/mutation types, roles, and sensitive fields. With WebSocket and other protocols, post-connection events also cannot be fully represented merely by a list of HTTP methods.

## 8. Discovery by Role and Login Session

A scanner running as anonymous often misses functionality behind login. Coverage should be evaluated by **operation × role × session state**.

| Group | Example Entry Points | Test Condition |
| --- | --- | --- |
| Anonymous | GET /products, POST /auth/login | No session required or fresh session |
| Customer A | GET /account, GET /orders/{id} | Authorized for A's synthetic data |
| Customer B | GET /orders/{id} | Check separation for resources belonging to B |
| Staff | GET /admin/reports | Approved account with corresponding privileges |
| Session expired | GET /account after token expiration | Observe 401/redirect and authentication mechanism |

**Role-based coverage** is important for detecting authorization flaws and improper object access. To evaluate an operation, you need to know **whether the request was processed with the proper permissions**, not just see the URL return some HTTP status code.

A common mistake: the scanner loses its cookie, and every request returns the login page with HTTP 200. In that case, the report may record dozens of URLs while failing to test any logic behind authentication.

### Preparing Accounts and Fixtures

1. Create at least one account per role to test and separate test tenants if the application supports multi-tenancy.
2. Create synthetic resources: test orders, products, profiles, or files.
3. Confirm the login flow, CSRF tokens, and session refresh mechanism.
4. Record an **authenticated** sample request so the scanner can detect the logged-in state.
5. Verify the response contains data appropriate for that role, rather than relying solely on status 200.
6. Clean up data after the scan run; do not write secrets into source or artifacts.

## 9. Working with ZAP to Build an Inventory

**OWASP ZAP** can act as a proxy recording traffic between a browser/test client and the application, provides spider mechanisms and add-ons supporting JavaScript applications, as well as the ability to import API specs depending on the version/installation.

### 9.1. Creating a Baseline via Proxy

Suggested workflow:

- Only configure the proxy for the test browser or client on the test machine/environment.
- Confirm the target is in the allowlist and traffic goes through the right staging hostname.
- Use a test account to walk through approved business flows.
- Inspect HTTP history and the Sites tree to identify URLs, methods, query parameters, bodies, and responses.
- Tag observed operations with role, session, flow name, and timestamp.
- Export reports, HAR, or appropriate artifacts after **redacting cookies, tokens, and personal data**.

Do not install a proxy CA onto real user devices or disable TLS verification system-wide. If HTTPS inspection requires trusting the proxy certificate, only do so on the test client per the organization's security guidelines.

### 9.2. Spider and AJAX Spider

The traditional spider can follow HTML links; the AJAX Spider or browser-driven discovery can uncover additional JavaScript-generated requests. However:

- Crawlers do not understand all business states; clicking a button can create or delete data.
- Out-of-scope URLs can appear in scripts, redirects, or iframes.
- Authenticated pages may fail to crawl if the session expires.
- Specific toolsets and options vary by ZAP version.
- Passive analysis in ZAP does not send test payloads on its own, but the spider **still sends requests** and generates load.

For the **surface collection** step, there is no need to enable active scan yet. Run active scanning only with a separate plan/limits and after confirming dangerous endpoints are excluded.

### 9.3. Importing OpenAPI and Cross-Checking Traffic

If the team has an OpenAPI spec for staging, it can be used to supplement operations the crawler missed, provided you:

- Cross-check the server/base path in the spec against the authorized host.
- Inspect methods, security schemes, path variables, and body schemas.
- Supply test data for endpoints requiring existing IDs.
- Do not automatically send write/delete operations without a plan.
- Record status: present in spec, observed, validly tested, or insufficient permissions.

**An operation appearing in the spec does not mean ZAP has tested that operation.** If requests repeatedly return 401/403, the account or token may be misconfigured; if they return 404, the spec and deployed build may differ.

## 10. Controlled Merging and Deduplication

When gathering data from ZAP, browsers, API specs, logs, and source, near-duplicate records frequently appear. Normalization must remain auditable:

### 10.1. Suggested Identifier Key

At the operation level, you can use the combination:

~~~text
environment + scheme + hostname + port + http_method + normalized_route
~~~

However, this key is not sufficient for all situations:

- The same GET /api/orders/{id} may be tested with user A and user B; **role/tenant** is an additional testing dimension.
- The same POST /graphql contains multiple operations; **GraphQL operation identity** is required.
- The same URL for API v1 and v2 may specify version via headers, content negotiation, or query.
- The same route receiving JSON vs. multipart requests has different logic; record **content type and schema**.
- An API supporting method override has a wire method different from the router method.

**Retain sanitized raw records** while generating normalized records for analysis. When two sources conflict, prioritize flagging them for verification rather than arbitrarily picking one and deleting the other.

### 10.2. Useful Deduplication Rules

| Input | Suggested Decision | Reason |
| --- | --- | --- |
| GET /products/42 and GET /products/43 | Can merge under same route | Only ID value differs, if confirmed by router |
| GET /products/42 and DELETE /products/42 | Do not merge operations | Different methods and operational risks |
| GET /users/me and GET /users/42 | Do not merge without evidence | Different authorization semantics may exist |
| POST /graphql with order creation mutation and order view query | Do not merge for business testing | Same HTTP URL but different operations |
| URLs with same query parameter names but different values | Merge route, retain schema and examples | Values are useful for reproduction but do not create new routes |
| Host staging-api and host partner-api | Do not merge | Different owners and testing authorizations |
| 401 without token and 200 with token | Keep both authorization observations | Not a meaningless duplicate |

## 11. A Practical Inventory Template for DAST and CI/CD

An inventory needs to separate the **test plan** from **execution evidence**. The YAML below is an illustrative internal template, not a configuration file ZAP natively understands:

~~~yaml
attack_surface_inventory:
  application: demo-shop
  environment: isolated-staging
  revision: "approved-deployment-sha"
  owner: shop-platform
  approval_reference: "SEC-DAST-EXAMPLE"
  target:
    scheme: https
    host: staging-shop.example.test
    port: 443
  collected_from:
    - approved-openapi
    - zap-proxy-history
    - browser-test-flow

operations:
  - method: GET
    path_template: /api/v1/products/{productId}
    query_parameters: [currency]
    path_parameters: [productId]
    roles: [anonymous, customer-test]
    content_types: [application/json]
    evidence:
      - source: zap-history
        observed_url: /api/v1/products/42?currency=VND
        response_status: 200
        account_role: customer-test
        state: observed

  - method: POST
    path_template: /api/v1/cart/items
    body_fields: [productId, quantity]
    roles: [customer-test]
    content_types: [application/json]
    effects: modifies-test-cart
    evidence:
      - source: approved-openapi
        state: documented
      - source: browser-test-flow
        response_status: 201
        state: observed

  - method: DELETE
    path_template: /api/v1/orders/{orderId}
    roles: [staff-test]
    effects: destructive
    state: excluded-from-automated-crawl
    reason: "Only test under a separate plan with synthetic data"

gaps:
  - operation: GET /admin/reports
    reason: staff-session-not-configured
    owner: admin-team
    follow_up: add-approved-staff-test-flow

scan_policy:
  active_scan: separate-approval-required
  max_requests_per_second: 2
  max_concurrent_requests: 2
  avoid_external_redirects: true
  use_synthetic_data_only: true
~~~

Statuses such as **documented**, **observed**, **tested**, and **excluded** must be consistently defined. An observed HTTP 201 request indicates the function was called and responded successfully at collection time; it **does not automatically prove** it has been thoroughly security-tested.

### Minimum Fields to Include

| Group | Fields to Store |
| --- | --- |
| Identity | application/service, environment, revision, host, scheme, port |
| Operation | method, path template, query/path/body parameters, content type |
| Status | documented/observed/tested/excluded/unreachable |
| Permissions | role, tenant, session type, preconditions |
| Evidence | source, timestamp, response status, sanitized request reference |
| Impact | read-only, creates-data, deletes-data, external-call, sensitive |
| Governance | owner, approval, limits, gaps, and follow-up actions |

## 12. Evaluating Discovery Coverage

Do not use raw URL counts as the sole metric. You can track:

1. **Expected operation coverage:** how many method + route pairs in the spec/inventory were observed and validly invoked.
2. **Role coverage:** whether an operation was checked across all required roles.
3. **Business flow coverage:** login, search, add to cart, reports, and prerequisite steps.
4. **Input coverage:** query/path/body/header/cookie and critical schemas.
5. **Version/environment coverage:** did requests reach the exact build under evaluation?
6. **Actual scan coverage:** from the discovered list, which operations underwent passive/active scanning per policy.

A simple ratio for tracking **discovery coverage by operation**:

\[
Coverage_{observed}
=
\frac{N_{operations\ observed\ valid}}{N_{operations\ approved\ in\ inventory}}
\times 100\%
\]

For example, the inventory confirms **40 operations approved for discovery**, and the scanner/browser observes 28 operations with valid requests. Coverage by this metric is **70%**. That number does not prove 70% of risk has been tested; it only speaks to **observed operation units** relative to the defined denominator.

To measure completeness, break down statistics by role and clearly record operations that are:

- **Unobserved:** present in documentation but no request seen yet.
- **Unauthenticated/blocked:** requests sent but only received login/401/403.
- **Out of scope:** not permitted for discovery/testing.
- **Environment mismatch:** exists only in another build.
- **Observed, not security-tested:** request seen, but corresponding security testing has not been performed.
- **Scan incomplete:** stopped due to timeout, budget, or tool error.

Good discovery must **explain the gaps**, rather than merely boasting a total URL count.

## 13. Hands-On Exercise: Building an Operation List

Suppose a staging shop application has the following documentation:

~~~text
GET    /api/v1/products
GET    /api/v1/products/{id}
POST   /api/v1/cart/items
GET    /api/v1/orders/{orderId}
DELETE /api/v1/orders/{orderId}
GET    /admin/reports
~~~

From a ZAP proxy run using the **customer-test** account, the team observes:

~~~text
GET /api/v1/products                    -> 200
GET /api/v1/products/42                 -> 200
GET /api/v1/products/43                 -> 200
POST /api/v1/cart/items                 -> 201
GET /api/v1/orders/1001                 -> 200
GET /admin/reports                      -> 403
~~~

**Question 1:** How many operations were **successfully observed** if the two product URLs are merged by route?

**Answer:** Four operations: GET /products, GET /products/{id}, POST /cart/items, and GET /orders/{orderId}. GET /admin/reports returned 403 for the customer role, so it does not count as having successfully accessed the functionality.

**Question 2:** Can we conclude that DELETE /orders/{orderId} does not exist?

**Answer:** No. It is in the documentation but **has not been called yet**. Because it has a delete effect, it should not be tested without approval and recoverable fixtures.

**Question 3:** Are the two URLs /products/42 and /products/43 always duplicates?

**Answer:** They may share the route GET /products/{id}, but the original examples must still be kept and authorization boundaries tested if IDs belong to different tenants/users.

**Question 4:** Should we try logging into admin using an account guessed from the 403 error message?

**Answer:** No. Only use a staff-test account provisioned through the valid process. The current status is a **role coverage gap**, not evidence of an authorization vulnerability.

**Question 5:** If source code reveals an additional POST /api/v1/refunds, can we immediately add it to active scan?

**Answer:** No. First verify whether the route is deployed, who owns it, testing authorization, transaction side effects, and sandbox environment. Source is only a **discovery hint source**, not evidence of permission to scan.

## 14. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating the home page as the entire application | Misses APIs and authenticated pages | Combine OpenAPI, proxy, browser flows, and inventory |
| Storing only URLs without methods | Unaware of write/delete operations | Store method + route + role + content type |
| Counting 1,000 URLs with different queries as 1,000 endpoints | Inflates coverage | Normalize routes and parameter schemas, keep raw evidence |
| Merging /users/me with /users/{id} too early | Hides authorization differences | Use router/spec as evidence, preserve semantics |
| Letting a crawler submit all POSTs | Creates unintended records/transactions | Restrict actions, use fixtures and allowlists |
| Using an admin user for all checks | Misses boundaries between roles | Build an operation × role matrix |
| Believing 401/403 means the endpoint was thoroughly tested | Scanner never actually reached business logic | Fix session/role config and inspect responses |
| Interpreting OPTIONS/Allow as an absolute list | Misses methods or misinfers support | Cross-check spec, router, and valid requests |
| Following redirects to partner hosts | Exceeds authorization, generates out-of-scope load | Stop at boundary, request separate approval |
| Putting tokens or cookies into HARs or tickets | Leaks secrets | Sanitize sensitive data, restrict access, store appropriate evidence |
| Treating an observed operation as security-tested | Hollow "scanned" report | Separate discovery state from scan coverage |

## 15. Surface Handoff Checklist for the DAST Team

**Scope and Authorization**

- [ ] Host, scheme, port, path, method, environment, owner, and approval are documented.
- [ ] Redirects, CDNs, third-party services, and excluded endpoints are restricted.
- [ ] Rate limit, concurrency, duration, total requests, stop mechanism, and test data are defined.

**Collection and Normalization**

- [ ] OpenAPI/router cross-checked against browser/proxy traffic and discovered URLs.
- [ ] HTTP methods match evidence; never infer POST/DELETE from GET.
- [ ] Route templates, parameters, content types, API versions, and safe examples are documented.
- [ ] Roles, tenants, session states, and preconditions are captured for critical operations.
- [ ] Distinguishes observed, documented, unreachable, excluded, and security-tested.
- [ ] GraphQL, SPAs, or multi-step flows are documented separately when needed.

**Evidence and Coverage**

- [ ] Raw evidence is stored securely and normalized data is prepared for reporting.
- [ ] Cookies, tokens, and personal data are redacted or protected.
- [ ] Operation/role/flow coverage statistics and untested gaps are documented.
- [ ] Gaps include reasons, owners, and follow-up plans.
- [ ] Results are tied to the exact deployed build, tool version, and collection timestamp.

## Key Takeaways

Attack surface discovery is the process of **collecting, normalizing, and verifying application entry points**, not simply gathering as many URLs as possible. Manage **method + route + parameters + roles + state + evidence**; combine OpenAPI, ZAP proxy/crawler, browsers, and source data to see both expected and actual runtime surface. Clearly document unobserved or unpermitted operations, protect secrets, and enforce resource limits. Only by knowing the scope and coverage can the team accurately interpret DAST results and combine them with SAST findings in CI/CD.
