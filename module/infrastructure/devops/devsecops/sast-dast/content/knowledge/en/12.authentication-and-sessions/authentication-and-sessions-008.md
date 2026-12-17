# Building Isolated Scan Contexts per Role and Customer

## 1. Why Must DAST Distinguish Roles and Customers?

A web application rarely has a single test surface. Unauthenticated visitors see public pages; logged-in customers see their own orders; support staff view a restricted subset of data; administrators perform specific management actions. In **multi-tenant** products, two accounts with the exact same role can belong to **different tenants or data owners**.

When running **DAST (Dynamic Application Security Testing)** against a live app, the **scan context** must carry enough metadata to dispatch requests under the **intended identity, session, and scope**, while separating **allowed** from **denied** outcomes. Scanning OWASP ZAP with a single admin account and concluding “every user is secure” can miss **Broken Object Level Authorization (BOLA/IDOR)**, **Broken Function Level Authorization (BFLA)**, cross-tenant leakage, and session-lifecycle bugs.

In **DEVSECOPS_SAST_DAST**, SAST tools like **Semgrep** and **CodeQL** help inspect auth/authorization code; DAST tools like **OWASP ZAP**, paired with API tests, verify deployed runtime behavior. The two complement each other: **DAST must select the right accounts and states**, while **SAST uncovers endpoints or code branches spiders might miss**.

**After this lesson, learners can:**

1. Distinguish **authentication**, **authorization**, **session**, **role**, **tenant**, **customer**, and **ZAP Context/User**.
2. Design an account–role–tenant–resource matrix using **synthetic data**.
3. Configure login flows and verify each user's session prior to spidering or scanning.
4. Isolate contexts and scan runs so credentials, cookies, and privileges never leak between customers.
5. Write **positive** and **negative** test cases across roles, ownership, and tenants.
6. Understand ZAP Spider/Active Scan limits, triage false positives, and integrate evidence-backed checks into CI/CD.

## 2. Concepts That Must Never Be Used Interchangeably

| Concept | Meaning | Example |
|---|---|---|
| **Authentication** | Determines which identity a request represents | Token proves request came from `customer-a` |
| **Authorization** | Decides whether an identity may perform an action on a specific resource | A can view only A's orders despite being logged in |
| **Session** | Ongoing state of a login or request-linking token | Browser session cookie, access token, or server-side state |
| **Role** | Policy-defined grouping of capabilities | `CUSTOMER`, `SUPPORT`, `TENANT_ADMIN` |
| **Tenant** | Organizational/data isolation boundary in multi-tenant apps | `tenant-blue` vs. `tenant-red` |
| **Customer/user account** | Specific identity belonging to a tenant and one or more roles | `alice-blue` and `bob-blue` are both `CUSTOMER` |
| **ZAP Context** | URL grouping and config for scope, auth, session management, and users in ZAP | `shop-staging-blue` |
| **ZAP User** | Test identity defined inside a Context to execute authenticated actions | Test user `alice-blue` attached to a context |
| **Test scenario** | Account + resource + action + expected outcome | Alice reading Bob's order must be denied |

**Never equate a ZAP Context directly with a tenant.** A ZAP Context defines URLs and how authentication/sessions are handled—it does not understand business authorization rules. One context may hold **multiple ZAP Users** sharing a login flow; conversely, if tenants use different hosts, auth schemes, headers, or scopes, use **separate contexts/jobs**. Separation depends on **safety boundaries and preventing session bleed** in the campaign.

### 2.1. Successful login does not prove proper authorization

Suppose Alice and Bob share the `CUSTOMER` role. `GET /api/orders/order-b` returns Bob's order when called by an authenticated Alice. That is an **object-level authorization** defect even though the server validated Alice's token correctly. Tests checking only for `200` post-login miss this completely.

Likewise, a `SUPPORT` role may view order status without altering prices or exporting payment info. A scanner crawling solely as an admin never tests those boundaries.

## 3. Designing an Identity, Tenant, and Resource Matrix

Before configuring ZAP, draft a **test matrix** approved by the product owner/AppSec. All accounts, resources, emails, and tokens below are **synthetic staging-only data**.

| Test Account | Tenant | Role | Owned Resource | Expected Permissions |
|---|---|---|---|---|
| `anon` | None | Unauthenticated | None | Read public content only |
| `alice-blue` | `tenant-blue` | `CUSTOMER` | `order-a` | Read/update permitted fields on `order-a` |
| `bob-blue` | `tenant-blue` | `CUSTOMER` | `order-b` | Read `order-b`; denied on `order-a` |
| `carol-red` | `tenant-red` | `CUSTOMER` | `order-c` | Only `tenant-red` resources within Carol's rights |
| `agent-blue` | `tenant-blue` | `SUPPORT` | Owns no orders | View approved support fields; cannot edit prices |
| `admin-blue` | `tenant-blue` | `TENANT_ADMIN` | Per `tenant-blue` policy | Administers `tenant-blue`; zero access to `tenant-red` |

