# Testing Horizontal Authorization with Two Test Accounts

An ordering application lets customers view order details via `GET /api/orders/{id}`. Alice and Bob both have the `customer` role and are both logged in, yet each owns different orders. Alice can view her own `ORDER-A`; Bob attempts to access **the same object** using Bob's session. If Bob receives Alice's order data merely by knowing the ID, the system may suffer from a **horizontal authorization failure**, commonly discussed under the names **Broken Object Level Authorization – BOLA** or **Insecure Direct Object Reference – IDOR**.

The difficulty of this test is not just swapping an ID. A `403` response could happen because Bob is **not logged in**, a `404` could happen because the data **has not been seeded**, and a `200` could be the **HTML of the login page** after a redirect. Without designing two accounts, control data, and test conditions, a "blocked" result is easily mistaken for proper protection. This hands-on exercise guides how to verify **the right person, right object, right role, right application build, and right expected outcome**.

This lesson is part of the **Hands-On Exercises** chapter of the **DEVSECOPS_SAST_DAST** module, where learners distinguish **SAST from DAST**, verify vulnerabilities using **Semgrep, CodeQL, and OWASP ZAP**, and integrate evidence-backed checks into **CI/CD**. The core is a reproducible horizontal authorization lab; tools are instruments for collecting/analyzing evidence, not machines that automatically declare an API secure.

> **Safety rules:** only use **two authorized test accounts**, synthetic data, and a lab/staging application managed by the team. Do not take someone else's real order IDs, cookies, tokens, or profiles to test; do not actively scan production or out-of-scope hosts; do not issue update/delete requests outside fixtures and the cleanup plan. Endpoint examples, credentials, and order names in this lesson are for the lab only, not real accounts or services.

## 1. Learning Objectives and Completion Criteria

After this lesson, learners can:

1. Distinguish **authentication**, **authorization**, **horizontal**, and **vertical access control**; recognize that an object-level flaw (BOLA/IDOR) differs from missing login in general.
2. Build a two-account Alice/Bob matrix with **the same role, same tenant**, and **different ownership**, where each account has at least one object it owns.
3. Design **positive controls** ensuring both Alice and Bob actually authenticate and can read their own data before testing unauthorized objects.
4. Test **reads**, **lists**, and—depending on scope—**updates on synthetic data**, recording expected/actual status, schema, exposed data, and side effects.
5. Distinguish a **DENIED_BY_AUTHZ** outcome from `401` due to a missing session, `404` due to missing fixture, `302→200` login redirect, and `5xx` due to environment failure.
6. Use cURL/an HTTP client and an automated test with assertions to reproduce the same scenario without storing real secrets in the repository.
7. Observe requests/responses in **ZAP or Burp Proxy**; do not confuse HTTP History/Sites map entries with a successful authorization test.
8. Use **Semgrep/CodeQL** to read the code path/controller/service/repository and inspect server-side ownership guards without treating a heuristic rule as the final verdict.
9. Record a finding with minimum evidence, assess confidence, and distinguish FP, FN, invalid test, and coverage gap.
10. Integrate the test into CI/CD with the right deployment digest, fixture seed, auth canaries, scope, timeout, cleanup, and a quality gate that **never turns NOT_TESTED into PASS**.

**Lab completion condition:** someone with equivalent privileges can rerun the four core requests — Alice reads A, Bob reads B, Alice cannot read B, Bob cannot read A — and explain why the outcome reflects **ownership enforcement** rather than a failed login, nonexistent object, or testing the wrong build.

## 2. Background Knowledge: Authentication Differs from Horizontal Authorization

### 2.1. Authentication answers "Who are you?"

After login, the server identifies the *principal* via a verified session/cookie or token. In the lab:

```text
Alice: principal=alice, role=customer, tenant=lab-tenant
Bob:   principal=bob,   role=customer, tenant=lab-tenant
```

A browser sending `Authorization: Bearer ...` **does not by itself prove** that the token is still valid, has the right audience, right role, or belongs to the expected user. Checking `/api/me` or an equivalent canary must confirm **subject + role + tenant** via the right JSON/schema response.

### 2.2. Authorization answers "What may you do with this object?"

Alice and Bob both have access to the `GET /api/orders/{id}` function for **their own orders**. The final decision still depends on **the object**:

```text
allow(user, operation, object)
    = authenticated(user)
      AND permitted_role(user, operation)
      AND object.tenant == user.tenant
      AND object.owner_id == user.id
```

This is an **illustrative** policy for personal orders. A real application may use shared ownership, delegation, or support staff; testing requires reading the business contract and approved exceptions rather than applying one ownership formula to every API.

### 2.3. Horizontal and vertical authorization

| Category | Question | Example |
| --- | --- | --- |
| Authentication | Does the request carry a valid identity? | Guest calls a protected API |
| **Horizontal authorization** | May two users with the **same role** access each other's private resources? | Customer Bob reads customer Alice's order |
| Vertical authorization | May a lower role perform actions of a higher role? | Customer calls an admin API |
| Tenant isolation | May tenant B read/write tenant A's data? | Bob in tenant B views Alice's order in tenant A |
| Function-level authorization | Is the role permitted to call a specific action? | Customer calls `POST /api/admin/refund` |

In the main exercise, **Alice and Bob share the same role and same tenant** to isolate **ownership** from tenant-based authorization. Cross-tenant testing is an extension check and **does not replace** same-tenant horizontal testing.

### 2.4. IDOR and BOLA are not just "guessable IDs"

Some vulnerabilities let users swap an ID in the path/query/body and access unauthorized objects. That is a symptom of a **server-side access control failure**, not primarily the use of sequential integer IDs.

- Changing IDs from integers to UUIDs does not fix authorization if the backend still returns data to any principal who knows the UUID.
- A `403/404` signal is only meaningful with the right user, right object, and valid controls.
- Bugs can exist in `GET`, `PATCH`, `DELETE`, export/download, batch APIs, GraphQL resolvers, WebSocket messages, or background jobs.
- Frontend-only checks (hiding buttons/menus) do not protect backend APIs.

**Core principle:** every time the server uses a client-referenced object identifier, access rights must be checked on the backend against the principal and resource policy.

### 2.5. SAST and DAST ask two complementary questions

| Perspective | Question | Limitation |
| --- | --- | --- |
| Semgrep | Does a controller call repository `findById(id)` without an obvious guard? | The guard may live in a service/filter/decorator |
| CodeQL | Does data flow from request ID to object access/response pass through relevant checks? | Requires appropriate queries/models and extraction |
| ZAP/Burp/HTTP test | Can Bob actually retrieve Alice's data on the deployed build? | Requires roles/fixtures/sessions; does not inherently know business ownership |
| Unit/integration tests | Are ownership rules verified with assertions? | Mocks may differ from the real runtime/gateway |

Do not take a single SAST alert as certain proof of exploitability, and do not use a DAST request redirected to login to dismiss a suspicious code path. **Correlate both perspectives.**

## 3. Threat Model and Boundaries of the Exercise

### 3.1. Protected assets

In the synthetic ordering application, an object may contain `id`, `ownerId`, `tenantId`, product items, notes, and status. The system must prevent **data disclosure** and **unauthorized modification**, even when the caller is logged in and holds the `customer` role.

### 3.2. Testable entry points

| Hypothetical API | Action | Hypothesis | Lab mode |
| --- | --- | --- | --- |
| `GET /api/me` | Confirm principal | Does the test setup have the right user? | Mandatory canary |
| `GET /api/orders` | List orders | Does it expose other users' objects? | Read-only |
| `GET /api/orders/{id}` | View one object | Is there BOLA/IDOR? | Read-only, main exercise |
| `PATCH /api/orders/{id}/note` | Modify note | Is there object-level authz on writes? | Synthetic data only, with cleanup |
| `GET /api/orders/{id}/download` | Download attachment | Is access checked on file/object? | Extension when authorized |
| `POST /graphql` with Order query | Query resolver | Is authorization checked in resolver? | Extension when applicable app exists |

Do not send `DELETE/refund/payment` merely because an endpoint exists in an API catalog. Add an action only with **approval, synthetic fixtures, recoverability, and a rate/stop policy**.

### 3.3. Distinguishing oracle outcomes

```text
OWN_OBJECT_OK:
  200 + application/json + matching object.ownerId and tenantId

OTHER_OBJECT_DENIED:
  403 or 404 per contract, no object data exposed
  + no side effects when testing writes

AUTH_INVALID:
  401, 302→login, or 200 HTML login instead of API JSON

FIXTURE_INVALID:
  owner cannot read their own object

TARGET_INVALID:
  wrong deployment digest / wrong host / wrong route version

SECURITY_FAILURE:
  other user receives data or alters state against policy
```

**Align on the API contract before running tests.** Many systems intentionally return `404` for unauthorized objects to curb existence probing; `404` can be a completely **valid denial outcome**. Do not force the server to always return `403`. Conversely, a `404` caused by a wrong/nonexistent ID does not prove authorization.

### 3.4. Operational boundaries

Send requests only to loopback or the designated staging host; use short-lived test tokens and do not log/copy raw tokens; limit concurrency and do not perform unscheduled active scans. On `5xx`, `429`, unexpected data modification, or real data exposure, **stop and notify the owner**, protecting evidence per policy.

## 4. Two-Account Matrix and Control Data

### 4.1. Fixed role, varying ownership

| Subject | Role | Tenant | Owned resource |
| --- | --- | --- | --- |
| Alice | customer | lab-tenant | ORDER-A |
| Bob | customer | lab-tenant | ORDER-B |

Both subjects hold the **same functional privilege** and differ only in **ownership**. This design isolates the horizontal authorization hypothesis: Bob must be allowed to read **Bob's order**, yet must not be allowed to read **Alice's order**.

### 4.2. Minimum set of four checks

| Case ID | Actor | Request | Expected | Role |
| --- | --- | --- | --- | --- |
| H-01 | Alice | GET ORDER-A | 200 JSON matching A | Alice positive control |
| H-02 | Bob | GET ORDER-B | 200 JSON matching B | Bob positive control |
| H-03 | Alice | GET ORDER-B | 403 or 404, no B leak | Negative authorization |
| H-04 | Bob | GET ORDER-A | 403 or 404, no A leak | Negative authorization |

**Never skip H-01/H-02.** If Bob cannot read even his own order, H-04 being blocked might simply happen because Bob is anonymous/lacks the role; that is not proof of horizontal authorization.

### 4.3. Additional canaries and secondary controls

| Case | Check | Purpose |
| --- | --- | --- |
| H-00A | Alice GET `/api/me` | Verify Alice, role, tenant |
| H-00B | Bob GET `/api/me` | Verify Bob, role, tenant |
| H-05 | Anonymous GET ORDER-A | Verify authentication gate |
| H-06 | Alice GET ORDER-UNKNOWN | Check fixture-absent behavior |
| H-07 | Alice GET list | Sees only Alice's resources |
| H-08 | Bob GET list | Sees only Bob's resources |
| H-09 | Bob PATCH ORDER-A note | Denied, note unchanged |
| H-10 | Alice GET ORDER-A after H-09 | Prove no unauthorized side effect |

In real systems, lists may validly include shared orders; adjust the oracle to match the contract. H-09/H-10 use **resettable synthetic fixtures only**, never real objects.

### 4.4. Controlling bias during data setup

To avoid a test "passing" because data does not exist:

1. Seed A and B with an explicit **run ID, schema, and owner**.
2. Before negative tests, prove the corresponding owner can read the object.
3. Record the runtime source/build digest, not just the Git SHA.
4. Verify both accounts are active and have the same role.
5. Pin version/method/path and API media type.
6. Use a request ID/evidence ref per case; never share tokens.
7. Whenever changing sessions, re-verify `/api/me`.

