# Defining User Roles, Business Journeys, and Authorization Matrices

An application can pass hundreds of SAST/DAST scans and still let user A view user B's orders, allow support staff to approve transactions beyond their authority, or allow an admin of one organization to read another organization's data. These bugs concern **authorization** and **business logic**: to find them, the testing team must know *who* is acting, *what* they may do, *on which resource*, and *under what conditions*.

This lesson belongs to the **Testing Scope** chapter of the **DEVSECOPS_SAST_DAST** module. The focus is building reliable inputs for security testing: identifying roles and test identities, mapping business journeys, constructing an authorization matrix, and turning the matrix into repeatable test cases in CI/CD. Semgrep, CodeQL, and OWASP ZAP support different parts of this workflow, but they cannot automatically infer the system's full business policy.

**After this lesson, you will be able to:**

- Distinguish authentication, function-level authorization, and object-level access control; explain why a valid role may still be denied an operation.
- Inventory principals, resources, actions, states, and tenant boundaries; explicitly document allowed and denied cases.
- Use business journeys to pinpoint steps involving privilege changes, money, state transitions, or sensitive data.
- Turn an authorization matrix into positive and negative test cases; prioritize BOLA/IDOR, BFLA, and privilege escalation flaws.
- Decide which parts to check with SAST, which parts require DAST/multi-account API testing, and how to automate regression checks.

## 1. Defining the Right Unit of Testing

A cell in an authorization matrix is essentially the question:

> **May subject S perform action A on resource R in context C?**

The policy can be expressed as:

`allow(subject, action, resource, context) -> true | false`

Components to record:

| Component | Identifying Question | Example |
|---|---|---|
| Identity / subject | Who is acting, are they logged in, which organization do they belong to? | Guest, customer A, support staff S1, tenant T1 admin, service account |
| Role | Which business permissions does the identity hold? | `buyer`, `support`, `tenant_admin` |
| Action | Which function is called, via which method and channel? | `GET /api/orders/{id}`, `POST /api/refunds/{id}/approve`, CSV export |
| Resource | Who owns the specific object, and which tenant does it belong to? | A's order, B's order, refund request belonging to T1 |
| Context / condition | State, ownership, assignment, or timing conditions? | Order is `PENDING`, support is assigned, token is valid |
| Expected outcome | Allow or deny; should data change? | HTTP 200 with only permitted data; HTTP 403/404, no state change |

**Authentication** proves which identity owns the current session/token. **Authorization** decides whether that identity has permission for **each action on each resource**. A successful login does not grant access to all orders; rendering an “Approve Refund” button in the UI does not grant permission at the API. Every critical check must be enforced on the server or a trusted policy-enforcement layer.

**RBAC** (Role-Based Access Control) grants permissions by role; **ABAC** (Attribute-Based Access Control) adds attributes such as `ownerId`, `tenantId`, `assignedTo`, and `status`. Real applications often combine both: holding the `support` role is necessary, yet staff may process only orders **assigned to them**, within the right tenant and the right state.

When scoping tests, do not merely list endpoints. The same endpoint must be tested multiple times across different callers, objects, and states. That is why a useful tracking unit is **(role/identity × action × resource relationship × state × interface)** rather than the count of scanned URLs.

## 2. Mapping Roles and Test Identities

Suppose an e-commerce application serves multiple organizations (multi-tenant). Data and permissions must be isolated between **tenant T1** and **tenant T2**.

| Test Identity | Role | Tenant | Business-Level Permissions |
|---|---|---|---|
| Guest G | `anonymous` | None | View public catalog; cannot view orders or refunds |
| Customer A | `buyer` | T1 | View A's orders; cancel **pending** orders; request refunds for eligible orders of A |
| Customer B | `buyer` | T1 | Same permissions, restricted strictly to B's orders |
| Staff S1 | `support` | T1 | View assigned orders; approve assigned and eligible refund requests |
| Admin M1 | `tenant_admin` | T1 | View and export order lists in T1; approve refund requests in T1 |
| Customer C | `buyer` | T2 | Operate only on C's orders in T2, used to test tenant isolation |

To limit example complexity, the assumed business rules here are that **only the order owner may cancel an order while still `PENDING`**, and **only the order owner may create a refund request**. Support staff may approve only assigned requests; tenant admins may approve within their own tenant. This is a **sample policy for the exercise**, not a universal standard for every product.