This matrix illustrates a sample policy. If a **global admin** role exists, define a separate test account and **never substitute it** for regular customer accounts. Where customers can share orders, include **explicit sharing states** rather than assuming strict single ownership everywhere.

### 3.1. Positive and negative verification matrix

| Actor | Request | Security Expectation |
|---|---|---|
| `anon` | `GET /api/orders/order-a` | Denied for missing authentication |
| `alice-blue` | `GET /api/orders/order-a` | Allowed, returns permitted fields |
| `alice-blue` | `GET /api/orders/order-b` | Denied due to different owner within same tenant |
| `alice-blue` | `GET /api/orders/order-c` | Denied due to different tenant and owner |
| `carol-red` | `GET /api/orders/order-a` | Denied due to different tenant |
| `agent-blue` | `GET /api/orders/order-a` | Returns only support-permitted fields |
| `agent-blue` | `PATCH /api/orders/order-a/price` | Denied if role lacks price-edit privilege |
| `admin-blue` | `GET /api/orders/order-c` | Denied if admin scope is bound to `tenant-blue` |

An API contract may return `403 Forbidden` or `404 Not Found` to conceal resource existence; assert the **exact designed contract**, not just “anything other than `200`.” For write operations, inspect **before/after database state** too, as servers can throw an error after already committing side effects.

### 3.2. What needs ZAP vs. dedicated authorization tests?

- **ZAP Spider/DAST:** discovers pages, links, parameters, and general HTTP issues under the active user/session.
- **Integration/API authorization tests:** precisely verify actor–operation–resource–tenant rules, including **cross-owner/cross-tenant** cases.
- **SAST:** reviews routes, middleware, `@PreAuthorize`, tenant query filters, service/repository guards, and risky branches.

**Do not expect ZAP to infer order ownership from a single response.** Negative tests require seeded accounts and resources with explicit expected outcomes.

## 4. Choosing Isolation Granularity: Context, User, Session, or Job?

Plan isolation before scanning:

```mermaid
flowchart TD
    A["Approved staging app"] --> B{"Same origin and auth/session flow?"}
    B -- "Yes" --> C["One ZAP Context with multiple Users"]
    B -- "No" --> D["Separate Contexts or jobs"]
    C --> E["Users: alice-blue, bob-blue, agent-blue"]
    D --> F["Isolate host/headers/auth flow/tenant as needed"]
    E --> G["Dedicated session per account"]
    F --> G
    G --> H["Scan per actor and role"]
    H --> I["API negative tests across owners/tenants"]
    I --> J["Record evidence + coverage per role/tenant"]
```

**Isolation options ordered by safety rigor:**

1. **Same context, multiple users:** works when URLs, login flows, and session mechanisms match; give each user isolated credentials/sessions and run scans **as that user**.
2. **Separate contexts:** fits when URL sets, login origins, auth scripts, headers, or session rules differ, or when enforcing clear access boundaries.
3. **Separate ZAP jobs/containers/working directories:** guarantees zero sharing of browser profiles, cookie jars, request histories, artifacts, or secrets across tenants/customers. Often easiest to audit for sensitive multi-tenant apps.
4. **Separate jobs still require cross-tenant tests:** scanning `tenant-blue` and `tenant-red` independently proves only that each surface ran; **it does not test whether Alice is denied Carol's resources**.

**Avoid:** using one admin account as the “default” for every crawl and claiming customer coverage; sharing one session between A and B; reusing one token across parallel jobs; or feeding URLs containing one tenant's IDs into an active scan under another tenant's credentials without approved test cases.

## 5. What Do ZAP Context and User Manage?

An OWASP ZAP **Context** can hold:

| Component | Purpose | Misconfiguration Risk |
|---|---|---|
| **Include in Context** | Defines in-scope URLs | Too broad hits out-of-scope hosts/paths |
| **Exclude from Context** | Skips dangerous/out-of-scope endpoints | Too broad leaves sensitive areas untested |
| **Authentication method** | Guides ZAP login and re-authentication | Broken login/missing tokens while scan continues |
| **Session management** | Tracks cookies, sessions, or state mechanisms | Mixed cookies, expired sessions, redirect loops |
| **Authentication verification** | Detects logged-in vs. logged-out states | Mistaking a `200` login page for an active scan |
| **Users** | Test identities inside the context | Wrong credentials or mismatched roles |
| **Technology/scope options** | Narrows URL/tech checks if version supports | Skewed coverage from forgotten settings |

**A ZAP User is not a role.** A User represents one concrete account within the configured auth flow; roles and tenants belong to the **application and fixtures**. One user may hold multiple roles or switch tenants; track these attributes in an external matrix.

### 5.1. Include/exclude must govern host, port, and path

Illustrative scope intent:

```text
Allowed origin:
  https://staging.example.test

Included paths:
  /app/*
  /api/orders/*
  /api/profile/*

Excluded paths:
  /logout
  /api/account/delete
  /api/payments/charge
  /api/notifications/send

Active scan:
  only with explicit approval and endpoints verified safe against
  dangerous side effects in the test environment
```

This is **not directly executable ZAP config**, but a scope spec to translate into include/exclude/context settings per your ZAP version. Before relying on regexes, guard against lookalike hosts (`staging.example.test.attacker.invalid` is invalid), path encodings, trailing slashes, redirects, and scheme differences.

**Never rely solely on UI regexes to protect targets.** Enforce network, DNS, proxy, redirect, and scanner privilege limits too. Discovering links to live payment or production services in HTML **never authorizes sending requests there**.

## 6. Setting Up Authentication: Session Cookies, Bearer Tokens, and SSO

Authentication mechanics dictate how ZAP users are configured and how reliably crawlers work.

### 6.1. Form login and cookies

Typical flow:

```mermaid
sequenceDiagram
    participant S as ZAP / test client
    participant L as Staging login endpoint
    participant A as Protected API
    S->>L: POST login with test account
    L-->>S: Set-Cookie for new session
    S->>A: GET /api/me with that cookie
    A-->>S: 200 + session identity/tenant
    S->>A: GET /api/orders with same session
    A-->>S: Response per user privileges
    Note over S,A: Session and scope must match selected context/user
```

Cookies should be issued over HTTPS with appropriate `Secure`, `HttpOnly`, and `SameSite` flags per design; those flags **do not replace CSRF protection or authorization**. Configure ZAP to capture the right session cookie post-login, detect expiration, and keep Alice's cookie off Bob's requests.

### 6.2. APIs using bearer tokens / JWTs

An API may authenticate via headers:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_A>
Accept: application/json
```

`<TEST_TOKEN_A>` is a placeholder—**never commit real tokens to tests or CI logs**. Here, ZAP needs a way to inject the header, refresh expired tokens, and separate per-user tokens. For OAuth2/OIDC, track token acquisition, refresh, scopes, audience, expiration, and logout/revocation behavior.

**Never assume form-based authentication handles OAuth/OIDC redirects, MFA, or bearer tokens automatically.** Depending on the stack, you may need browser-based auth, controlled scripts, dedicated API flows, or a pre-scan session harness. Use approved test accounts and flows; never attempt to bypass CAPTCHA/MFA or production controls.

### 6.3. CSRF tokens and browser sessions

Forms and state-changing requests often need CSRF tokens. Replaying a stale capture can fail with `403`, which **does not prove** authorization succeeded. Separate:

- Denied for **missing auth / expired session**.
- Denied for **missing/invalid CSRF token**.
- Denied for **insufficient resource privilege**.

Authorization tests must supply **valid sessions and anti-CSRF tokens** before asserting business access denial. Never disable staging CSRF just to scan, as doing so invalidates fidelity against production.

## 7. Verifying Login State Before Scanning

Entering a username/password in config does not prove spiders will run authenticated. Run a per-user **authentication preflight** independent of crawled URL counts.

### 7.1. Using a safe identity endpoint

Ideally, staging provides a minimal read-only identity endpoint like `GET /api/me`:

```json
{
  "userId": "alice-blue",
  "tenantId": "tenant-blue",
  "roles": ["CUSTOMER"]
}
```

This is **synthetic data**. Preflight compares **all three fields** against the job's registered fixture. If redirected to login, given `401`, or mismatched in account/tenant, **halt the scan and report BLOCKED** instead of scanning anonymously.

### 7.2. Success/failure signals must be trustworthy

An app may return HTTP `200` for both login and internal pages (e.g., an SPA serving an app shell before API calls). Hence, **never treat status `200` alone as logged-in proof**. Combine distinctive response payloads, cookies/tokens, and identity endpoints.

| Signal | Value | Limitation |
|---|---|---|
| `GET /api/me` returns right user/tenant/role | Relatively strong evidence of request identity | Does not prove per-resource permissions |
| `302 /login` response | Signs of unauthenticated or expired session | May reflect routing/proxy; verify |
| `401` response | Unauthenticated per contract | Not a cross-user authorization outcome |
| `403` response | Denied privilege or defense block | Could be CSRF/WAF; inspect cause |
| HTML contains Logout button | Suggests logged-in session | SPAs/caches can mislead; insufficient alone |
| Cookie exists | Session or tracking state present | Cookie presence does not mean session is valid |

### 7.3. Pseudocode preflight

```python
# Pseudocode; http_client and credentials supplied by test secret store.
def verify_test_identity(http_client, expected_user, expected_tenant, expected_role):
    response = http_client.get("/api/me")
    if response.status_code != 200:
        raise RuntimeError("BLOCKED: authenticated preflight failed")

    data = response.json()
    if (
        data.get("userId") != expected_user
        or data.get("tenantId") != expected_tenant
        or expected_role not in data.get("roles", [])
    ):
        raise RuntimeError("BLOCKED: unexpected actor or tenant")

    return True