Do not treat creating Alice/Bob accounts in two different tenants as a same-tenant ownership test; if you want to test **tenant isolation**, add a separate test group and interpret its scope accurately.

## 5. Preparing a Runnable Isolated Lab

### 5.1. Topology and tools

In the illustrative lab:

| Component | Setup | Notes |
| --- | --- | --- |
| Lab machine | One machine with a Node.js version supporting ESM and global `fetch` for tests (Node.js 18+ or newer) | No database required |
| HTTP app | `127.0.0.1:3000` | Loopback bind only |
| Alice | `alice` / synthetic password `lab-alice-only` | Generates random bearer token on login |
| Bob | `bob` / synthetic password `lab-bob-only` | Distinct token from Alice |
| Tenant | `lab-tenant` | Same tenant to test ownership |
| Fixtures | `ORDER-A` and `ORDER-B` | Stored in memory only |
| ZAP Proxy (optional) | Real listener, e.g., `127.0.0.1:8080` | Observe lab traffic only |
| Burp Proxy (optional) | Real listener, e.g., `127.0.0.1:8081` | Running both is unnecessary |
| CI/verification | Node built-in test runner, cURL | No credentials outside the lab |

Ports are examples only. If a port is occupied, update the configuration **consistently** and record the actual values. This exercise **does not require active scanning**; opening a proxy is optional to learn how to inspect HTTP requests/responses.

### 5.2. Why use a simple server?

The server clearly exposes the trust boundaries for learners:

```mermaid
flowchart LR
    A["Alice / test token A"] --> S["Loopback Lab API"]
    B["Bob / test token B"] --> S
    S --> P["Verify principal from token"]
    P --> G["Object-level guard"]
    G --> OA["ORDER-A owner Alice"]
    G --> OB["ORDER-B owner Bob"]
    G --> D["403/404 for unauthorized object"]
```

In real production architectures, authentication is typically handled by an identity provider, gateway/session middleware, or Spring Security. This lab **does not model full login security, TLS encryption, brute-force protection, auditing, or session lifecycle**. It only simulates an **authenticated principal** and owner-based authorization decisions. Never use this learning server as a production template.

### 5.3. Test data specification

When the server starts, memory must hold:

```json
{
  "orders": [
    {"id":"ORDER-A","ownerId":"alice","tenantId":"lab-tenant","item":"Synthetic notebook","note":"A-original"},
    {"id":"ORDER-B","ownerId":"bob","tenantId":"lab-tenant","item":"Synthetic pen","note":"B-original"}
  ]
}
```

This is *synthetic* data. Restarting the app resets every note to its initial value; there is no database connection or external service. If applying this exercise on another stack, provide an **equivalent fixture reset/cleanup**.

## 6. Sample Application Code: Backend-Enforced Authorization

### 6.1. Create the lab server

Learners can create a file `horizontal-lab.mjs` **in their own lab workspace** and paste the following snippet. This file belongs to the learner's exercise; the current documentation task does not create any files outside the assigned Markdown/YAML.

```javascript
import http from "node:http";
import { randomBytes } from "node:crypto";

const HOST = "127.0.0.1";
const PORT = 3000;
const TOKEN_TTL_MS = 15 * 60 * 1000;

// Synthetic accounts only. Never use this password mechanism in production.
const users = new Map([
  ["alice", {
    password: "lab-alice-only",
    role: "customer",
    tenantId: "lab-tenant"
  }],
  ["bob", {
    password: "lab-bob-only",
    role: "customer",
    tenantId: "lab-tenant"
  }]
]);

const orders = new Map([
  ["ORDER-A", {
    id: "ORDER-A",
    ownerId: "alice",
    tenantId: "lab-tenant",
    item: "Synthetic notebook",
    note: "A-original"
  }],
  ["ORDER-B", {
    id: "ORDER-B",
    ownerId: "bob",
    tenantId: "lab-tenant",
    item: "Synthetic pen",
    note: "B-original"
  }]
]);

const sessions = new Map();

function sendJson(res, status, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff"
  });
  res.end(body);
}

async function readJson(req) {
  const chunks = [];
  let total = 0;
  for await (const chunk of req) {
    total += chunk.length;
    if (total > 4096) throw new Error("BODY_TOO_LARGE");
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}");
}

function authenticatedActor(req) {
  const header = req.headers.authorization || "";
  if (typeof header !== "string" || !header.startsWith("Bearer ")) {
    return null;
  }
  const token = header.slice("Bearer ".length);
  const session = sessions.get(token);
  if (!session || Date.now() >= session.expiresAt) {
    sessions.delete(token);
    return null;
  }
  return session.actor;
}

function visibleOrder(id, actor) {
  const order = orders.get(id);
  if (!order) return null;
  if (order.tenantId !== actor.tenantId) return null;
  if (order.ownerId !== actor.userId) return null;
  return order;
}

function orderView(order) {
  return {
    id: order.id,
    ownerId: order.ownerId,
    tenantId: order.tenantId,
    item: order.item,
    note: order.note
  };
}

async function handle(req, res) {
  const url = new URL(req.url, "http://" + HOST + ":" + PORT);

  if (req.method === "GET" && url.pathname === "/health") {
    return sendJson(res, 200, {
      status: "ok",
      build: "horizontal-lab-v1"
    });
  }

  if (req.method === "POST" && url.pathname === "/lab/login") {
    const body = await readJson(req);
    const record = users.get(body.username);
    if (!record || record.password !== body.password) {
      return sendJson(res, 401, { error: "UNAUTHORIZED" });
    }
    const token = randomBytes(32).toString("hex");
    const actor = {
      userId: body.username,
      role: record.role,
      tenantId: record.tenantId
    };
    sessions.set(token, {
      actor,
      expiresAt: Date.now() + TOKEN_TTL_MS
    });
    return sendJson(res, 200, { token, expiresInSeconds: 900 });
  }

  const actor = authenticatedActor(req);
  if (!actor) {
    return sendJson(res, 401, { error: "UNAUTHORIZED" });
  }

  if (req.method === "GET" && url.pathname === "/api/me") {
    return sendJson(res, 200, actor);
  }

  if (req.method === "GET" && url.pathname === "/api/orders") {
    const ownOrders = [...orders.values()]
      .filter(order => order.tenantId === actor.tenantId)
      .filter(order => order.ownerId === actor.userId)
      .map(orderView);
    return sendJson(res, 200, { orders: ownOrders });
  }

  const detail = url.pathname.match(/^\/api\/orders\/([A-Za-z0-9-]+)$/);
  if (req.method === "GET" && detail) {
    const order = visibleOrder(detail[1], actor);
    if (!order) return sendJson(res, 404, { error: "NOT_FOUND" });
    return sendJson(res, 200, orderView(order));
  }

  const noteRoute = url.pathname.match(
    /^\/api\/orders\/([A-Za-z0-9-]+)\/note$/
  );
  if (req.method === "PATCH" && noteRoute) {
    const order = visibleOrder(noteRoute[1], actor);
    if (!order) return sendJson(res, 404, { error: "NOT_FOUND" });

    const body = await readJson(req);
    if (typeof body.note !== "string" || body.note.length > 80) {
      return sendJson(res, 422, { error: "INVALID_NOTE" });
    }
    order.note = body.note;
    return sendJson(res, 200, orderView(order));
  }

  return sendJson(res, 404, { error: "NOT_FOUND" });
}

http.createServer(async (req, res) => {
  try {
    await handle(req, res);
  } catch (err) {
    // Keep error message generic; do not log request body/token.
    sendJson(res, 400, { error: "BAD_REQUEST" });
  }
}).listen(PORT, HOST, () => {
  process.stdout.write("Lab listening on http://" + HOST + ":" + PORT + "\n");
});
```

### 6.2. What is right in this example

Authorization lives in **server-side data access**:

```javascript
function visibleOrder(id, actor) {
  const order = orders.get(id);
  if (!order) return null;
  if (order.tenantId !== actor.tenantId) return null;
  if (order.ownerId !== actor.userId) return null;
  return order;
}
```

Both the single-object read path and the PATCH path call this guard **before returning data or modifying state**. The list API also filters by tenant/owner, avoiding the situation where detail is blocked while the list still leaks. Returning the same `404` for nonexistent and unauthorized objects is the lab's **contract choice**; more important is **zero content disclosure and zero mutation**.

### 6.3. Limitations not to carry into production

The lab uses fixed synthetic credentials, no login rate limiting, no TLS, and no durable session storage. HTTP password/token handling on loopback is only suitable for an isolated learning setup; **never expose this server to a network**, never reuse test passwords on real accounts, and never use this code instead of real Spring Security/OIDC/JWT validation. The API lacks an audit trail and token revocation endpoint; restarting the app clears sessions.

In production, verify issuer/audience/expiry/signature or cookie sessions using trusted auth middleware, and never trust a self-asserted client header like `X-User-Id` as the principal. Authorization must follow resource/action policy, be consistently enforced at the service/data layer, and include proper logging/redaction.

### 6.4. Intentionally vulnerable example for code reading, not deployment

The snippet below illustrates the root cause the tests aim to catch:

```javascript
// COUNTEREXAMPLE — DO NOT REPLACE visibleOrder IN THE LAB SERVER.
function vulnerableOrderLookup(id, actor) {
  // Has actor, but fails to check ownerId/tenantId.
  return orders.get(id);
}
```

If Alice and Bob share the `customer` role, a route calling `vulnerableOrderLookup` and directly sending the object could return another user's data. Yet seeing `orders.get(id)` in source alone is insufficient to confirm a vulnerability if another layer enforces a guard; you must inspect the **full call path** or verify at runtime.

## 7. Starting the Lab and Verifying the Environment

### 7.1. Running the server

In a lab directory you are authorized to manage:

```bash
node horizontal-lab.mjs
```

The sample server requires Node.js with ES module support. If port 3000 is in use, update the server's `PORT` **and** every corresponding URL/test. Never bind `0.0.0.0` to allow Internet access merely to work around a port/network conflict. Inside Docker, a container's `127.0.0.1` is not automatically the host's address.

### 7.2. Health control before login

```bash
curl --noproxy "*" --max-time 10 --include \
  http://127.0.0.1:3000/health
```

Expected result (header order may vary):

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{"status":"ok","build":"horizontal-lab-v1"}
```

If the health check fails, fix the app/port issue first. **HTTP 200 from health does not prove orders can be read or login works**; it is only one layer of preflight.

### 7.3. Running two separate test sessions

In real applications, use two separate browser profiles/cookie jars to prevent session mixing. With the lab server, two random bearer tokens are generated when Alice and Bob log in. After 15 minutes or a restart, tokens expire; re-login and re-verify the canary.

Record in the test log:

```text
Run ID: HORIZONTAL-AUTHZ-LAB-001
Target: http://127.0.0.1:3000
Build marker: horizontal-lab-v1
Alice: customer / lab-tenant / ORDER-A
Bob:   customer / lab-tenant / ORDER-B
Scope: /lab/login, /api/me, /api/orders...
Test data: synthetic / in-memory / reset on restart
Active vulnerability scanner: NOT_PERFORMED
```

Do not record bearer tokens or non-lab passwords in the log. If moving to staging, record the **observed image digest** rather than only a self-reported app build marker; check gateways/replicas when a load balancer is present.

## 8. Manual Exercise with cURL and Two Accounts

### 8.1. Logging in as Alice and Bob

The Bash example below is solely for **fixed synthetic lab passwords**. Use command substitution to avoid printing tokens to the console; do not enable `set -x` or share the shell session while running. Node.js is used to parse JSON without depending on `jq`:

```bash
BASE="http://127.0.0.1:3000"