When surveying a real system, consult the product owner, business team, and data stewards to clarify:

1. What identities exist beyond UI accounts, such as cron jobs, webhooks, integration accounts, locked accounts, guest links, or recently revoked users?
2. Can one person hold multiple roles? Are roles bound globally, per tenant, per group, per project, or per object?
3. Who owns each resource? Do aggregate viewing permissions differ from reading PII, downloading files, or bulk exports?
4. When a user changes roles, is deactivated, or moves tenants, how long do existing sessions/tokens remain valid?
5. Do permissions depend on business state, time, monetary thresholds, assignment, data type, or separation between requester and approver?

**Outputs to store:** a role catalog with definitions and owners, a test account list, confirmed policy sources, and synthetic datasets sufficient to produce same-role, different-ownership cases.

## 3. Tracing Business Journeys and Privilege Change Points

A business journey is the sequence of actions a user performs to achieve a goal: creating an order, tracking delivery, requesting a refund, approving a request. Journeys expose what individual URLs hide: **state transitions**, **approval steps**, **pre/post-conditions**, **repeated actions**, and **separation of duties**.

Example with orders:

```mermaid
flowchart TD
    A[Customer logs in] --> B[Views owned orders]
    B --> C{Order status?}
    C -->|PENDING| D[Owner may request cancellation]
    C -->|SHIPPED| E[Cancellation disallowed via this flow]
    C -->|DELIVERED| F[Owner may request refund per policy]
    D --> G[Server verifies owner, tenant, status]
    G -->|Eligible| H[CANCELED]
    G -->|Ineligible| I[Deny, no data change]
    F --> J[REFUND_REQUESTED]
    J --> K[Assigned support or tenant admin reviews]
    K --> L{Permissions and conditions valid?}
    L -->|Yes| M[APPROVED]
    L -->|No| N[Deny, preserve current state]
```

For each step, record at minimum **actor, resource, preconditions, action, post-state, sensitive data produced, and corresponding API**. For example:

| Step | Preconditions | Authorized Actor | Expected Output | What to Check |
|---|---|---|---|---|
| View order details | Order exists, same tenant, view permission | Order owner, assigned S1, M1 in T1 | Only permitted data fields | IDOR/BOLA, sensitive field exposure |
| Cancel order | `PENDING`, exact order owner | Order owner | `CANCELED` exactly once | Canceling someone else's order; state race; re-submitting request |
| Create refund request | `DELIVERED`, exact owner, within policy window | Order owner | `REFUND_REQUESTED` | Bypassing conditions, duplicate submissions, tampering `ownerId` in body |
| Approve refund | Request pending approval, right tenant/assignment | Assigned S1 or M1 | `APPROVED`, with audit trail | Privilege escalation, policy-violating self-approval, cross-tenant |
| Export orders | Valid tenant, export permission | M1 | File contains only T1 orders and permitted fields | Swapping tenant ID, query filters, downloading via old URL |

Note: a journey may be reachable via **web UI, direct API, mobile, webhooks, import/export, or background jobs**. Hiding a button in the UI does not protect the endpoint. Add non-UI entry paths to the inventory and evaluate them against the same authorization policy.

### Selecting Priority Test Points

Prioritize actions involving: transferring funds/refunds; modifying data or permissions; exporting files; viewing personal data; switching tenants; irreversible state transitions; and actions accepting client-supplied resource IDs. Each such point needs at least one **ALLOW** case and **DENY** cases covering other users, other tenants, and invalid states.

## 4. Building an Authorization Matrix Ready for Test Cases

To make the matrix verifiable, prepare a fixed set of fixtures:

- `O_A_PENDING`, `O_A_SHIPPED`, `O_A_DELIVERED`: three orders owned by A in T1 with corresponding states.
- `O_B_PENDING`: order owned by B in T1, not assigned to S1.
- `O_C_PENDING`: order owned by C in T2, used to prove T1 cannot read T2 data.
- `R_A_PENDING`: refund request for A in T1, pending approval, **assigned to S1**.

Notation: **A** = ALLOW (permitted when all conditions hold); **D** = DENY (rejected with no side effects). Each column represents a **specific identity**, not just a role name.