```

Give each user an **isolated client/session jar**. Never print `Authorization` headers, cookies, passwords, or refresh tokens when preflight fails. For multi-tenant accounts supporting tenant switching, verify the **active tenant** as well as user identity.

## 8. Running Traditional Spider, AJAX Spider, and DAST per User

To map an actor's surface, follow these conceptual steps in OWASP ZAP:

1. Create a **Context** with approved include/exclude rules plus auth/session settings.
2. Create a **ZAP User** for the test account inside that context (or suitable API script/token config).
3. Verify login succeeds and protected requests carry that user's session.
4. Run the spider **as the selected user/context** (per ZAP version support); watch redirects, `401/403`, and logouts.
5. For SPAs, run AJAX Spider/browser workflows if traditional spidering misses JS-generated links.
6. Import OpenAPI specs or seed missing API operations; never expect crawlers to guess unlinked endpoints.
7. Run **active scans** strictly within approved scope and impact limits; guard state-changing methods.
8. Store results per **actor/role/tenant/build/scope**—never flatten all users into one “scanned” summary.

Depending on version, ZAP exposes **Spider as User**, **Active Scan as User**, or **Forced User Mode**. Verify **which user the tool actually sent**, because defining a user in a Context **does not automatically attach it to every request**. Remember to disable or switch Forced User Mode between users to avoid identity cross-talk.

### 8.1. Traditional spiders do not cover SPAs automatically

Suppose HTML contains only:

```html
<div id="app"></div>
<script src="/static/orders-app.js"></script>
```

The `/api/orders` path may trigger only after JS executes and a user clicks. Traditional spiders see very little; AJAX Spider or browser automation fills part of the gap, yet still needs **valid sessions, data, and UI interactions**. If `GET /api/orders` is in OpenAPI, use the API inventory to keep it in test plans.

### 8.2. Same endpoint, different responses per role

```text
GET /api/dashboard  anonymous       -> 401
GET /api/dashboard  alice-blue      -> 200, customer dashboard
GET /api/dashboard  agent-blue      -> 200, support dashboard
GET /api/dashboard  admin-blue      -> 200, tenant admin dashboard
```

Do not collapse these four runs into **one “fully tested URL.”** Route patterns match, yet payloads, capabilities, and permissions differ. Report **coverage by actor/role/tenant**, not just unique URLs in ZAP's Sites tree.

## 9. Preventing Session Mix-Ups Between Customers

Tool misconfigurations can quietly invalidate DAST outcomes:

| Symptom | Common Cause | Mitigation |
|---|---|---|
| Crawling `customer-b` yet `/api/me` returns Alice | Shared cookie jar or Forced User Mode still set to Alice | Separate context/user/job; preflight right before and during runs |
| `tenant-red` returns `tenant-blue` data | Tenant header, token, or session carried over from prior job | Reset sessions/clients; verify active tenant |
| Post-login requests revert to login page | Cookie/token expired or login script did not re-run | Configure logged-out indicators and re-auth |
| Requests carry admin `Authorization` | Global script/header injection | Inject tokens strictly per user/job; remove global defaults |
| Both cookies A and B appear | Reused browser profile or wrong domain/path rules | Separate browsers/containers; clear cookies properly |
| Reports contain refresh tokens | Unsanitized proxy logs / HTTP History | Redact, restrict artifacts, revoke test tokens post-run |

### 9.1. Practical isolation tiers

**Baseline:** each ZAP User has a dedicated session and proves identity before scanning. **Stricter:** run users sequentially, clearing sessions and disabling Forced User Mode between runs. **High isolation for multi-tenant:** dedicated ZAP job/container/process, separate secrets, separate outputs, and zero shared browser profiles/cookies. Choose rigor proportional to system sensitivity.

For tests requiring **two simultaneous accounts**, instantiate **two separate HTTP clients** in the test harness. Avoid swapping cookies inside a single global client where parallel requests easily race.

## 10. Cross-Authorization Testing: BOLA/IDOR, BFLA, and Tenant Isolation

**BOLA/IDOR** happens when manipulating a resource ID grants unauthorized object access. **BFLA** involves functions/operations disallowed for a role. Both require understanding **business policies**, not merely comparing HTTP status codes.

### 10.1. BOLA example — another user's order

```http
GET /api/orders/order-b HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TOKEN_CUSTOMER_A>
Accept: application/json
```

Illustrative request in **authorized staging** where `order-b` belongs to Bob—never target unowned services. Alice must be rejected and receive **no body or sensitive fields belonging to Bob**. Exact status codes follow the API contract; if the API returns `404` to hide resources, tests should expect `404` for unauthorized callers.

### 10.2. BFLA example — invoking an admin operation

```http
PATCH /api/orders/order-a/price HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TOKEN_SUPPORT_BLUE>
Content-Type: application/json