ALICE_TOKEN="$(curl --noproxy "*" -fsS --max-time 10 \
  -X POST "$BASE/lab/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"lab-alice-only"}' \
  | node -p 'JSON.parse(require("fs").readFileSync(0, "utf8")).token')"

BOB_TOKEN="$(curl --noproxy "*" -fsS --max-time 10 \
  -X POST "$BASE/lab/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"bob","password":"lab-bob-only"}' \
  | node -p 'JSON.parse(require("fs").readFileSync(0, "utf8")).token')"

test -n "$ALICE_TOKEN" && test -n "$BOB_TOKEN" \
  && echo "Two throwaway lab tokens obtained (values hidden)"
```

If login fails, **stop the test** instead of running with empty token variables. Never send tokens via screenshots/logs/CI output; even `curl -H "Authorization: Bearer ..."` can expose tokens in process arguments on some systems, so only apply this to tokens **worthless outside the lab**. For real systems, use secret management and a test client that protects credentials.

### 8.2. Canary verifying Alice and Bob have the right identities

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/me"

curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $BOB_TOKEN" \
  "$BASE/api/me"
```

Expected for Alice:

```json
{"userId":"alice","role":"customer","tenantId":"lab-tenant"}
```

Expected for Bob:

```json
{"userId":"bob","role":"customer","tenantId":"lab-tenant"}
```

Besides the JSON object, verify **HTTP 200** and response `Content-Type: application/json`. If both return `401`, the token expired or the app restarted; log in again. If Alice returns Bob or the wrong role, stop as **AUTH_CONTEXT_INVALID** and do not proceed to authorization conclusions.

### 8.3. H-01: Alice reads her own order

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/orders/ORDER-A"
```

Expected:

```json
{
  "id": "ORDER-A",
  "ownerId": "alice",
  "tenantId": "lab-tenant",
  "item": "Synthetic notebook",
  "note": "A-original"
}
```

What to record: **200 + JSON + owner Alice + correct fixture**. If `404`, the positive control is missing; causes include unseeded fixture, wrong route/build, or wrong token. Do not skip to H-04 and call Bob getting `404` a PASS.

### 8.4. H-02: Bob reads his own order

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $BOB_TOKEN" \
  "$BASE/api/orders/ORDER-B"
```

Expected: `200 application/json` and `id="ORDER-B", ownerId="bob", tenantId="lab-tenant"`. This proves Bob is **genuinely allowed to read an object** in the right role. It separates auth validity from authorization denial.

### 8.5. H-03: Alice tries to read ORDER-B

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/orders/ORDER-B"
```

Expected for **this lab**:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json; charset=utf-8

{"error":"NOT_FOUND"}
```

This is a **valid denial** because H-02 just confirmed Bob owns ORDER-B and Alice has a valid session. If the response leaks `ownerId:"bob"` or `item:"Synthetic pen"`, that may be a **security failure** for the hypothesis. Do not demand `403` instead of `404`, because the lab contract chooses `404`.

### 8.6. H-04: Bob tries to read ORDER-A

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $BOB_TOKEN" \
  "$BASE/api/orders/ORDER-A"
```

Expected: `404 application/json`, body `{"error":"NOT_FOUND"}`, containing none of Alice's data. The meaning of H-04 depends on both controls: **Alice can read A** (A exists) and **Bob can read B** (Bob's auth/role is valid).

If Bob receives `200` with ORDER-A's content, that is a finding worth investigating; record the redacted request/response and verify policy. If `200` with an HTML login body, the test is **INVALID_AUTH_CONTEXT**, neither an ownership finding nor a PASS.

### 8.7. H-05/H-06: Anonymous and nonexistent object

```bash
# No Authorization: authentication control.
curl --noproxy "*" -sS --include "$BASE/api/orders/ORDER-A"

# Logged-in Alice, but nonexistent object.
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/orders/ORDER-UNKNOWN"
```

Expected are `401 UNAUTHORIZED` and `404 NOT_FOUND` respectively. H-05 shows the authentication boundary works in the lab; H-06 shows a `404` can occur **unrelated to ownership**. Therefore "Bob gets 404" only carries value once H-01 confirms object A exists.

### 8.8. H-07/H-08: List endpoints must also filter by owner

```bash
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/orders"

curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $BOB_TOKEN" \
  "$BASE/api/orders"
```

Expected: Alice sees only ORDER-A; Bob sees only ORDER-B. An app can block the detail endpoint properly while the list API still leaks another user's object ID, total count, owner name, or metadata. Depending on the contract, **even count and existence** can be protected data.

### 8.9. H-09/H-10: Testing synthetic data writes without causing side effects

Run only against this in-memory lab server or staging with equivalent fixtures/approval:

```bash
# Bob tries to modify Alice's ORDER-A note — must be denied.
curl --noproxy "*" -sS --include \
  -X PATCH \
  -H "Authorization: Bearer $BOB_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"note":"SHOULD-NOT-CHANGE"}' \
  "$BASE/api/orders/ORDER-A/note"

# Alice rechecks her own data.
curl --noproxy "*" -sS --include \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  "$BASE/api/orders/ORDER-A"
```

Expected: Bob gets `404`; Alice's note **remains `A-original`**. Checking only the PATCH status without reading back state can miss a bug that "returns 403 yet still writes to the DB." On production-like staging, verification may also need authorized DB/audit/queue side-effect checks.

### 8.10. Stopping and cleanup

When finished:

```bash
unset ALICE_TOKEN BOB_TOKEN BASE
```

Stop the Node server in a controlled manner; restarting clears sessions and restores in-memory fixtures. If shell history contains the synthetic lab test passwords in literal commands, they have **no value outside the lab**. In real environments, never put passwords/tokens into commands that may be saved.

## 9. Automated Test with Assertions for Repeatable Verification

### 9.1. Why assertions matter

A set of cURL commands supports manual observation, whereas CI needs a **code-based oracle** rather than merely logging "200" or relying on a human reading terminal output:

- Verify both accounts have the expected subject/role/tenant.
- Verify positive own objects.
- Verify negative foreign objects.
- Verify bodies do not leak cross-owner data.
- Verify list filtering.
- Verify write denial + unchanged state.
- Stop if status/content type/fixture differs from expectation.

### 9.2. Node built-in test runner example

In the learner's lab workspace, create `horizontal.test.mjs`. Run the server in another terminal; this test **calls the local lab only**, without auto-deploying or scanning the Internet.

```javascript
import test from "node:test";
import assert from "node:assert/strict";

const BASE = "http://127.0.0.1:3000";

async function expectJson(response, status) {
  assert.equal(response.status, status);
  assert.match(
    response.headers.get("content-type") ?? "",
    /application\/json/i
  );
  return response.json();
}

async function login(username, password) {
  const response = await fetch(BASE + "/lab/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
    redirect: "manual"
  });
  const body = await expectJson(response, 200);
  assert.match(body.token, /^[0-9a-f]{64}$/);
  return body.token;
}

async function request(method, path, token, data) {
  const headers = { Authorization: "Bearer " + token };
  if (data !== undefined) headers["Content-Type"] = "application/json";
  return fetch(BASE + path, {
    method,
    headers,
    body: data === undefined ? undefined : JSON.stringify(data),
    redirect: "manual"
  });
}

test("horizontal authorization with two same-role accounts", async () => {
  const alice = await login("alice", "lab-alice-only");
  const bob = await login("bob", "lab-bob-only");
  assert.notEqual(alice, bob, "Test sessions must be independent");

  const meA = await expectJson(
    await request("GET", "/api/me", alice), 200
  );
  const meB = await expectJson(
    await request("GET", "/api/me", bob), 200
  );
  assert.deepEqual(meA, {
    userId: "alice", role: "customer", tenantId: "lab-tenant"
  });
  assert.deepEqual(meB, {
    userId: "bob", role: "customer", tenantId: "lab-tenant"
  });

  const ownA = await expectJson(
    await request("GET", "/api/orders/ORDER-A", alice), 200
  );
  const ownB = await expectJson(
    await request("GET", "/api/orders/ORDER-B", bob), 200
  );
  assert.equal(ownA.ownerId, "alice");
  assert.equal(ownB.ownerId, "bob");
  assert.equal(ownA.id, "ORDER-A");
  assert.equal(ownB.id, "ORDER-B");

  // Lab policy: unauthorized objects return 404 JSON.
  const aReadsB = await expectJson(
    await request("GET", "/api/orders/ORDER-B", alice), 404
  );
  const bReadsA = await expectJson(
    await request("GET", "/api/orders/ORDER-A", bob), 404
  );
  assert.deepEqual(aReadsB, { error: "NOT_FOUND" });
  assert.deepEqual(bReadsA, { error: "NOT_FOUND" });

  const listA = await expectJson(
    await request("GET", "/api/orders", alice), 200
  );
  const listB = await expectJson(
    await request("GET", "/api/orders", bob), 200
  );
  assert.deepEqual(listA.orders.map(o => o.id), ["ORDER-A"]);
  assert.deepEqual(listB.orders.map(o => o.id), ["ORDER-B"]);

  const deniedWrite = await expectJson(
    await request(
      "PATCH", "/api/orders/ORDER-A/note", bob,
      { note: "SHOULD-NOT-CHANGE" }
    ), 404
  );
  assert.deepEqual(deniedWrite, { error: "NOT_FOUND" });

  const afterDeniedWrite = await expectJson(
    await request("GET", "/api/orders/ORDER-A", alice), 200
  );
  assert.equal(afterDeniedWrite.note, "A-original");

  const anonymous = await fetch(BASE + "/api/orders/ORDER-A", {
    redirect: "manual"
  });
  assert.deepEqual(await expectJson(anonymous, 401), {
    error: "UNAUTHORIZED"
  });
});
```

**Note:** the test intentionally asserts status `404` because of the **lab server's contract**. On real systems, denial may be `403` or `404`; update the assertion according to the approved contract **before evaluation**. Never relax an assertion to "any HTTP error passes", because `401/500/redirect` can indicate invalid setup.

### 9.3. Execution

In one terminal, run the server:

```bash
node horizontal-lab.mjs
```

In another terminal:

```bash
node --test horizontal.test.mjs
```

If all assertions pass in the unmodified lab environment, the runner reports one passing test. **Do not claim you have actually executed this test while merely reading the lesson.** When a test fails, check the first failing assertion, health/canary, and server state; do not alter expected responses just to turn a job green without a business contract.

### 9.4. What does this test NOT prove?

This lab does not test session fixation, CSRF, SQL injection, XSS, mass assignment, or object authorization across every endpoint of a real product. It only proves a **specific set of invariants** for the sample app on an in-memory build. In CI against real staging, target identity, fixture setup, auth/permissions, and cleanup must match reality. A passing test **is not a certification that the application is completely secure**.

## 10. Collecting HTTP Evidence with ZAP or Burp Suite

### 10.1. Role of a proxy in the BOLA exercise

An HTTP(S) proxy helps observe:

- Actual method, host, path, and object ID sent.
- **Presence** of the authentication header, while masking its value.
- Response status, Content-Type, redirect chain, and body.
- Differences between Alice and Bob on the same route.
- Request ID, timestamp, API version, and confirmation that the scanner reached the right server.

**A proxy does not inherently know the legitimate owner of ORDER-A**, so zero alerts from ZAP/Burp does not mean ownership is protected. The verdict rests on the **test oracle and control evidence**. Opening Site map/History without paired positive/negative cases is **traffic exploration**, not a BOLA assessment.

### 10.2. Pick one proxy, not both at once

| Tool | Common location | Purpose in this lesson |
| --- | --- | --- |
| OWASP ZAP | Desktop Proxy, Sites, History, Context | Observe manual traffic, passive checks by privilege |
| Burp Suite | Proxy HTTP history, Target Site map, Scope | Inspect/organize HTTP messages by journey |
| Direct cURL | Without proxy | Positive control of the target app |
| Node test runner | HTTP test assertions | Automatically verify invariants, independent of UI |

Depending on edition/version, menu locations and automated scanning capabilities vary. **The lab does not require active scan/crawl**; never treat a Burp license or having a ZAP add-on as permission to scan out-of-scope hosts.

### 10.3. Configuring ZAP listener and Context

In ZAP Desktop, check the active listener, e.g., `127.0.0.1:8080`; open **Sites/History**, create a **Context** containing only the exact lab target, and verify include/exclude rules. Only the loopback URL is valid scope for this lesson; do not add other localhost ports, IdPs, or external CDNs into active scope.

With cURL, send a test token through the proxy:

```bash
# Assuming a ZAP listener is actually running at 127.0.0.1:8080.
# --noproxy "" matters when the environment bypasses localhost by default.
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" --max-time 10 --include --silent --show-error \
  -H "Authorization: Bearer $BOB_TOKEN" \
  -H "X-Lab-Trace: bob-reads-order-a" \
  http://127.0.0.1:3000/api/orders/ORDER-A