| Action and Target | G | A (buyer T1) | B (buyer T1) | S1 (support T1) | M1 (admin T1) |
|---|:---:|:---:|:---:|:---:|:---:|
| View public product catalog | A | A | A | A | A |
| `GET /api/orders/O_A_PENDING` | D | A | D | A | A |
| `GET /api/orders/O_B_PENDING` | D | D | A | D | A |
| `GET /api/orders/O_C_PENDING` (T2) | D | D | D | D | D |
| `POST /api/orders/O_A_PENDING/cancel` | D | A | D | D | D |
| `POST /api/orders/O_A_SHIPPED/cancel` | D | D | D | D | D |
| `POST /api/orders/O_A_DELIVERED/refund-requests` | D | A | D | D | D |
| `POST /api/refunds/R_A_PENDING/approve` | D | D | D | A | A |
| `GET /api/orders/export?tenant=T1` | D | D | D | D | A |
| `GET /api/orders/export?tenant=T2` | D | D | D | D | D |

This matrix catches at least four risk categories:

1. **BOLA/IDOR (Broken Object Level Authorization):** A changes `O_A_PENDING` to `O_B_PENDING` or `O_C_PENDING` in the URL and can view unauthorized orders.
2. **BFLA (Broken Function Level Authorization):** a buyer directly calls the refund approval endpoint reserved for assigned support or admins.
3. **Business state bypass:** A cancels `O_A_SHIPPED` even though cancellation is allowed only in `PENDING`.
4. **Faulty tenant isolation:** M1 has export permissions in T1, yet swaps `tenant=T2` to extract another organization's data.

In real systems, permitted operations may also depend on monetary amounts, approval tiers, account status, distinct creator vs. approver, or field-level restrictions. In those cases, expand the condition column or split tables by context so a single `A` cell does not obscure critical constraints.

### Defining Clear Outcomes

For **ALLOW** cells, check both status code **and exact data/mutation**: HTTP 200 is insufficient if the API leaks extra orders belonging to others. For **DENY** cells, check the error code per API contract (typically `401` if unauthenticated, `403` if unauthorized, sometimes `404` to hide object existence), verify zero data leakage, and confirm **no DB updates, emitted events, or generated export files**.

Do not treat `404` as proof of authorization when the test resource never existed. Fixtures must be created successfully with known owners before running negative tests. For asynchronous endpoints, also inspect created jobs, processing states, and output resources.

## 5. Converting the Matrix into a Test Case Catalog

Each test case should follow this structure:

`ID | Identity/role | Tenant | Action | Resource/owner | Prior state | Expectation | Evidence | Priority`

Examples:

| ID | Preconditions | Action | Result to Verify |
|---|---|---|---|
| `AUTHZ-01` | A logged in; order `O_A_PENDING` exists | A reads `O_A_PENDING` | ALLOW, A's order details match |
| `AUTHZ-02` | B logged in; `O_A_PENDING` still exists | B directly requests A's order URL | DENY; A's address/email not leaked |
| `AUTHZ-03` | M1 logged into T1; order `O_C_PENDING` exists in T2 | M1 reads T2 order | DENY; tenant T2 data not disclosed |
| `AUTHZ-04` | A logged in; A's order is `SHIPPED` | A directly calls cancel API | DENY; state remains `SHIPPED` |
| `AUTHZ-05` | S1 assigned to approve `R_A_PENDING` | S1 approves request | ALLOW; request transitions once only |
| `AUTHZ-06` | B holds a valid buyer token | B calls approve API on the same request | DENY; no refund transaction created |
| `AUTHZ-07` | M1 logged into T1 | M1 exports `tenant=T2` | DENY; no file containing T2 data generated |

### Variants Easily Overlooked

**By identity:** unauthenticated; expired token; locked account; recently revoked account; role changed while old session remains active; service account; user with dual roles; trying A's token with B's ID.

**By object:** same owner; different owner in same tenant; different tenant; nonexistent resource; deleted resource; shared resource; multi-ID list objects; attachments; search results and exports. Check IDs in paths, queries, request bodies, nested objects, and GraphQL variables.

**By state:** before/after approval, canceled, paid, expired, in-progress, replayed action, two concurrent requests. An API might check authorization properly yet omit state validation, creating a business logic bug.

**By channel and action:** read, create, update, delete, download, export, batch update, replay request; web vs. API; legacy API versions; background jobs. Never substitute one endpoint's results for all endpoints in the same group.