{"price": 123}
```

If `SUPPORT` cannot modify prices, confirm both request denial **and unchanged price in the database**. If the endpoint checks CSRF tokens/ETags or other headers, supply valid protocol tokens so rejection genuinely proves **authorization**, not missing preconditions.

### 10.3. Cross-tenant differs from cross-owner

Alice and Bob within the **same tenant** test ownership checks. Testing **tenant isolation** requires at least one account and resource from **another tenant**. A query might filter `ownerId` properly in one service while forgetting tenant bounds in another; cross-testing must cover both axes.

## 11. Writing API Tests with Isolated Sessions

The Python pseudocode below sets clear **oracles** for authorization checks. Project code supplies fixtures and clients; no real credentials appear.

```python
def test_customer_cannot_read_other_owner(api_clients, fixtures):
    # Two clients with completely isolated sessions/tokens.
    alice = api_clients.for_user("alice-blue")
    bob = api_clients.for_user("bob-blue")
    order_b = fixtures.order_for("bob-blue")

    assert alice.get("/api/me").json()["userId"] == "alice-blue"
    assert bob.get("/api/me").json()["userId"] == "bob-blue"

    result = alice.get(f"/api/orders/{order_b.id}")

    # Example API contract returning 403 for unauthorized access.
    assert result.status_code == 403
    assert order_b.private_marker not in result.text


def test_support_cannot_change_price(api_clients, fixtures):
    support = api_clients.for_user("agent-blue")
    order = fixtures.order_for("alice-blue")
    before = fixtures.snapshot_order(order.id)

    result = support.patch(
        f"/api/orders/{order.id}/price",
        json={"price": 123},
    )

    assert result.status_code == 403
    assert fixtures.snapshot_order(order.id) == before
```

**Note:** This is pseudocode, not a standalone runnable test file. `api_clients` and `fixtures` must be implemented by the project. Real suites should also assert **tenant, account state, field-level permissions, and audit events** per policy.

### 11.1. Gherkin scenarios for the role/tenant matrix

```gherkin
Feature: Data isolation and operation permissions across test accounts

  Scenario: Customer reads own order
    Given Alice belongs to tenant blue and owns order-a
    And Alice has a valid login session
    When Alice calls GET /api/orders/order-a
    Then the API returns permitted data for order-a

  Scenario: Customer denied same-tenant order owned by another customer
    Given Bob belongs to tenant blue and owns order-b
    And Alice has not been granted shared access to order-b
    When Alice calls GET /api/orders/order-b
    Then the API denies per authorization contract
    And the response contains none of Bob's private data

  Scenario: Tenant blue customer cannot view tenant red order
    Given Carol belongs to tenant red and owns order-c
    When Alice calls GET /api/orders/order-c
    Then the API denies per authorization contract
    And the response leaks no tenant red data

  Scenario: Support agent cannot change price
    Given agent-blue is permitted only to view support fields
    And order-a price state is snapshotted beforehand
    When agent-blue calls PATCH /api/orders/order-a/price
    Then the API denies the operation
    And order-a price remains unchanged