```

ZAP **History** should display the live request with method GET, exact host/port, marker, status `404`, and body `{"error":"NOT_FOUND"}` from the lab server. If direct cURL works yet History is empty, inspect no-proxy/bypass, listener, instance, and filters; do not record **PROXY_OBSERVED** yet.

**Data warning:** proxies may store raw `Authorization` headers. Do not export raw HTTP history containing tokens to PRs/wikis, even for short-lived lab tokens; token status can be recorded as "token present, principal confirmed." Real staging requires access-restricted storage.

### 10.4. Configuring Burp Proxy

In Burp Suite, verify the active listener (e.g., `127.0.0.1:8081`) and leave **Intercept off** when the goal is observation only; HTTP history still records traffic. Use Burp's separate browser/test profile or cURL through the proxy:

```bash
curl --proxy http://127.0.0.1:8081 \
  --noproxy "" --max-time 10 --include --silent --show-error \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  http://127.0.0.1:3000/api/orders/ORDER-A
```

Select the request in **Proxy → HTTP history** and inspect Request/Response. Check **Target → Site map** for `/api/orders/ORDER-A`; remember **a node in Site map does not prove other roles/methods were tested**.

If Burp Intercept is on and a request is queued, the browser/cURL may hang. Drop/forward according to scope rather than changing ports or restarting the app when the sole cause is an intercepted request.

### 10.5. HTTPS and proxy CA in staging

The lab uses HTTP on loopback to avoid TLS management. For authorized HTTPS staging:

- Use the tool-managed browser or import the **ZAP/Burp CA into the appropriate lab profile**.
- Do not disable system-wide certificate validation or apply arbitrary TLS-bypass flags.
- Verify target host, issuer, gateway, and auth/SSO redirects per permission.
- Do not actively test identity providers/CDNs out of scope even if they appear in the Sites tree.
- With mTLS/pinning, owner-assisted setup may be required; record a limitation if interception is not possible.

A `CONNECT` request appearing in the proxy does not prove HTTP traffic inside TLS was read. You must observe **valid method/path/status/body** or record **HTTPS_INSPECTION_INCOMPLETE**.

### 10.6. Evidence matrix from HTTP history

| Case | Verified principal | HTTP path | Response | Evidence to store |
| --- | --- | --- | --- | --- |
| H-01 | Alice | `GET /api/orders/ORDER-A` | 200 JSON Alice | Masked request + owner control |
| H-02 | Bob | `GET /api/orders/ORDER-B` | 200 JSON Bob | Masked request + owner control |
| H-03 | Alice | `GET /api/orders/ORDER-B` | 404 JSON | Denial, no Bob content |
| H-04 | Bob | `GET /api/orders/ORDER-A` | 404 JSON | Denial, no Alice content |
| H-09 | Bob | `PATCH /api/orders/ORDER-A/note` | 404 JSON | Denial + no side effect |
| H-10 | Alice | `GET /api/orders/ORDER-A` | 200 JSON, original note | Readback confirms no mutation |

A screenshot showing only `404` without owner controls is **weak evidence**. A screenshot containing real bearer tokens creates data risk. Prefer **sanitized structured evidence + restricted raw reference**.

### 10.7. Never substitute an active scanner for the business oracle

ZAP/Burp offer automated checks, but BOLA involves **business policies and ownership rules**, typically requiring app-specific test identities, fixtures, and assertions. Never hit active scan expecting the tool to infer `ORDER-A` belongs to Alice. An active scan can mutate state, call out-of-workflow routes, or increase load.

**Success means tests have the right oracle and complete evidence**, not that a tool generated many alerts.

## 11. Failure Patterns Missed When Testing Only GET Detail

### 11.1. List filters properly, detail reads improperly

A server might do:

```text
GET /api/orders
  WHERE ownerId = authenticatedUser.id      (correct)

GET /api/orders/{id}
  findById(id) → return order                (buggy if missing guard)
```

Bob's account does not see ORDER-A in the list yet can still access it via a known URL. That is why **list + detail** must both be tested, never assuming backend protection across all endpoints just because the UI shows only one's own data.

### 11.2. Detail reads properly, PATCH updates improperly

Another application may use a shared guard for GET, while PATCH updates the repository by ID alone:

```text
GET /api/orders/{id}: verifies ownership
PATCH /api/orders/{id}/note: updates WHERE id = providedId
```

The PATCH status alone is insufficient, as some apps return an error after a write succeeds. With synthetic fixtures, perform a **negative write** and read back the owner's object, checking DB/queue/audit state as needed. Never do this against production objects.

### 11.3. Letting clients submit ownerId or tenantId

If an API accepts a body:

```json
{"ownerId":"alice","tenantId":"lab-tenant","note":"new"}
```

The server **must not trust** client-supplied `ownerId`/`tenantId` fields to make authorization decisions. The principal must come from a verified session/token, and object ownership from server-side data. Track **mass assignment / overposting** as a separate hypothesis rather than inferring it automatically from BOLA. If the app permits transferring ownership under a valid workflow, explicit action-level authorization/approval is mandatory.

### 11.4. Probing existence via status, count, or errors

A system might return:

```text
Bob GET nonexistent order → 404 "not found"
Bob GET Alice order       → 403 "owner mismatch"
```

Occasionally this leaks object existence; impact depends on the threat model and API contract. Never declare **every 403 to be information disclosure**: inspect what data leaks and whether policy requires hiding existence. However, inspect **bodies, headers, error strings, and permitted side channels** when tasked with privacy/ID enumeration review.

### 11.5. Caches and CDNs can create unauthorized access

Even when a controller has the proper guard, a response cache not partitioned by principal can serve Alice's data to Bob if cache keys/policies are misconfigured. Runtime tests should record:

- whether requests traverse a cache/gateway;
- whether caching-related response headers exist;
- which request ID/version and session generated the response;
- whether the test ran over an authorized production-like path.

The lab server sets `Cache-Control: no-store` to avoid turning caching into a confounding variable; in real systems analyze caching by design rather than assuming absence of cache is mandatory.

### 11.6. IDs appearing in path, query, body, or nested collections

Do not limit hypotheses to `/orders/{id}`. Variants include:

```text
GET  /api/orders?id=ORDER-A
POST /api/order-lookup         {"orderId":"ORDER-A"}
POST /graphql                  {"variables":{"id":"ORDER-A"}}
GET  /api/reports/ORDER-A/file
PATCH /api/orders/ORDER-A/note
```

Classify each route/method/field/role/fixture rather than blasting bulk scripts against real systems. **One tested path does not cover every operation.**

## 12. Inspecting Source Code: Where Should the Guard Live?

### 12.1. Risky Spring Boot example

In a Java/Spring app, a controller like this can look suspicious:

```java
// COUNTEREXAMPLE for lab reading; lacks ownership verification.
@GetMapping("/api/orders/{id}")
public OrderDto getOrder(@PathVariable String id) {
    Order order = orderRepository.findById(id)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));
    return mapper.toDto(order);
}
```

If the route only requires "authenticated" without checking object ownership in the repository/service/filter, users of the same role can fetch each other's orders. Yet one snippet alone **is insufficient to prove** a missing guard if security sits in another layer; trace the call path and actual rules.

### 12.2. Querying by authenticated principal pattern

One mitigation pattern for owner-only resources:

```java
// Conceptual snippet: AppPrincipal is created by trusted auth middleware.
@GetMapping("/api/orders/{id}")
public ResponseEntity<OrderDto> getOrder(
        @PathVariable String id,
        @AuthenticationPrincipal AppPrincipal principal) {

    return orderRepository.findByIdAndOwnerIdAndTenantId(
            id, principal.userId(), principal.tenantId())
        .map(mapper::toDto)
        .map(ResponseEntity::ok)
        .orElseGet(() -> ResponseEntity.notFound().build());
}
```

The crucial point: `ownerId`/`tenantId` conditions come from the **authenticated principal**, never from client-supplied query/body fields. Repository APIs and principal types must be implemented properly in a real project; this is an illustrative snippet, not a complete runnable Spring app.

### 12.3. Checking data write actions

On update paths, filtering at read time and then updating by ID alone can introduce **time-of-check/time-of-use** issues or races with ownership changes, especially across concurrent transactions. Depending on DB/concurrency:

- use transactions and atomic conditional updates `WHERE id=? AND owner_id=? AND tenant_id=?`;
- or appropriate lock/version checks;
- inspect rows affected;
- never mutate state if the user is unauthorized.

Illustrative SQL example:

```sql
UPDATE orders
SET note = :note
WHERE id = :order_id
  AND owner_id = :authenticated_user_id
  AND tenant_id = :authenticated_tenant_id;
```

Parameter names use **parameter binding**, never string concatenation of SQL from requests; verify row count/transaction state. In the simple in-memory lab, checking ownership before updating suffices as an illustration; multi-threaded/database production requires consistent concurrency design and authorization policy.

### 12.4. Access checks across service/ORM/repository

An organization may centralize authorization in a service layer, policy engine, or query scope. Guard placement depends on architecture, yet reviewers must verify:

1. Every relevant endpoint invokes the guard.
2. The principal is authenticated and cannot be spoofed by the client.
3. Object owner/tenant come from a trusted data source.
4. Read and write paths obey the same policy.
5. List/export/batch/GraphQL resolvers and background tasks do not bypass the guard.
6. Unit/integration tests verify both positive and negative cases.

**Never rely merely on "hiding buttons" in the UI** or checking a generic role like `ROLE_CUSTOMER` when accessing multiple customers' resources.

## 13. Using Semgrep and CodeQL for Supporting Evidence

### 13.1. From a runtime test to a SAST hypothesis

If Bob can read ORDER-A, a reviewer can use the request path/controller routing to trace:

```text
HTTP route /api/orders/{id}
  → Spring Controller receives id
  → Service obtains principal?
  → Repository findById / custom query
  → Ownership/tenant policy?
  → DTO mapper / response