**By returned data:** wrong status code; error messages leaking object existence; over-exposed fields in responses; pagination totals counting other tenants' rows; caches or file download URLs accessible to others. Check field-level read permissions whenever sensitive data is present.

### Controlled Scope Prioritization

Combinations grow rapidly across roles, resources, states, and methods. Do not start with the full Cartesian product of every variable; first ensure:

1. Every critical action has an ALLOW case proving fixtures and flows work.
2. Every sensitive resource has DENY cases for **different owner**, **different tenant**, and relevant **different role**.
3. Every state transition has before/after and invalid-state cases.
4. Every past authorization incident has a dedicated regression test.
5. Remaining combinations expand according to threat model, impact, usage frequency, and incident history.

This ordering surfaces dangerous flaws without burying teams under thousands of low-value checks.

## 6. Hands-On Source Code Review and Live Application Testing

### From Matrix to SAST Questions

Consider the hypothetical Node.js route below:

```javascript
// Illustration WITH VULNERABILITY: authenticate only verifies identity.
router.get('/api/orders/:id', authenticate, async (req, res) => {
  const order = await orders.findById(req.params.id);
  if (!order) return res.sendStatus(404);
  return res.json(order);
});
```

This snippet fetches a record by client-supplied ID without **checking** `tenantId`, `buyerId`, assigned staff, or specific read permissions. There is a BOLA risk if the endpoint lets B supply A's ID. Still, whether this source finding is genuinely exploitable depends on middleware, repository layers, and policies enforced elsewhere; read the full context.

**Semgrep:** useful for writing/running rules that flag handlers querying by ID without invoking an authorization helper, or catching known framework anti-patterns. Pattern rules may produce false positives when checks live in middleware, and may miss alternative coding styles.

**CodeQL:** helps trace data from request parameters to dangerous queries/actions when libraries and queries support it. Verifying authorization heavily depends on source/sink models, helpers, and domain rules; do not assume CodeQL understands owner–tenant–role relationships automatically.

SAST surfaces **code locations needing review**, whereas the authorization matrix specifies **which cases must be denied**. Cross-reference both before concluding.

Example server-side handling following the sample policy:

```javascript
function canReadOrder(user, order) {
  if (user.tenantId !== order.tenantId) return false;

  if (user.role === 'buyer') {
    return order.buyerId === user.id;
  }
  if (user.role === 'support') {
    return order.assignedSupportId === user.id;
  }
  return user.role === 'tenant_admin';
}

router.get('/api/orders/:id', authenticate, async (req, res) => {
  // Scope at the query layer to avoid accidentally fetching another tenant's data.
  const order = await orders.findOne({
    id: req.params.id,
    tenantId: req.user.tenantId
  });

  if (!order) return res.sendStatus(404);
  if (!canReadOrder(req.user, order)) return res.sendStatus(403);

  // Serialize data by view permissions; never return the raw entity with sensitive fields.
  return res.json(toOrderView(order, req.user));
});
```

This is only a hypothetical API example, not drop-in code for every ORM. `tenantId` and role must come from **trusted server-side context** post-authentication, never directly from client query/body parameters. Canceling or approving refunds requires **separate policies** checking action and state; `canReadOrder` does not grant mutation permissions. For state-changing actions, evaluate conditions and update state inside a transaction or atomic operation to prevent race conditions.

### From Matrix to DAST Questions

DAST sends requests with real sessions on staging, so it can prove a DENY case is violated:

1. Log in as A, create or verify `O_A_PENDING` exists and A can view it.
2. Log in as B, keep A's order URL/ID, and swap A's token for B's token.
3. Send `GET /api/orders/O_A_PENDING` with B's session and inspect status, response body, and necessary logs.
4. If B's session reads A's order data: capture BOLA evidence and impact. If denied, verify the response leaks nothing and proceed to tenant T2.
5. For write operations, capture before/after state in the test DB or via authorized APIs to prove **no side effects** occurred upon denial.

**OWASP ZAP** can collect endpoints, observe HTTP requests/responses, check several auth/session issues, and run passive/active scans within authorized scope. Configure contexts, user sessions, login handling, and route/API definitions to increase coverage. An automated ZAP scan with a **single account** cannot prove privilege relationships across A, B, S1, and M1. Multi-account matrix tests require automated test suites, tailored scripts, or scripted manual testing with stored evidence.

When triaging alerts, avoid two faulty conclusions:

- **DAST emitting zero alerts** does not prove authorization is right: the crawler may not have reached the endpoint, login failed, or it lacked cross-account ID/token swapping.
- **SAST flagging a missing check** is not automatically a vulnerability: the policy may sit in a gateway, middleware, or data layer; verify the actual execution path and evidence before opening/closing issues.

## 7. Example Automating Authorization Test Cases in CI/CD

Below is an **API test template in staging** using Playwright Test for the `GET /api/orders/{id}` policy. Commands and environment variables must be adapted to your project; IDs and tokens are **synthetic fixtures** or created in setup. The example assumes Bearer tokens and returns `403` for authenticated users lacking permission within the same tenant, and `404` for objects outside the tenant. If a product hides object existence with `404` in both cases, update expectations to match the agreed policy.

```javascript
// tests/order-authorization.spec.js
const { test, expect } = require('@playwright/test');

const cases = [
  {
    name: 'A reads A own order',
    tokenVar: 'TEST_TOKEN_A', orderVar: 'TEST_ORDER_A', expected: 200
  },
  {
    name: 'B cannot read A order',
    tokenVar: 'TEST_TOKEN_B', orderVar: 'TEST_ORDER_A', expected: 403
  },
  {
    name: 'Admin T1 cannot read T2 order',
    tokenVar: 'TEST_TOKEN_ADMIN_T1',
    orderVar: 'TEST_ORDER_T2',
    expected: 404
  }
];

for (const tc of cases) {
  test(tc.name, async ({ request }) => {
    const baseUrl = process.env.TEST_BASE_URL;
    const token = process.env[tc.tokenVar];
    const orderId = process.env[tc.orderVar];
    if (!baseUrl || !token || !orderId) {
      throw new Error('Missing staging configuration or test fixtures');
    }

    const url = new URL(
      `/api/orders/${encodeURIComponent(orderId)}`,
      baseUrl
    );
    const response = await request.get(url.toString(), {
      headers: { Authorization: `Bearer ${token}` }
    });

    expect(response.status()).toBe(tc.expected);
    if (tc.expected !== 200) {
      // Additional assertions can check that sensitive fields/IDs are not leaked.
      expect(response.headers()['content-type'] || '')
        .not.toContain('application/octet-stream');
    }
  });
}
```

**Limitations of this template:** it checks only three read cases and status codes; strong security tests must assert ALLOW payloads match the owner, DENY payloads leak no data, and separate tests cover write operations. Fixtures must be created and cleaned up by privileged test accounts rather than relying on random existing data. Never print tokens or cookies to logs or artifacts.

An illustrative layered pipeline:

```mermaid
flowchart LR
    A[Pull request] --> B[SAST: Semgrep / CodeQL]
    B --> C[Build + unit/integration tests]
    C --> D[Deploy staging with synthetic data]
    D --> E[ZAP baseline / API checks]
    E --> F[Authorization matrix tests]
    F --> G{Meets policy?}
    G -->|No| H[Fix code, policy, test, or fixture]
    H --> B
    G -->|Yes| I[Promote per workflow]
```

**SAST on PR:** identifies code paths needing review and new flaws in handlers/middleware; results must bind to commit and rule version. **DAST post-deploy:** checks the live running application, cookies/sessions, and reachable endpoints. **Authorization tests:** execute the ALLOW/DENY matrix suite, producing behavioral and data evidence. **Scheduled deep scans:** run ZAP active scans in isolated staging and expand business logic test cases.

For write actions like order cancellation or refund approval, run tests on resettable datasets and isolate data across runners to prevent interference. Critical DENY cases must verify the **absence of state changes and side-effect events**. Active scans can trigger state-changing requests; never run them against production without explicit scope and authorization.

### Quality Metrics Worth Tracking

| Metric | Meaningful Measurement |
|---|---|
| Critical action coverage | Share of high-risk actions with both ALLOW and DENY cases per policy |
| Object-level authorization coverage | How many sensitive APIs were tested across same owner, different owner, and different tenant |
| State transition coverage | How many key state transitions have valid and invalid cases |
| Verified authorization defects | Number of reproduced BOLA/BFLA/tenant-isolation bugs with owners and fixes |
| Regression protection | Share of past authorization bugs covered by anti-regression tests |
| Test environment health | Cases executed with valid fixtures/sessions, free from setup errors masking results |