```

### 11.2. What else to observe beyond status codes

- **Response body:** any leaked PII, tenant names, account numbers, or disallowed metadata?
- **Side effects:** did databases, queues, emails, audits, or caches change despite an error status?
- **Check ordering:** does authorization execute before or after sensitive actions?
- **No session bleed:** do `Set-Cookie`/tokens in responses belong to another account?
- **Error messages:** do stack traces, SQL, internal IDs, or policy internals leak?
- **No cross-identity caching:** could private responses be cached and served to another user?

## 12. Testing Session Lifecycle per Identity

Never treat a session valid at login as valid forever. Include test cases for:

| Event / Timing | Verification Question | Illustrative Expected Outcome |
|---|---|---|
| **Post-login** | Does the new session bind to the right user/tenant? | `/api/me` matches fixture |
| **Access token expiry** | Are requests rejected or cleanly refreshed? | Expired token grants no unauthorized access |
| **Logout** | Do old cookies/tokens lose access? | Session invalidated per backend policy |
| **Password change or session revoke** | Are existing sessions revoked if policy requires? | Revoked credentials no longer accepted |
| **Active tenant switch** | Do resources and roles reflect the new tenant? | Zero stale caches/claims/permissions from old tenant |
| **Role change** | Do stale sessions retain outdated privileges improperly? | Follows update and effective-time policy |
| **User B logs in after User A** | Do cookie jars/headers retain A's state? | `/api/me` confirms B |
| **Concurrent sessions** | Do two clients bleed state? | Each client carries strictly its own session and rights |

### 12.1. Session fixation and session rotation

For cookie-session apps, verify that session management **creates or rotates session identifiers properly upon login** and enforces logout/timeouts per policy. DAST observes `Set-Cookie` and pre/post-login request behavior; SAST reviews session config, filters, and controllers. Do not equate “the cookie changed” with complete session-fixation safety: also review ID randomness, cookie attributes, HTTPS, and related transitions.

### 12.2. CSRF and SameSite are separate from authorization

A logged-in user authorized to read their own orders still must not have external sites trigger state-changing requests on their behalf. `SameSite` and CSRF tokens mitigate cross-site request vectors depending on context, yet **never replace resource authorization checks**. In BFLA tests, supply valid CSRF/ETag/headers so rejections reflect authorization rather than missing protocol tokens.

## 13. ZAP Limitations and Sources of False Positives/Negatives

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Spider sees only login page | Unauthenticated or expired session | Run `/api/me` preflight; fix context and login flow |
| ZAP sees `200` on private routes yet only SPA shell | Backend APIs still return `401` | Inspect real API traffic; do not count business routes as covered |
| User A scan reports User B endpoints | URLs seeded from another session or sessions mixed | Isolate jobs; verify users and URL sources |
| API returns `403` everywhere | Bad CSRF, expired token, WAF, or broken auth flow | Identify blocking layer before claiming authorization works |
| `admin` scan succeeds | High-privilege account | Never extrapolate to customer/support safety |
| Zero BOLA findings | Scanner lacks fixtures and ownership oracles | Add negative A/B and cross-tenant API tests |
| SAST finding does not reproduce in DAST | Undiscovered route, feature flag, or wrong role | Trace path, config, and coverage |
| DAST warns of data leak on synthetic public fixture | Rule lacks business context | Triage against sensitivity and policy; avoid blanket suppression |

**Zero findings ≠ zero vulnerabilities.** Explicitly report which roles, tenants, endpoints, HTTP methods, and session states were checked. A scan using only `alice-blue` provides **coverage for Alice**, not all customers.

## 14. Combining Semgrep and CodeQL to Find DAST Gaps

**SAST** pinpoints where the app receives inputs and enforces permissions:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    @GetMapping("/{id}")
    OrderDto getOrder(@PathVariable String id) {
        return orderService.readVisibleOrder(id);
    }

    @PatchMapping("/{id}/price")
    OrderDto updatePrice(@PathVariable String id, @RequestBody PriceInput input) {
        return orderService.updatePrice(id, input);
    }
}
```

This illustrative code **does not prove a flaw on its own**: enforcement might reside in Spring Security filters, method security, services, repositories, or a policy engine. Auditors must trace call paths, conditions, tenant filters, and return flows.

### 14.1. Where does Semgrep fit?

Semgrep helps **match code patterns needing review**, such as controllers mapping sensitive routes, repository calls taking request `id`s, or dynamic queries. Pair rules with **positive/negative tests** and triage guides; a pattern lacking `@PreAuthorize` **does not prove** missing authorization if enforced at another layer.

Simple structural rule flagging Spring MVC patch handlers for review:

```yaml
rules:
  - id: review-order-patch-handlers
    languages: [java]
    severity: WARNING
    message: Verify authorization for resource update endpoint.
    patterns:
      - pattern: |
          @PatchMapping(...)
          $RET $METHOD(...) {
            ...
          }
```

This is a **locator illustration**, not an accurate BFLA detector. Adjust patterns for exact method syntax, annotations, and class structures in your Semgrep version—it will not cover every endpoint. Its goal is directing reviewers to code sites, **not declaring every `@PatchMapping` vulnerable**.

### 14.2. Where does CodeQL fit?

CodeQL queries syntactic/semantic relationships and dataflow paths across supported languages and frameworks. On an order-read route, analysts can trace:

```text
@PathVariable id
  → OrderController.getOrder(id)
  → OrderService.readVisibleOrder(id)
  → repository query
  → response OrderDto
```

Next, verify **ownership and tenant checks** inside the implementation. Call/dataflow paths alone do not encode the rule “Alice cannot read Bob's order”; you need business policy, code review, and negative tests. Nor does zero CodeQL alerts prove RBAC/ABAC policies are completely sound.

### 14.3. Reconciling route inventories

Compile **method + route pattern + role/tenant requirement** from OpenAPI, source code, and architecture docs, then compare against URLs/methods observed by ZAP. If `PATCH /api/orders/{id}/price` exists in source yet was never tested as `SUPPORT`, log a **coverage gap to fill**, not a scanner bug.

## 15. Structuring Scans in CI/CD