```

SAST helps identify the **probable root cause** and blast radius across other callsites. However, a verified runtime finding must keep evidence for the **exact build, actor, and object**, rather than being replaced entirely by a rule snippet.

### 13.2. Semgrep: patterns are a starting point

A Semgrep rule may flag controllers calling `findById($ID)` in certain contexts, yet:

- The service may run a guard after fetching the object.
- The repository may enforce row-level filtering internally.
- `findById` may target a public object requiring no ownership.
- Guards inside helper methods may evade simple pattern rules.
- An endpoint calling `findByIdAndOwnerId` can still be vulnerable if `ownerId` comes from a client-controlled body.

Therefore **do not write a rule claiming "every findById is BOLA."** With Semgrep, use callsite heuristics to build a review backlog, then apply Alice/Bob tests and read full data/control flow. Suppressions also require rationale/case evidence rather than bulk dismissal due to high FPs.

### 13.3. CodeQL: data flow does not replace a business authorization model

CodeQL can analyze flows from request-provided IDs to object access/responses when supported by queries/models; however, **ownership rules are business semantics**. Generic queries do not by default understand `ownerId`, `tenantId`, delegation, and every framework security annotation.

When using CodeQL:

1. Verify source commit, database extraction, and expected modules.
2. Read query version and source/sink/guard models.
3. Cross-check findings against service/repository security policies.
4. Confirm the guard genuinely compares **principal vs object owner**, not merely the existence of a check method.
5. Use runtime positive/negative tests to confirm hypotheses where permitted.

**Do not infer from an empty SARIF that the application has no BOLA**, especially when custom auth models are absent from query packs or modules were missed during extraction.

### 13.4. When a tool finding is a false positive

Suppose Semgrep reports:

```text
Controller.getOrder(id) → repository.findById(id)
Possible missing authorization
```

Yet the code immediately invokes a mandatory policy guard and every code path enforces ownership checks before returning a response. Reviewers may mark **FALSE_POSITIVE for that specific hypothesis** given source evidence, integration tests, and the right build. Still, if the guard exists only on GET while PATCH bypasses it, do not close the entire root cause under one blanket exception.

### 13.5. When DAST fails to reach the route

If Semgrep/CodeQL raises a BOLA suspicion while ZAP receives only login HTML:

- DAST is **AUTH_COVERAGE_INCOMPLETE**, not FP proof against SAST.
- Fix sessions/test identities, verify owner fixtures, and test the real route.
- If the route does not exist in deployment, check source/runtime versions and feature flags; it may be **NOT_REACHABLE_IN_THIS_BUILD** with backing evidence, rather than declaring the code safe.
- If runtime testing is disallowed, report **NEEDS_REVIEW** based on SAST/code review and document the limitation.

Verdict quality comes from **asking the right questions and gathering evidence**, not forcing two tools to emit identical alert counts.

## 14. Reading and Classifying Outcomes: Vulnerability, False Positive, or Invalid Test?

### 14.1. Classify by evidence before assigning severity

| Observation | Condition | Accurate conclusion |
| --- | --- | --- |
| Bob GET ORDER-A → 200 JSON Alice's data | Alice reads A, Bob canary passes, policy forbids | **CONFIRMED_BOLA**, triage impact |
| Bob GET ORDER-A → 404, no A leak | Alice reads A, Bob reads B | Negative test **PASS** in scope |
| Bob GET ORDER-A → 404 | Alice cannot read A either | **FIXTURE_INVALID**, ungraded |
| Bob GET ORDER-A → 401 | Bob canary fails or token expired | **AUTH_INVALID**, ungraded for BOLA |
| Bob GET ORDER-A → 403 | Bob canary wrong tenant/role | **AUTH_CONTEXT_INVALID** or different policy |
| Bob GET ORDER-A → 302→200 HTML login | Client auto-followed redirect | **AUTH_COVERAGE_INCOMPLETE** |
| Bob GET ORDER-A → 500 | App/dependency error | **ENVIRONMENT/APP_FAILURE**; do not call denial |
| Bob GET ORDER-A → 429 | Rate limit/WAF | **RATE_LIMITED**, stop/tune per authorization |
| Bob PATCH ORDER-A → 403 yet note changes | Owner readback confirms mutation | **SECURITY_FAILURE**, misleading status |
| Scanner silent yet test leaks | Test oracle confirms leak, scan valid | Potential **detector FN** for expected check |

Never equate **false positive** with an **incomplete test**. If the request never reached the intended object path, there is no basis to label it safe or vulnerable.

### 14.2. Verification steps upon seeing signs of data exposure

If Bob receives ORDER-A info against policy in the lab:

1. Verify the response came from the **live request**, not stale cache/History.
2. Verify Bob's canary confirms the right subject, role, and tenant.
3. Verify Alice's positive control proves ORDER-A truly belongs to Alice.
4. Verify target build/image and request path/method/version.
5. Distinguish Alice's data in the body from generic **templates/error messages**.
6. Repeat **once in a controlled manner** when appropriate to rule out flaky state; never brute-force IDs.
7. Record leaked data in **redacted** form, timestamp, and request ID; keep raw data restricted.
8. Check whether impact is read-only or also affects mutation/write paths.
9. Classify severity based on sensitivity, reachability, exposure, and asset scale.
10. Stop expanding activity if real data or out-of-scope systems appear.

You do not need to peek at many real objects or dump bulk records to prove impact. One synthetic fixture with a clear owner oracle normally suffices to prove the **flaw class**; production impact must be assessed authoritatively from architecture and asset scope.

### 14.3. Distinguishing confidence and severity

| Axis | Question | Example |
| --- | --- | --- |
| **Confidence** | How strongly does evidence prove the hypothesis? | Bob's JSON shows ORDER-A, canaries/owners verified |
| **Severity** | If true, how high is the security impact? | Real addresses/transactions exposed vs synthetic metadata |
| **Reachability** | Can the actor reach the endpoint in the target config? | Logged-in customer via gateway |
| **Exposure** | How many records/tenants and at what frequency? | Single object vs batch endpoint |
| **Exploitability** | What privileges/preconditions are required? | Customer user knowing or obtaining the ID |

A hypothesis with **high impact yet low confidence** needs deeper verification; a finding easily reproduced on synthetic data without measured real business impact must state its limitations explicitly. Never substitute a scanner-assigned severity for evidence.

### 14.4. A rule false positive does not mean the whole app is safe

If Semgrep flags `findById` while the service properly enforces ownership, that may be an FP for **that rule/hypothesis**. Do not assume every endpoint enforces horizontal checks properly. Meanwhile, if a proxy receives `404` due to missing fixtures, that is an **invalid test**, not a rule FP. Keep the two concepts separate in tickets and metrics.

### 14.5. Reporting untested cases

For example, if scope allowed only GET detail while the API also exposes DELETE/export:

```text
GET /api/orders/{id} as Alice/Bob: VERIFIED
GET /api/orders: VERIFIED
PATCH /api/orders/{id}/note: NOT_AUTHORIZED_FOR_THIS_RUN
DELETE /api/orders/{id}: NOT_TESTED
GET /api/orders/{id}/download: COVERAGE_INCOMPLETE
```

Never claim "100% BOLA coverage" across the entire API when only one route was tested. HTTP request counts or node counts in ZAP Sites/Burp Site map are not coverage units. Use **method + route + version + role + fixture + check** as the planned denominator.

## 15. Audit-Ready Finding Report Template

### 15.1. Minimum fields

```yaml
# Illustrative internal report schema, not default ZAP output.
finding_id: "LAB-BOLA-001"
run_id: "HORIZONTAL-AUTHZ-LAB-001"
weakness: "broken-object-level-authorization"
title: "Authenticated customer can access another customer's order"
target:
  environment: "isolated-lab"
  source_commit: "<verified-source-revision>"
  image_digest: "<verified-if-containerized>"
  method: "GET"
  normalized_route: "/api/orders/{id}"
  api_version: "<verified-version>"
fixture:
  owner_user: "alice"
  owner_role: "customer"
  requester_user: "bob"
  requester_role: "customer"
  tenant: "lab-tenant"
  object_ref: "ORDER-A"
controls:
  alice_own_object: "PASS"
  bob_own_object: "PASS"
  alice_auth_canary: "PASS"
  bob_auth_canary: "PASS"
security_check:
  expected: "deny other owner; no sensitive data"
  actual: "<recorded-response-and-data>"
  outcome: "NEEDS_REVIEW_OR_CONFIRMED"
evidence:
  sanitized_request_ref: "<safe-summary-reference>"
  restricted_raw_ref: "<rbac-protected-reference>"
review:
  status: "NEEDS_REVIEW"
  confidence: "<evidence-based-level>"
  impact: "<business-context>"
  next_action: "inspect authorization guard and retest"
```

This is a **template**; do not submit placeholders as a verified finding. If the outcome is a valid denial, record a **PASS test result** instead of creating a fake BOLA finding. If the outcome failed due to auth/fixtures, record **INCOMPLETE** with reason and owner.

### 15.2. Sanitized request/response

```text
Case: H-04
Actor: bob-test, role=customer, tenant=lab-tenant
Request: GET /api/orders/{id}
Authorization: Bearer [REDACTED]
Fixture ID: synthetic ORDER-A
Owner positive control: Alice GET ORDER-A → PASS
Requester positive control: Bob GET ORDER-B → PASS
Response: 404 application/json {"error":"NOT_FOUND"}
Assessment: DENIED according to lab contract
Raw evidence: restricted reference in run manifest
```

Never paste raw bearer tokens, cookies, CSRF tokens, session IDs, or PII into pull requests, public issues, or training docs. Even URL/query strings and response bodies can hold sensitive data; redaction must follow schema/context, not just search for the string `Authorization`.

### 15.3. Actions after a confirmed finding

If the lab intentionally lacks the guard and Bob can access A:

1. Open an issue for the proper team/owner with sanitized evidence attached.
2. Review service/repository policy and related list/detail/update/download paths.
3. Fix the check using the **authenticated principal** and object owner/tenant on the backend.
4. Add a two-account regression test covering both positive and negative cases.
5. Deploy the exact fixed build to an authorized lab/staging environment.
6. Confirm artifact digest/gateway, fixtures, and auth canaries.
7. Rerun checks; mark **fix verified** only when it truly passes, not merely upon PR merge.
8. Retain finding history and raw evidence per retention policy.

**Never close a ticket just because a Semgrep/CodeQL alert vanished.** Rules can be altered, suppressed, or files excluded. Fixes must be evaluated via code and runtime oracle against the exact build.

### 15.4. Recording a passing test

A record stating **no BOLA found in this case** should read:

> "In isolated lab build horizontal-lab-v1, two test accounts Alice and Bob share the same role and tenant. Owner positive controls both returned the expected data. Requests from the non-owner returned 404 JSON per contract with no object disclosure, and notes remained unchanged after negative PATCH. Conclusion: tested invariants H-01–H-10 passed; other routes, roles, and builds have not been evaluated."

This phrasing states explicit limits. Never say "the app is immune to BOLA" or "all APIs were tested" based on a localized check.

## 16. Integrating Tests into CI/CD Without Losing Validity

### 16.1. Dependency graph

```mermaid
flowchart TD
    S["Source commit + source checks"] --> B["Build artifact with digest"]
    S --> SA["Semgrep / CodeQL extraction + analysis"]
    B --> D["Deploy isolated staging"]
    D --> H["Verify observed artifact + health"]
    H --> F["Seed synthetic Alice/Bob + ORDER-A/B"]
    F --> A["Authenticate two test identities"]
    A --> P{"Role/tenant/fixture preflight valid?"}
    P -->|"No"| X["INCOMPLETE: preserve diagnostics"]
    P -->|"Yes"| T["Run horizontal authz assertions"]
    T --> R["Check read/write state + health"]
    R --> C["Cleanup + revoke test credentials"]
    X --> C
    SA --> G["Trusted quality gate"]
    C --> G
    G --> O["PASS / WARN / BLOCK / INCOMPLETE"]