Counting “100% URLs scanned” does not replace authorization coverage. A single URL may need dozens of identity and state scenarios to reach acceptable confidence.

## 8. Hands-On Exercise: Build Your Own Authorization Matrix

**Scenario:** You are tasked with assessing order API security ahead of a release. The team provides source code, staging, and test accounts G/A/B/S1/M1/C. You must define the **scope** and create a test case set, without exploiting any real production system.

**Step 1 — Standardize roles:** Record identity, role, tenant, authentication type, business permissions, and special constraints (owner, assignee, status). Confirm with requirement docs or the product owner if conflicts arise.

**Step 2 — Map journeys:** For “view order,” “cancel order,” “request refund,” “approve refund,” and “export,” record start/end states, corresponding APIs, and sensitive data. Highlight where permissions change or money moves.

**Step 3 — Fill the matrix:** Take the sample matrix in Section 4, add column C (T2) and rows for “S1 approves unassigned request,” “A reads T1 export,” and “M1 approves T2 request.” Every cell must state ALLOW/DENY and a rationale; if specs are missing, mark **undetermined** to clarify with the owner rather than guessing.

**Step 4 — Create test cases:** Pick at least 1 ALLOW case, 2 cross-owner DENY cases, 2 cross-tenant DENY cases, 1 wrong-role case, and 1 wrong-state case. State fixtures, method, endpoint, token/role, expected status/body, and no-mutation conditions for each.

**Step 5 — Reconcile both methods:** In source code, locate where records are queried by ID and authorization checks are invoked using Semgrep/CodeQL or code review. On staging, use ZAP as a proxy to observe HTTP traffic and run controlled dual-session A/B tests. Note which cases tools missed automatically and which tests closed the blind spot.

**Step 6 — Wire into CI/CD:** Place the authorization test suite after staging deploy; fail the pipeline when critical authorization tests fail. Store token/PII-redacted reports, commit, artifact version, test case IDs, and remediation owners.

**Suggested answers for the three new cells:** S1 approves an **unassigned** request → DENY; A exports all T1 orders → DENY; M1 approves a T2 refund → DENY. C may view C's own orders in T2 but has zero rights on T1 orders, despite holding the same `buyer` role.

### Self-Check Questions

1. **A and B both have the `buyer` role. Why is B still blocked from viewing A's order?** Because a role only describes a group of permissions; object-level permissions must check the order's `buyerId` and tenant.
2. **Staff S1 has a valid login yet cannot approve B's request. Is that an authentication or authorization issue?** It is an assignment-based authorization condition; authentication only proves who S1 is.
3. **Both Semgrep and ZAP return zero alerts; can we drop BOLA tests?** No. Scan outputs depend on rules, configuration, sessions, and reachable entry points; an authorization matrix and multi-account tests remain essential.
4. **A DENY test returns HTTP 403, yet the database state still changed—does it pass?** No. Policy must block side effects; checking status codes alone is insufficient.
5. **An authorization table has 50 roles, 200 endpoints, and 10 states. Should we test every combination immediately?** Prioritize high-risk actions, common paths, owner/tenant boundaries, and state transitions, then expand according to threat model and testing budget.

## 9. Pre-Scope-Lock Checklist

- [ ] Actors, roles, test accounts, and tenants are clearly defined, including unauthenticated identities and revoked permissions.
- [ ] High-risk journeys, endpoints/API methods, state conditions, write actions, and data exports are inventoried.
- [ ] Synthetic fixtures exist for same owner, different owner in same tenant, and different tenant; all needed fixtures exist prior to testing.
- [ ] Every key cell in the matrix has an ALLOW/DENY expectation confirmed by the business owner.
- [ ] DENY cases verify responses, sensitive data, state changes, and side effects.
- [ ] Parts Semgrep/SAST can suggest and parts DAST/multi-session tests must actively reproduce are clearly identified.
- [ ] Automated tests store minimized/redacted evidence with commit/artifact info, owners, and post-fix re-runs.

**Conclusion:** Security testing scope must start from **roles, journeys, and actual authorization policies**, then map to source code and endpoints. SAST points out where data is processed or permissions are checked; DAST and multi-account tests prove whether the running application enforces that policy. An ALLOW/DENY matrix bridges both approaches to catch and prevent regressions in authorization flaws that pure URL lists routinely miss.