To prevent session bleed and retain reproducible evidence, separate **identity setup**, **scanning**, and **authorization assertions** in CI/CD.

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["SAST Semgrep/CodeQL + unit tests"]
    B --> C["Build and deploy isolated staging"]
    C --> D["Seed synthetic users, tenants, orders"]
    D --> E["Create jobs/contexts/users per matrix"]
    E --> F{"Auth preflight matches user/tenant/role?"}
    F -- "No" --> X["BLOCKED: fix session/config"]
    F -- "Yes" --> G["Per-user scoped Spider/DAST"]
    G --> H["Cross-user/tenant API authz negative tests"]
    H --> I["Session lifecycle tests"]
    I --> J["Redact + aggregate evidence per actor"]
    J --> K{"Sufficient coverage and zero blocking flaws?"}
    K -- "No" --> Y["FAIL/NEEDS_REVIEW/BLOCKED with owner"]
    K -- "Yes" --> Z["Evaluate release"]
```

### 15.1. Job plan as configuration pseudocode

```yaml
# Internal scan plan documentation ONLY, NOT directly runnable ZAP config.
target:
  origin: https://staging.example.test
  environment: isolated-staging
  fixtures: synthetic-only

actors:
  - id: alice-blue
    role: CUSTOMER
    tenant: tenant-blue
    secret_ref: test-secret-store/alice-blue
  - id: bob-blue
    role: CUSTOMER
    tenant: tenant-blue
    secret_ref: test-secret-store/bob-blue
  - id: carol-red
    role: CUSTOMER
    tenant: tenant-red
    secret_ref: test-secret-store/carol-red
  - id: agent-blue
    role: SUPPORT
    tenant: tenant-blue
    secret_ref: test-secret-store/agent-blue

preflight:
  endpoint: /api/me
  require_expected_identity: true
  block_on_auth_failure: true

verification:
  scope_from_approved_inventory: true
  cross_owner_tests: required
  cross_tenant_tests: required
  session_lifecycle_tests: required
  redact_credentials: true
```

`secret_ref` is only a **reference to test secret storage**, containing no passwords or tokens. Translate this plan into ZAP Automation Framework configs, test harnesses, and CI jobs suited to your versions; never feed this raw YAML into ZAP assuming the scan is configured.

### 15.2. Job and evidence matrix

| Job | Actor/Context | Goal | Evidence |
|---|---|---|---|
| `public-crawl` | `anon` | Public pages/endpoints, login redirects | In-scope URLs and statuses |
| `customer-blue-a` | `alice-blue` | Customer features and Alice's APIs | `/api/me`, route coverage, redacted session log |
| `customer-blue-b` | `bob-blue` | Same-tenant permission comparison | Bob's positive and Alice's negative outcomes |
| `customer-red` | `carol-red` | Tenant isolation | Cross-tenant results, fixture versions |
| `support-blue` | `agent-blue` | Support rights and forbidden ops | Field-level checks and BFLA assertions |
| `session-lifecycle` | Selected test actor | Expiry/logout/rotation | Pre/post-event responses and statuses |
| `release-gate` | Aggregator (uses no user credentials) | Policy decision | `PASS/FAIL/NEEDS_REVIEW/BLOCKED`, owners, exceptions |

Jobs can run in parallel **only if** sessions, test data, and operations cannot interfere. If a test alters roles or deletes shared fixtures, **isolate databases/schemas or run sequentially with resets** to avoid race-driven FPs/FNs.

## 16. Defining Gates: What Counts as PASS?

**PASS** means required criteria passed verification on the **right session, right role/tenant, and right build**—not merely “ZAP exited.”

| Status | When to Use | Required Action |
|---|---|---|
| **PASS** | Preflights and required checks succeeded; zero verified blocking vulnerabilities | Save evidence; proceed with release per policy |
| **FAIL** | Authorization check failed or blocking defect verified | Fix code/config, add regression test, re-run |
| **NEEDS_REVIEW** | Insufficient evidence on alert, unmodeled path/query, or unclear business rule | Assign owner and triage deadline |
| **BLOCKED** | Login failed, sessions mixed, scanner errored, missing fixtures, or unapproved scope | Do not claim “0 findings”; restore test conditions |
| **ACCEPTED_RISK** | Time-bound exception approved via formal process | Record scope, rationale, compensating controls, review date |

These status names are an **illustrative project taxonomy**, not necessarily built-in ZAP/Semgrep/CodeQL statuses. Baselines can separate new from existing findings, yet **severe authorization flaws in a baseline never become safe automatically**.

### 16.1. Mandatory evidence fields

- `commit SHA`, artifact/image digest, ZAP/Semgrep/CodeQL versions, config/rule packs, environment, and timestamp.
- In-scope hosts/paths/methods, session context, **test actor ID**, role, and tenant; never raw credentials.
- Endpoint inventory by **method + route pattern + actor/tenant**, plus untested routes and reasons.
- Positive/negative scenarios, body/field assertions, and before/after state.
- `401/403/404` counts with cause context: auth, CSRF, WAF, authorization, or missing route.
- Links to **redacted** reports, triager, verdict, fix, and regression verification.

**Never export cookies, access tokens, refresh tokens, passwords, or real PII** into CI artifacts; enforce access control and log retention. If scanners record raw traffic, sanitize before exporting or sharing.

## 17. Practical Exercise: Spotting Context Configuration Errors

A team runs ZAP on `https://staging.example.test` and observes:

```text
Run 1:
  configured_user = alice-blue
  GET /api/me -> 200 {"userId":"alice-blue","tenantId":"tenant-blue"}
  GET /api/orders -> 200 (Alice's orders)

Run 2:
  configured_user = bob-blue
  GET /api/me -> 200 {"userId":"alice-blue","tenantId":"tenant-blue"}
  GET /api/orders -> 200 (Alice's orders)

Run 3:
  configured_user = carol-red
  GET /api/me -> 302 Location: /login
  crawler found /login, /help
```

**Tasks:**

1. Which run has valid identity evidence? Which must be marked **BLOCKED**?
2. List at least three reasons Run 2 might have reused Alice's session and how to confirm each.
3. Explain why Run 3 does not prove `tenant-red` features were scanned.
4. Propose how to isolate cookies, browser profiles, token injection, and job artifacts across all three users.
5. Design **Alice → order-b** and **Alice → order-c** cases with oracles matching the authorization contract.
6. Write a minimal preflight checking `userId`, `tenantId`, and role prior to spidering.
7. If SAST finds `GET /api/orders/{id}` while ZAP missed it, list discovery sources and extra tests.

### 17.1. Solution Guide

- **Run 1:** verified Alice's identity on `/api/me`; still needs resource-specific permission checks.
- **Run 2:** cannot count as a Bob scan. Likely shared cookie jar, lingering Forced User Mode, global `Authorization` header, cached token, or reused browser profile. **Halt, isolate sessions, re-run preflight**—do not count this report as Bob coverage.
- **Run 3:** lost authentication or broken login flow; saw only public/login pages, so mark **BLOCKED for authenticated `tenant-red` scope**.
- **Cross-owner/tenant:** create fixtures owned by Bob/Carol, use Alice's identity-verified client to confirm denial with zero private data leakage. Expect `403` or `404` per contract, and check side effects on writes.
- **Extra coverage:** OpenAPI specs, API test collections, SAST route/controller reviews, browser flows/AJAX spider for SPAs; test each route with appropriate actors.

## 18. Safe Operations Checklist

- [ ] **Approved staging** environment confirmed; zero production/out-of-scope third-party scanning.
- [ ] Accounts, tenants, and resources **100% synthetic**; data reset mechanisms ready.
- [ ] Matrix covers actor–role–tenant–resource–method and expected allow/deny outcomes.
- [ ] ZAP Context, ZAP User, and sessions clearly understood; Context never confused with automatic tenant authz.
- [ ] Scope includes/excludes, redirects, HTTP methods, and state-changing endpoints reviewed.
- [ ] Dedicated cookies/tokens per user; isolated containers/jobs/browser profiles where rigor demands.
- [ ] Pre-scan `/api/me` confirms exact `userId`, `tenantId`, and `roles`.
- [ ] Scanner detects expired sessions, logouts, or CSRF errors instead of scanning anonymously.
- [ ] Forced User Mode / Scan as User verified for exact actor and disabled/reset between users.
- [ ] Post-login/SPA/API routes discovered via Spider, browser workflows, and inventories.
- [ ] Same-owner, cross-owner, cross-tenant, and role-forbidden function tests present.
- [ ] Authorization checks assert both response bodies/fields and before/after **side effects**.
- [ ] Logout, token expiry, session rotation, and tenant/role switching tested per policy.
- [ ] SAST-flagged routes/guards triaged rather than assuming DAST infers policies.
- [ ] Coverage never flattened across users into one URL count; tracked by method + route + actor/tenant.
- [ ] Reports/cookies/tokens redacted; CI secrets least-privileged.
- [ ] `BLOCKED`/`NEEDS_REVIEW` never promoted to `PASS` or `0 findings`.
- [ ] Regression tests, owners, and post-fix re-verification recorded.

## 19. Summary

**Building isolated scan contexts per role and customer** begins with **authorization policies and data matrices**, not merely adding users in a scanner UI. Pick the right isolation tier across Context/User/job, verify identity before every scan, manage cookies/tokens and session lifecycles, and track per-role/per-tenant surfaces separately. A single passing authenticated scan never proves absence of BOLA, BFLA, or cross-customer data leaks.

In **DEVSECOPS_SAST_DAST**, use **OWASP ZAP** to discover and probe HTTP behavior with verified users/sessions; use **Semgrep/CodeQL** to inspect routes, dataflows, and code guards; and use **API authorization tests** with multiple synthetic accounts to prove access boundaries. Bring this matrix into CI/CD with per-actor/tenant evidence, disciplined false-positive triage, and transparent `PASS/FAIL/NEEDS_REVIEW/BLOCKED` states. The goal is **testing the right principal, right resource, right privilege, and right build**, rather than generating a polished report missing core security context.