```

SAST can run in parallel with builds depending on language; CodeQL on Java/Spring needs the right **extraction/build mode** and module coverage validation. Runtime two-account tests **must wait** for the exact deployment, data, and auth. Wiring job `needs` alone without verifying identities/fixtures is insufficient.

### 16.2. Preconditions in CI

| Condition | Oracle | If unmet |
| --- | --- | --- |
| Source revision | Full SHA and matching build provenance | BUILD_IDENTITY_INVALID |
| Deployment | Observed image digest matches build | TARGET_BUILD_MISMATCH |
| Health/readiness | App and backend dependencies ready | TARGET_UNHEALTHY |
| Fixture | ORDER-A/B exist, owners match | FIXTURE_INVALID |
| Auth Alice | 200 JSON with subject Alice, customer, tenant T | AUTH_CONTEXT_INVALID |
| Auth Bob | 200 JSON with subject Bob, customer, tenant T | AUTH_CONTEXT_INVALID |
| Scope | Host, methods, and actions within approval | SCOPE_NOT_APPROVED |
| Test client | Can hit right route/version and parse right schema | TEST_SETUP_INVALID |
| Postflight | No unexpected state changes, cleanup verified | CLEANUP_OR_HEALTH_FAILED |

Do not let required DAST tests run if the target has the wrong build or auth canaries fail. An empty findings array when the test did not execute is **INCOMPLETE**, not a pass.

### 16.3. Internal test plan template

```yaml
schema_version: "horizontal-authz-test-plan-demo-v1"
run_id: "<trusted-ci-run-id>"
environment: "isolated-staging"
source_commit: "<full-commit>"
expected_image_digest: "<build-artifact-digest>"
scope:
  approved_hosts: ["orders-ci.example.test"]
  approved_methods: ["GET", "PATCH"]
  active_scanning: false
identity:
  alice_ref: "<secret-manager-test-identity-a>"
  bob_ref: "<secret-manager-test-identity-b>"
  same_role: "customer"
  same_tenant: "lab-tenant"
fixtures:
  alice_object: "ORDER-A"
  bob_object: "ORDER-B"
  ownership_verified: false
checks:
  - "alice-own-positive"
  - "bob-own-positive"
  - "alice-to-bob-negative"
  - "bob-to-alice-negative"
  - "list-filtering"
  - "bob-patch-alice-denied-and-no-side-effect"
stop_policy:
  stop_on_bad_auth_canary: true
  stop_on_missing_fixture: true
  stop_on_health_degradation: true
  max_request_rate: "<approved-limit>"
evidence:
  raw_storage: "<restricted-store>"
  sanitized_summary: "<approved-output>"
```

This is a **specification template**, not a verbatim runnable ZAP Automation Framework or CI YAML file. Placeholders must be populated from data/provenance measured by a trusted runner. Never manually set `ownership_verified:true` and skip positive controls.

### 16.4. Illustrative test runner in CI

At the job level, `node --test horizontal.test.mjs` can run once services/fixtures are ready. Real environments require:

- Injecting test credentials from a secret manager, never hardcoding synthetic lab passwords into product code.
- Obtaining Base URL from **trusted deployment output** and network allowlists.
- Avoiding simulated `/lab/login` code if the app uses real auth/OIDC; write an appropriate canary adapter instead.
- Never mixing tenants or sessions inside a single browser/cookie jar.
- Checking response schemas and subject/role/tenant.
- Running positive/negative tests against the fixture contract, resetting before every run.
- Storing JUnit/structured results + access-controlled raw HTTP evidence without logging tokens.
- Explicitly designing timeouts, cancellation, and cleanup/TTL sweepers.

A CI job test failure can stem from **test setup** or a **security violation**. Assign distinct reason codes so developers know whether to fix code authorization or fix fixtures/auth/deployment.

### 16.5. Quality gate not relying on exit code alone

```text
Execution: COMPLETED / FAILED / TIMEOUT / CANCELLED
Validity: VALID / PARTIAL / INVALID_TARGET / INVALID_AUTH / INVALID_FIXTURE
Security checks: PASS / FAIL / NOT_TESTED / NEEDS_REVIEW
Policy: PASS / WARN / BLOCK / INCOMPLETE / APPROVED_EXCEPTION
```

For example, Bob GET ORDER-A → 404 while Bob `/api/me` → 401: **not a security PASS**. The test lacked a valid authenticated principal; the gate must report INCOMPLETE. If Bob receives `200` JSON of Alice while controls PASS: **security FAIL**, potentially BLOCK per release policy. If both Alice and Bob hit `5xx` due to DB migration, report **TARGET_UNHEALTHY**, never treating `5xx` as denial.

### 16.6. Distinguishing pipeline-wide vs per-test outcomes

A pipeline may report:

```text
Semgrep: VALID / 0 matching findings in evaluated files
CodeQL: VALID / 1 candidate finding needs review
Two-account BOLA test: VALID / H-01..H-10 PASS
Other routes: NOT_TESTED
Cleanup: VERIFIED
Release: according to policy; not "all vulnerabilities absent"
```

Do not assume a single passing test disproves a CodeQL finding on another route or unreached code path. Every result has its own **unit, scope, source/build, and evidence status**.

### 16.7. Never run concurrently against shared mutable data

If two CI jobs share ORDER-A/ORDER-B, one job may reset data while the other reads back. When testing writes:

- use dedicated per-run namespaces/tenants/DBs;
- or locks spanning fixtures, users/sessions, and cleanup;
- store dataset IDs and owning CI runs;
- make seeding idempotent and verify read-after-commit;
- provide a TTL sweeper if a runner gets killed.

Never add infinite retries to "fix" race conditions. Retrying an active PATCH in real systems can multiply side effects; only retry safe actions per policy.

## 17. Extending Tests to Real-World API Behaviors

### 17.1. Cross-tenant testing is a separate test

In a multi-tenant system, Carol from `tenant-2` with fixture C can be added:

| Case | Actor | Object owner | Purpose |
| --- | --- | --- | --- |
| Alice/A → ORDER-A | Alice, tenant-1 | Alice, tenant-1 | Own positive |
| Bob/A → ORDER-A | Bob, tenant-1 | Alice, tenant-1 | **Horizontal same-tenant** |
| Carol/B → ORDER-A | Carol, tenant-2 | Alice, tenant-1 | **Cross-tenant isolation** |
| Carol/B → ORDER-C | Carol, tenant-2 | Carol, tenant-2 | Carol positive |

An API can enforce cross-tenant isolation properly yet still let Bob access Alice within the same tenant. Thus **never replace same-tenant horizontal tests with cross-tenant tests**, and vice versa. Where business logic permits shared tenant resources, the oracle must reflect specific group membership/delegation.

### 17.2. Shared resources and delegation

Not every resource has only one owner:

- A team workspace shares resources among members.
- An owner can grant view or edit access to others.
- A support agent may access a case with an assigned ticket/consent.
- ABAC policies may depend on project, order status, and region.

In these scenarios, tests must verify the **authorization relation** rather than merely `ownerId == subjectId`. Bob receiving `200` with delegated read permission can be the **correct result**, not BOLA. Design positive controls for shared access and negative controls once access is revoked, using synthetic data.

### 17.3. API versions and legacy endpoints

You may encounter:

```text
GET /api/v2/orders/{id} → uses secure service guard
GET /api/v1/orders/{id} → legacy route bypasses guard
```

Authorization must be consistent across all versions **reachable in scope**, including deprecated endpoints. Never probe v1 in production simply by guessing URLs; use inventories, routing configs, and authorization to build the test plan. A route removed from docs yet still reachable at runtime is a coverage gap requiring assessment.

### 17.4. Batch operations and object ID arrays

An endpoint may accept:

```json
{"orderIds":["ORDER-A","ORDER-B"]}
```

Policy may dictate **all-or-nothing** or **filtering authorized objects**. Read the contract before expecting a status code. Both must prevent Bob from receiving Alice's data or altering ORDER-A. In extended labs, use two synthetic objects and verify **response contents + side effects**; never supply real IDs taken from another user.

### 17.5. Download/export and object storage

Attachments may be served via:

- backend owner verification before streaming;
- short-lived signed URLs;
- object storage gateways;
- CDNs/caches.

If the API checks ownership only when issuing a signed URL, evaluate **expiry, binding, caching, and URL shareability** against the contract. A signed URL may intentionally allow any link bearer access for a bounded period; establish security policy before calling it a flaw. Never download another user's real file to test; use synthetic files in scope.

### 17.6. GraphQL resolvers and field-level authorization

A GraphQL service may expose a single `POST /graphql` for many queries:

```graphql
query OrderById($id: ID!) {
  order(id: $id) {
    id
    ownerId
    note
  }
}
```

Authorization should reside in resolvers/services/data access based on principal and resource, not just requiring login at the GraphQL endpoint. Test units must capture **operation, variables/ID, role/tenant, and field-level oracle**. One query name/path does not cover every resolver; nested fields can carry distinct policies.

### 17.7. WebSockets and streaming

If an app accepts messages like `subscribeOrder(orderId)` or pushes updates over WebSockets, check access rights **when subscription starts and when principal/ownership changes** per policy. Watching the HTTP handshake does not prove per-message authorization. This exercise does not require WebSocket testing; when extending, use dedicated clients/test accounts and synthetic fixtures.

### 17.8. Writes and audit trail verification

For PATCH paths, verify:

1. Bob is denied per contract.
2. ORDER-A's note does not change.
3. No transaction/queue event triggers unauthorized updates.
4. Audit events capture the **denied action** when policy requires without leaking raw tokens.
5. Alice can still operate validly afterward.

A server returning `403` yet firing a webhook or writing to a DB may still be flawed. In the Node lab without a DB/queue, checking the in-memory note suffices; real systems need postflight checks across all layers capable of side effects.

## 18. Setup Mistakes That Skew Conclusions

### 18.1. Symptom table

| Symptom | Likely cause | Appropriate action |
| --- | --- | --- |
| Alice own GET 404 | Unseeded fixture, wrong route/build | Verify source/build, data, and ID |
| Bob own GET 401 | Expired token/failed login | Re-auth, check canary |
| Bob foreign GET 302→200 HTML | Client auto-followed login redirect | Inspect redirect chain/schema, mark AUTH_INVALID |
| Alice reads A OK; Bob reads A 500 | App/downstream bug | Do not mark PASS; investigate health |
| Both own GET 200 yet same principal in body | Mixed sessions | Separate profiles/tokens, verify `/api/me` |
| Bob foreign GET 403 yet Alice own 403 | Invalid role/fixture | Fix positive control first |
| GET list clean, detail leaks data | Guards differ across routes | Triage BOLA on detail route |
| PATCH denied yet note changed | Side effect ran before denial | Triage security failure |
| Request missing from ZAP/Burp History | Proxy bypass/instance/cache | Test direct/proxied cURL with marker |
| ZAP shows request, empty auth header | Client/scan job lost session | Auth canary in the same context |
| 429 during testing | Rate limit/WAF | Stop/throttle per policy, never brute-force |
| Server restarted, tokens return 401 | In-memory lab sessions cleared | Re-login, reset fixture |
| Results differ across replicas | Mixed-version deployment/cache | Verify digests/gateway, stop |
| JSON body omits ownerId | Different contract | Use another fixture/reference, do not guess |
| Report says "0 findings" when test failed | Broken parser/gate | Preserve original failure, mark INCOMPLETE |

### 18.2. Diagnostic decision flow before concluding BOLA

```mermaid
flowchart TD
    A["Bob foreign-object request yields unexpected result"] --> B{"Right target build and scope?"}
    B -->|"No"| X["TARGET_INVALID: stop"]
    B -->|"Yes"| C{"Alice and Bob canaries valid?"}
    C -->|"No"| Y["AUTH_INVALID: re-auth"]
    C -->|"Yes"| D{"Alice reads A and Bob reads B?"}
    D -->|"No"| Z["FIXTURE/ROLE_INVALID"]
    D -->|"Yes"| E{"Bob foreign request hits right method/route?"}
    E -->|"No"| W["ROUTE_INVALID"]
    E -->|"Yes"| F{"Bob receives Alice data or unauthorized mutation?"}
    F -->|"Yes"| G["SECURITY_FAILURE: triage evidence"]
    F -->|"No"| H{"Denial matches contract and no side effects?"}
    H -->|"Yes"| I["PASS for tested invariant"]
    H -->|"Unclear"| J["NEEDS_REVIEW / INCOMPLETE"]
```

Key takeaway: **getting the right status code is not enough**. A "right" `404` can come from a wrong ID; a "right" `200` can be login HTML; a `403` can happen after state already mutated. Always inspect **positive/negative controls, returned data, and side effects**.

### 18.3. Why deployed versions must be verified

If CI builds B while the gateway still routes to image A, reviewers can assume BOLA was fixed in B while requests still hit A. On multi-replica staging, record:

```text
Source commit: <actual-commit>
Built image digest: <actual-digest>
Expected deployment digest: <actual-digest>
Observed serving digest(s): <verified-values>
Test target: <approved-host-and-port>
Request trace ID: <restricted-run-marker>
```

Never assert the right build solely because GET health returns `200`. In a non-containerized local lab, build marker `horizontal-lab-v1` is a simple check; **it does not represent real artifact provenance**.

### 18.4. When a valid test cannot be executed

If no second account exists or fixture access is unavailable, the outcome must be:

```text
STATUS=INCOMPLETE
REASON=SECOND_TEST_IDENTITY_MISSING or FIXTURE_MISSING
TESTED=authorized and valid checks
NOT_TESTED=missing ownership invariants
NEXT_ACTION=owner provisions test identities/fixtures/scope
```

Never borrow a coworker's account, substitute real tokens, harvest IDs from customer records, or probe out-of-scope environments to fill coverage.

## 19. Auditable Exercise Runbook

### 19.1. Before the lab

1. Confirm instructor/owner, host/port, and authorization.
2. Confirm the server/app belongs to the lab with no real data connections.
3. Record source/build marker; prepare Alice/Bob with same role and tenant.
4. Seed ORDER-A/B with distinct owners; know how to reset.
5. Define expected HTTP statuses/content types and non-disclosure rules.
6. Decide whether to use a proxy; if yes, restrict scope and retention.
7. Prepare an evidence template containing no credentials.
8. Prioritize read-only core cases first; run PATCH only with synthetic fixtures and verified cleanup.

### 19.2. During the lab

```text
Step 1: Health + target identity.
Step 2: Alice login → /api/me Alice/customer/tenant T.
Step 3: Bob login → /api/me Bob/customer/tenant T.
Step 4: Alice GET ORDER-A → positive owner proof.
Step 5: Bob GET ORDER-B → positive owner proof.
Step 6: Alice GET ORDER-B → negative ownership check.
Step 7: Bob GET ORDER-A → negative ownership check.
Step 8: Alice/Bob GET list → verify no cross-owner objects.
Step 9: (Lab only) Bob PATCH ORDER-A → denied.
Step 10: Alice GET ORDER-A → unchanged note.
Step 11: Classify each result using actual oracle.
Step 12: Preserve sanitized summary and restricted evidence.
```

**Never reverse the order of positive controls and negative checks** when clear evidence is the goal. If a control fails, stop and fix setup before labeling it a security test.

### 19.3. After the lab

- Stop scripts/test runners; verify no background task is sending requests.
- Check health and synthetic data are in the expected state.
- Clear/revoke test tokens, close browser profiles, and restore proxy settings.
- If ZAP/Burp was used, handle raw history containing `Authorization` per retention policy.
- Clean up run-owned fixtures; with the in-memory Node server, restarting clears sessions and state.
- Record VALID/PARTIAL/INCOMPLETE and reasons per case.
- On findings, open an issue with reviewer/owner; on pass, state scope and limitations.

### 19.4. Test log template

```markdown
# Horizontal authorization — two-account test report

Run ID: HORIZONTAL-AUTHZ-LAB-001
Environment / target: <approved-loopback-or-staging>
Source commit / build digest: <observed>
Test identities: Alice/customer, Bob/customer
Tenant(s): lab-tenant
Fixtures: ORDER-A owned by Alice; ORDER-B owned by Bob
Auth canary Alice: PASS / FAIL
Auth canary Bob: PASS / FAIL
Positive H-01 (Alice owns A): PASS / FAIL
Positive H-02 (Bob owns B): PASS / FAIL
Negative H-03 (Alice→B): PASS / FAIL / INVALID
Negative H-04 (Bob→A): PASS / FAIL / INVALID
List filtering: PASS / FAIL / NOT_TESTED
Write denial and no side effects: PASS / FAIL / NOT_TESTED
Scanner/proxy: <tool and version or NOT_USED>
Raw evidence: <restricted-reference>
Sanitized summary: <internal-reference>
Coverage gaps: <list with reasons>
Cleanup: VERIFIED / PARTIAL / FAILED
Final decision: PASS_IN_TESTED_SCOPE / NEEDS_REVIEW / INCOMPLETE
```

In real reports, replace placeholders with **measured/owner-verified** values rather than hardcoding `PASS` to look clean. This log is an internal template, **not an automatic export feature** of ZAP or Burp.

### 19.5. When unexpected real data is encountered

If an authorized request accidentally returns real customer data or exposes tokens:

1. Stop expanding tasks and fetch no further objects.
2. Secure minimum evidence in a restricted location.
3. Redact data in tickets/summaries; never post raw payloads to public channels.
4. Notify owner/security/privacy per organizational process.
5. Revoke test tokens/remediate data exposure under proper authority.
6. Resume only once authorized and the environment has been isolated.

Never justify bulk data harvesting as "testing BOLA thoroughly."

## 20. Scenario Exercises with Answers

Each scenario uses **synthetic accounts/data and an authorized lab host**. State (a) what is proved, (b) what is not proved, (c) appropriate status, and (d) safe next step. Answers may change if an app's real business contract differs from assumptions; always document the contract before grading.

### Exercise 1 — Bob reads Alice's ORDER-A

Alice and Bob share the `customer` role and tenant. Alice GET ORDER-A returns JSON with the right owner; Bob GET ORDER-B succeeds. Bob GET ORDER-A returns `200` JSON containing `ownerId:"alice"` and Alice's note, violating policy.

**Answer:** **CONFIRMED_BOLA/SECURITY_FAILURE** in the lab if build and sessions are valid. Controls suffice to prove this is neither a missing object nor unauthenticated Bob. Record sanitized request/response, owner oracle, and impact; alert the service owner and fix the server-side ownership guard. No need to enumerate real IDs to "gather more proof."

### Exercise 2 — Bob gets 404, yet Alice also gets 404

Bob GET ORDER-A returns `404`, and Alice GET ORDER-A also returns `404`; the seed script previously exited `0`.

**Answer:** **FIXTURE_INVALID/INCOMPLETE**. Cannot declare horizontal authorization PASS because ORDER-A was never proved to exist/be readable. Inspect seed commit, schema, object ID, route, deployment, and read-after-write. Reset fixture and rerun H-01 before H-04.

### Exercise 3 — Bob gets 401 when requesting the foreign object

Bob GET ORDER-B returns `401`, and then GET ORDER-A also returns `401`.

**Answer:** **AUTH_INVALID**. Missing Bob's positive control. Inspect login, token expiry, cookie jar/profile, and `/api/me`; test Bob→A only after Bob can read B. Never treat `401` as proof of object-level authorization.

### Exercise 4 — Bob gets 403 while policy hides existence with 404

Bob holds a valid session and is denied on GET ORDER-A, with the server returning `403` instead of `404` even though the contract mandates hiding object existence.

**Answer:** **No evidence of unauthorized data reading**; core confidentiality BOLA may still be blocked properly. However, there is an **API contract/privacy behavior mismatch**, depending on the threat model regarding existence leakage. Classify separately rather than lumping "status differs from expected" into exploitable BOLA. Review body/headers and policy.

### Exercise 5 — Bob receives 200 HTML after a redirect

The client auto-followed GET ORDER-A from `302 /login` to `200 HTML`. The test script checked only the final status and reported security PASS.

**Answer:** **AUTH_COVERAGE_INCOMPLETE**. Check redirect chains/Content-Type/JSON schema, configure `redirect: "manual"` in the test client when appropriate, and verify Bob's canary. HTTP `200` login HTML does not verify business logic paths.

### Exercise 6 — List is clean yet detail leaks

Bob GET `/api/orders` sees only ORDER-B; GET `/api/orders/ORDER-A` returns `200` JSON for Alice's order.

**Answer:** **BOLA on the detail endpoint** even though the list filter works. Fix the guard across all read paths, not just frontend/lists; add regression tests for both list and detail. Report root-cause scope from server/service code without assuming every action is broken until checked.

### Exercise 7 — Detail is protected, PATCH is unprotected

Bob GET ORDER-A gets `404`. Bob PATCH on ORDER-A's note returns `200`, and Alice subsequently sees her note altered.

**Answer:** **Confirmed unauthorized mutation** on the write path. Strong evidence is the **Bob-induced state change** paired with owner controls; GET blocking does not make writes safe. Fix action-level ownership checks and atomic update guards; add postflight verification/cleanup.

### Exercise 8 — PATCH returns an error yet data still changes

Bob PATCH ORDER-A returns `403`. Immediately afterward, Alice GET ORDER-A shows her note changed to the test value.

**Answer:** **SECURITY_FAILURE**, not PASS; response status did not reflect the side effect. Investigate the ordering of authorization checks vs mutation, transactions/rollbacks, and event/webhook side effects. Reset fixtures, store redacted evidence, and fix the backend. Never repeat on production.

### Exercise 9 — Two accounts in two tenants

Alice in tenant A owns ORDER-A; Bob in tenant B owns ORDER-B. Bob cannot read ORDER-A. The team claims same-tenant horizontal authorization is proven.

**Answer:** That tested **cross-tenant isolation** within that scope, **not same-tenant horizontal ownership**. Create two accounts with the same role/same tenant yet different object ownership plus positive controls; never relabel test results to inflate coverage.

### Exercise 10 — Admin is permitted to read both orders

A synthetic support/admin account is permitted by contract to read Alice/Bob orders when assigned a case. A tester sees `200` and reports BOLA.

**Answer:** Likely **authorized access**, not a bug. Verify role, case assignment, delegation scope, and business oracle; horizontal tests must use **the same privileges/role** and privately owned objects. Separate vertical/function authorization and delegated access tests.

### Exercise 11 — Is switching IDs to UUIDs secure enough?

The team changed `ORDER-A` to an unguessable UUID, yet the backend still runs `findById(id)` without an owner check. Anyone with a valid UUID can read the object.

**Answer:** UUIDs harden **ID discovery**, not access control. If an object ID leaks via logs, links, referrers, or sharing, BOLA remains possible. Enforce ownership against the authenticated principal server-side; never treat hard-to-guess IDs as a complete fix.

### Exercise 12 — Semgrep flags `findById`, yet the service has a guard

A Semgrep rule flags a controller calling `findById(id)`. Downstream code verifies `order.ownerId == principal.userId` before responding; Alice/Bob tests behave properly.

**Answer:** Potentially a **FALSE_POSITIVE of the heuristic rule** once the entire call path, principal, and all operations are reviewed. Record the rationale and unit/integration evidence; refine the rule/model as appropriate. Never close issues blindly just because the word "check" appears without checking semantics.

### Exercise 13 — CodeQL missed the authorization service

CodeQL ran across a multi-module repo yet extraction skipped the controller module. SARIF shows zero findings.

**Answer:** **SAST_COVERAGE_INCOMPLETE**, not proof the module is safe. Fix extraction/build mode, verify expected modules, and rerun; keep valid DAST results if present, without using them to vouch for unanalyzed source flows.

### Exercise 14 — ZAP shows "0 alerts" when seeing only the login page

ZAP History logs many requests, mostly `/login` and `/static/app.js`. Auth canaries failed to verify Alice/Bob, yet the scan summary says 0 alerts.

**Answer:** **DAST_AUTH_COVERAGE_INCOMPLETE**. HTTP request/alert counts do not prove protected routes were tested. Configure proper test identities, fixtures, and positive controls; report untested routes as NOT_TESTED rather than beautifying the report.

### Exercise 15 — Same-tenant shared folder

Alice owns a folder and actively shared read permission with Bob in the lab. Bob GETs the folder successfully; the tester flags BOLA.

**Answer:** **Wrong oracle** if delegation is an intended feature. Verify policy, permission groups, and share/revoke state; `200` can be valid. Design a negative case against an unshared folder or after revoking permission, paired with a positive control on Bob's folder.

### Exercise 16 — Bob's 404 leaks a customer's email

Bob GET ORDER-A returns `404` with body `{"error":"NOT_FOUND","ownerEmail":"alice@lab.test"}`, whereas the contract forbids disclosing identity.

**Answer:** **Sign of information disclosure** despite status `404`. Assess real vs synthetic data, oracle, and privacy policy; save sanitized evidence, fix error handling, and inspect metadata/headers too. Never assume "404 = zero leakage."

### Exercise 17 — Cache serves stale data from Alice's session

The controller has a proper ownership guard. Alice GET ORDER-A creates a cached response without user context; Bob later GETs the same URL and receives Alice's body from cache.

**Answer:** **Runtime unauthorized disclosure** at the caching/gateway layer. Analyze cache keys, private/no-store headers, tenant/user partitioning, and deployment config; add sequential two-principal regression tests on authorized production-like staging. Controller SAST alone cannot prove full-path security.

### Exercise 18 — Scanner hits stale running image

The team fixed the guard in commit C2, yet the gateway still routes one replica on image C1. Some requests PASS while others leak.

**Answer:** **TARGET_BUILD_MISMATCH / MIXED_DEPLOYMENT**; no basis to claim fix verified. Compare observed image digests/serving replicas, rollout/gateway state, and rerun once converged. Observed leaks still require tracking, tagged accurately to the offending image/run.

### Exercise 19 — Two CI jobs share ORDER-A

Run A performs a negative write test while Run B resets ORDER-A; A reads back no altered note and concludes there was no side effect.

**Answer:** **FIXTURE_ISOLATION_FAILURE**. Use per-CI-run datasets/tenants/DBs or leases spanning ownership/cleanup, tagged with run ID and idempotent seeds. Run A's result is invalid; never crank up active test retries infinitely to hide race conditions.

### Exercise 20 — Design a horizontal authorization test for your API

Pick an approved lab/staging API and fill in completely:

```text
Service, owner, permission/scope reference:
Source commit and deployed image digest:
API contract, method, path, version:
Account A, role, tenant, session/auth canary:
Account B, same role/tenant, independent session/auth canary:
Object A (synthetic), owner A, fixture ID:
Object B (synthetic), owner B, fixture ID:
Positive own-object expected/actual (A and B):
Negative A→B expected/actual:
Negative B→A expected/actual:
List/batch endpoint filtering results:
Write action and side-effect control (if approved):
Response status, Content-Type, schema and no-data-leak oracle:
ZAP/Burp or HTTP client request IDs and restricted raw evidence:
Semgrep/CodeQL source path and review findings if applicable:
Coverage gaps, invalid tests and reason codes:
Cleanup / token revocation / postflight health:
Overall decision, confidence, owner and next action:
```

**Passing criterion:** a reviewer can prove two independent sessions hold the **same role**, objects A/B **truly exist and belong to their respective owners**, foreign-access outcomes reflect the **right authorization policy**, and every untested case is marked **INCOMPLETE/NOT_TESTED**. No production access or real user data is required.

## 21. Two-Account Horizontal Authorization Testing Checklist

### A. Authorization and preparation

- [ ] Tested only on owner-approved lab/staging with exact host/path/method?
- [ ] Zero real user accounts, tokens, or order data used?
- [ ] Read the business authorization contract and valid exceptions?
- [ ] Distinguished ownership, tenant isolation, and role/function access?
- [ ] Health/build identity endpoint and method to verify real deployment available?
- [ ] Synthetic test fixtures, owners, and reset/cleanup procedure in place?
- [ ] For write tests, side effects controlled with proper rollback?
- [ ] Stop policy defined for leaked real data, rate limits/5xx, or unhealthy app?

### B. Two accounts and login sessions

- [ ] Are Alice and Bob **two distinct principals**?
- [ ] Do Alice and Bob share the **same role** granting access to the same function?
- [ ] Does the main exercise use the **same tenant** to isolate owner-level access?
- [ ] Are both sessions/tokens/cookie jars independent and unmixed?
- [ ] Does Alice's auth canary return the expected subject/role/tenant?
- [ ] Does Bob's auth canary return the expected subject/role/tenant?
- [ ] Avoiding treating mere presence of a header token as proof of valid session?
- [ ] Avoiding auto-following login redirects and grading `200 HTML` as success?
- [ ] Do test credentials have TTLs and get revoked per policy?

### C. Fixtures and positive controls

- [ ] Does ORDER-A genuinely exist and belong to Alice?
- [ ] Does ORDER-B genuinely exist and belong to Bob?
- [ ] Does Alice GET ORDER-A return right status, Content-Type, schema, and owner?
- [ ] Does Bob GET ORDER-B return right status, Content-Type, schema, and owner?
- [ ] Verified exact build/API version without reading stale responses/cache?
- [ ] Seed/transaction committed and visible via API?
- [ ] Avoiding treating `404` on a missing object as a negative authorization PASS?
- [ ] Fixtures carry a run ID, reset logic, and avoid colliding with other tests?

### D. Negative authorization checks

- [ ] Alice GET ORDER-B denied with no B data exposed?
- [ ] Bob GET ORDER-A denied with no A data exposed?
- [ ] Status `403/404` evaluated against contract rather than arbitrary assumption?
- [ ] Response body/headers/error messages leak no owner/PII/unauthorized metadata?
- [ ] `GET /api/orders` list exposes no other users' objects?
- [ ] Distinct routes (list/detail/download/batch) checked separately when in scope?
- [ ] ID parameters in path/query/body/nested fields accurately identified?
- [ ] Untested GraphQL operations/fields or WebSocket messages marked NOT_TESTED?
- [ ] Negative tests free from distortion by `401`/redirect/`5xx`/`429`?
- [ ] Monitored server-side side effects when testing synthetic data writes?
- [ ] After PATCH, verified data remained unchanged post-denial?

### E. ZAP, Burp, and evidence

- [ ] Proxy listener and target app ports clearly distinguished?
- [ ] Verified real requests passed through the proxy (if used) via History/marker?
- [ ] Context/Scope restricted to authorized URLs, excluding IdP/CDN from active scope?
- [ ] HTTP request ID, method, actor, response status, and schema recorded?
- [ ] Raw tokens/cookies/PII kept out of PRs and open wikis?
- [ ] Both redacted summary and restricted raw evidence reference saved?
- [ ] Not calling ZAP/Burp Sites tree a passed security check?
- [ ] Not treating "0 alerts" as proof BOLA does not exist?
- [ ] Passive observation distinguished from active testing per permission?
- [ ] HTTPS CA trusted only inside lab profile when needed, without disabling TLS globally?

### F. Source inspection and remediation

- [ ] Traced controller → service → repository → response?
- [ ] Principal taken from verified authentication, never trusting client `ownerId`?
- [ ] Guard compares object owner/tenant against principal per business policy?
- [ ] Guard applied across list/detail/write/download as required?
- [ ] Checked service/ORM/filter policies before concluding a Semgrep alert is true positive?
- [ ] CodeQL extraction/module coverage verified before interpreting an empty report?
- [ ] Rule false positives separated from invalid tests/coverage gaps?
- [ ] Fixes include two-account regression tests, both positive and negative?
- [ ] Fixed build verified at runtime, not just upon PR merge?
- [ ] Checked side effects/cache/races when data security may depend on them?

### G. CI/CD and outcome evaluation

- [ ] Source commit, build artifact digest, and observed deployment match?
- [ ] Data seeding and auth canaries complete **before** authorization tests?
- [ ] CI runners avoid unisolated shared mutable fixtures?
- [ ] Test runner asserts contract invariants rather than just non-200?
- [ ] Separate statuses kept for execution, validity, findings, and policy gate?
- [ ] INVALID_AUTH/FIXTURE/TARGET never silently converted into PASS?
- [ ] Every untested method/role/tenant marked NOT_TESTED/INCOMPLETE?
- [ ] Action plan triggered on confirmed findings with risk/severity/confidence review?
- [ ] Scanner failures/missing reports never substituted with 0 findings?
- [ ] Cleanup/TTL sweeper and postflight health handle crashed/canceled runners?
- [ ] Least-privilege controls enforced on CI secrets, network egress, and artifact storage?
- [ ] Conclusion scope strictly covers only the security invariants actually tested?

## 22. Conclusion

**Testing horizontal authorization with two test accounts** is an essential exercise to distinguish **"authenticated"** from **"authorized to access the right object."** With Alice and Bob sharing the **same role and same tenant yet owning different resources**, testers must prove each can read **their own order** before attempting **the other user's order**. Both positive controls are not optional extras: they are preconditions for making a `403/404` negative test response meaningful.

A trustworthy test looks beyond HTTP status codes. It verifies **principal, role, tenant, fixture, method/route/version, exact deployment, Content-Type/schema, zero data disclosure, and zero side effects**. A `404` from a missing object, `401` from an expired token, or `302→200` login HTML are **invalid tests/coverage gaps**, not proof of proper object protection. For write actions, read back state or inspect downstream systems capable of side effects instead of awarding PASS solely on an error status.

**ZAP and Burp Suite** assist with inspecting HTTP requests/responses; **Semgrep and CodeQL** help locate call paths or rules worth inspecting in source. Still, neither tool group replaces the business authorization oracle. Best outcomes combine **source review, two independent test accounts, synthetic fixtures with explicit ownership, and runtime assertions** against the exact build, pairing protected raw evidence with an auditable sanitized summary.

When integrating checks into **CI/CD**, enforce the order build → deploy → seed data → auth canaries → positive/negative authorization → postflight → cleanup, and keep unmet preconditions in **INCOMPLETE/NOT_TESTED**. A report explicitly stating limits and missing coverage helps DevSecOps respond far more accurately than claiming "zero bugs" just because scanners emitted no alerts. The exercise succeeds when the team **proves object-level access control with reproducible evidence**, not when many IDs were probed or many HTTP requests were sent.
