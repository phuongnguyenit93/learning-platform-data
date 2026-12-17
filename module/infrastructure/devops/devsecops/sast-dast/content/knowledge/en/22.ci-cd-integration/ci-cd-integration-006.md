# Waiting for Application Readiness, Seeding Data, and Verifying Login Before DAST

A CI/CD job just deployed staging for a Spring Boot application, slept for a fixed 20 seconds, and launched **OWASP ZAP**. The report showed “0 high alerts”. Yet migrations had not finished; the scanner saw only the login page, and both test accounts plus private documents did not exist yet. On another run, `GET /health` returned `200 OK` while the order-processing API still could not reach its message broker. Such scans can **miss the very code and permissions the team intended to test**, turning dashboards “green” with zero real security evidence.

This lesson belongs to the **CI/CD Integration** chapter of the **DEVSECOPS_SAST_DAST** module. The goal is building a reliable precondition chain before **Dynamic Application Security Testing (DAST)**: verify the exact deployed build, **poll readiness with a deadline**, **seed and verify test fixtures**, **log in with test accounts**, verify **identities/roles/tenants** and **protected routes** through the exact session ZAP uses, and only then let the scanner run. This workflow complements SAST from **Semgrep/CodeQL**: SAST inspects code, whereas DAST verifies the behavior of the **actual running application**.

> **Safety scope:** All examples use synthetic hosts and accounts on authorized staging/preview environments. Never seed test data or run active scans against production, never use real user credentials, never embed tokens/cookies/PII in reports, and never trigger out-of-sandbox mutating side effects. Scanners require host allowlists, workload caps, and cleanup.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **liveness, startup, readiness, functional readiness, and DAST readiness**.
2. Design **bounded polling** loops instead of `sleep 30`, inspecting response bodies, status codes, build versions, and terminal errors.
3. Verify the build reached by the scanner matches the expected commit/artifact/digest, even across ingress and proxies.
4. Seed **deterministic, idempotent, isolated, observable, recoverable** fixtures with users, roles, tenants, objects, and grants.
5. Verify schema migrations, async workers, search indexes, and data state via **readback**.
6. Verify login beyond HTTP `200`/`302` or cookies by checking `whoami` and protected canaries.
7. Isolate tokens, cookie jars, and CSRF tokens per user, preventing negative BOLA tests from turning into a user reading their own data.
8. Configure ZAP Contexts, authentication methods, session handling, logged-in/logged-out indicators, and authorized routes.
9. Design **fail-closed** CI/CD: missing readiness, seeding, authentication, or scan coverage must never turn into `DAST_PASS`.
10. Store evidence, handle flaky tests, and clean up test data without destroying audit trails.

## 2. Why Do DAST Preconditions Matter?

DAST sends requests to a running application. If the target is unready, the tool cannot distinguish an app bug, infrastructure outage, missing data, or security flaw unless the pipeline checks these preconditions separately.

| Pre-Scan Failure | What the Scanner Sees | False Conclusion If Counting Alerts Alone |
|---|---|---|
| Server/ingress not yet accepting traffic | `ECONNREFUSED`, `502/503` | “0 vulnerabilities”, despite zero valid responses |
| Database not migrated | HTTP `500` or empty business data | Mistaking schema errors for validation controls |
| Scanning stale deployment | Old endpoints/vulnerabilities | Assuming the fix failed |
| API redirects to login page | HTTP `200` HTML | Assuming authenticated API was tested |
| User A lost token | Every cross-owner request returns `401` | Assuming BOLA is fixed |
| Seeded wrong ID for Bình's document | `404` on nonexistent object | Assuming authorization denied access |
| Two users seeded in different tenants without a same-tenant pair | Cross-tenant deny | Missing same-tenant horizontal BOLA |
| ZAP uses a single admin token | Reads every object | Fails to test regular-user privileges |
| Async worker not done processing | API returns `202` then empty search | Missing target routes/flows |
| Active scan deletes test data | Later tests return `404` | False negatives and side effects |

**Principle:** DAST finding “nothing” is meaningful only after proving it **traversed the right path, reached the right state, and used the right identity and inputs**.

### 2.1. SAST and DAST Have Different Preconditions

SAST needs the right repository revision, source scope, language extractors, rule packs, and result integrity. DAST needs everything tied to runtime: deployment, ingress, auth, data fixtures, browser/JS assets, backends, and scanner contexts. **`Semgrep/CodeQL PASS` does not make the application ready**, and **`ZAP exit code 0` does not prove coverage**.

### 2.2. Precondition Chain

```mermaid
flowchart TD
    A["Build artifact\ncommit + digest"] --> B["Deploy preview/staging"]
    B --> C["Rollout + ingress readiness\nTLS/DNS/routing"]
    C --> D["Application readiness\nhealth + functional canary"]
    D --> E["Schema migration\nrequired dependencies"]
    E --> F["Seed deterministic fixtures\nroles, tenants, objects"]
    F --> G["Readback/consistency checks"]
    G --> H["Create isolated test sessions"]
    H --> I["Verify identity + protected\npositive/negative controls"]
    I --> J["Configure ZAP Context/auth"]
    J --> K["Probe protected request\nthrough ZAP session"]
    K --> L["Check safe scope + API inventory"]
    L --> M["Run DAST and record coverage"]
    M --> N["Cleanup + redacted evidence\nsecurity quality gate"]
```

Every step requires explicit **PASS/FAIL criteria**, not blind command execution ignoring exit codes.

## 3. Five Readiness Levels Never to Confuse

### 3.1. Liveness: Process Is Alive

Liveness answers whether the process is running. For example, Spring Boot Actuator exposes `/actuator/health/liveness` when configured. Liveness does not prove the database migrated, users/roles exist, or test APIs work.

### 3.2. Startup: Initialization Reached the Needed Threshold

Kubernetes provides startup probes so slow-starting containers are not killed prematurely by liveness probes. Startup probes neither seed test data nor confirm auth works.

### 3.3. Readiness: Instance Can Serve Traffic

Readiness probes decide whether a pod joins service endpoints. A readiness endpoint may check only minimal dependencies per policy, **not necessarily all business flows**. Never pack flaky downstream dependencies into liveness to avoid restart loops.

### 3.4. Functional Readiness: Flows Under Test Actually Work

For example, `GET /api/qa/status` or a protected read endpoint proves schemas, databases, routers, policies, and required services work on this build. Flows involving queue workers or search indexes need business-accurate canaries.

### 3.5. DAST Readiness: Identities, Fixtures, and Scanner Are Ready

Requires **data with accurate owners/tenants**, valid auth sessions, passing protected requests, denial of cross-owner reads, and ZAP wired to that exact Context.

| Level | Signal | What Remains Unproven |
|---|---|---|
| Liveness | `200/UP` on health | DB, auth, business flows |
| Startup | Startup probe passes | Readiness/fixtures |
| Readiness | Kubernetes/Actuator ready | Seeded data and scanner credentials |
| Functional readiness | Business canary returns expected marker | Proper identity inside ZAP |
| DAST readiness | `whoami` + protected route via scanner, valid scope | Zero vulnerabilities; only ready to scan |

## 4. Exact Artifact, Exact Environment, and Final Target

A preview host may still route to an old replica during a rolling update; a CDN or service worker can serve an old JS bundle even after the backend updated. DAST needs a **target contract**:

```yaml
target:
  serviceKey: svc-document-api
  environment: preview
  origin: https://preview-427.example.test
  sourceCommit: abc1234
  artifactBuildId: preview-427
  containerDigest: sha256:illustrative-not-real
  expectedSchemaVersion: schema-427
  featureFlagProfile: dast-staging
```

This is synthetic data. `buildId` and digest should come from trusted build-registry/deployment metadata, never from a client-supplied parameter.

### 4.1. Check the Exact Path ZAP Will Call

```text
ZAP runner
  → DNS / HTTPS certificate
  → ingress / API gateway
  → load balancer / service mesh
  → application replicas
  → database / cache / broker / identity provider
```

Probing a pod on `localhost` can PASS while HTTPS ingress, redirects, cookie domains, or gateway routes are broken. Test the **final public/staging path** the scanner uses, while keeping sensitive internal health endpoints out of public exposure. Pair deployment metadata with protected business canaries.

### 4.2. Avoid Stale Proxy Caching

A `GET /health` response may be cached inappropriately by proxies. For build canaries, emit `Cache-Control: no-store` where possible and hit the real origin. During rolling deployments, confirm desired replicas/revisions/digests converged before validating through ingress.

### 4.3. Wrong Build Is a Critical Precondition Failure

If the pipeline intends to test commit `abc1234` while the backend serves `old123`, do not proceed and conclude the PR patch passed or failed. Return **`WRONG_BUILD`** and preserve routing/artifact provenance diagnostics.

## 5. Why `sleep N` Is Insufficient

Startup latency varies: image pulls, DB migrations, warm caches, queue backlogs, cluster scaling, and DNS fluctuate. `sleep 20` can be either too short or wasteful. Simply waiting **verifies zero conditions**.

### 5.1. Bounded Polling

A proper waiter implements:

1. Overall deadline, e.g., 2 minutes per staging policy.
2. Per-request timeout, e.g., 3 seconds or remaining time.
3. Bounded backoff with slight jitter to avoid thundering herds.
4. Separation of retryable errors (startup connection refused, transient `502/503`) from terminal errors (host outside allowlist, invalid TLS, wrong build post-rollout, broken auth endpoint).
5. Verification of response body, `Content-Type`, and build ID—not HTTP `200` alone.
6. **Read-only** endpoints only; never retry unsafe mutations.
7. Monotonic clock for elapsed tracking.
8. Logging attempts, elapsed time, and response category—**never tokens, cookies, or raw private bodies**.
9. Failing with a meaningful status code on timeout.
10. Never passing `--insecure` or disabling TLS validation to “get past” certificate errors.

### 5.2. Pseudocode

```text
deadline = monotonicNow() + maxWait

while monotonicNow() < deadline:
    response = GET readinessCanary within perRequestTimeout

    if response proves expected build and readiness:
        return READY

    if response signals unsafe target or terminal misconfiguration:
        return PRECONDITION_FAILED

    sleep boundedBackoffWithJitter()

return READY_TIMEOUT
```

**Distinction:** `503` during startup is retryable; `200` returning HTML login instead of the JSON canary indicates a flow error and must not PASS.

## 6. Node.js Readiness Polling Example (Authorized Environments Only)

Example for Node.js 20+ using `fetch` and `AbortSignal.timeout`. This script does not replace migration, seeding, or auth verification.

```javascript
// ci/wait-readiness.mjs — illustrative example; adapt allowlist per environment.
import { performance } from "node:perf_hooks";

const origin = process.env.DAST_TARGET_ORIGIN;
const expectedBuild = process.env.EXPECTED_BUILD_ID;
const deadlineMs = 120_000;
const requestTimeoutMs = 4_000;

if (!origin || !expectedBuild) {
  throw new Error("Missing DAST_TARGET_ORIGIN / EXPECTED_BUILD_ID");
}
const u = new URL(origin);
if (u.protocol !== "https:" ||
    !u.hostname.endsWith(".example.test")) {
  throw new Error("Target outside approved staging scope");
}
const endpoint = new URL("/internal/qa-readiness", u).toString();

const start = performance.now();
let attempt = 0;

while (performance.now() - start < deadlineMs) {
  ++attempt;
  const remaining = deadlineMs - (performance.now() - start);
  const timeout = Math.max(1, Math.min(requestTimeoutMs, remaining));
  try {
    const response = await fetch(endpoint, {
      method: "GET",
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.timeout(timeout)
    });

    if (response.status === 401 || response.status === 403 ||
        (response.status >= 300 && response.status < 400)) {
      throw new Error("TERMINAL: unexpected auth or redirect");
    }
    if (response.status === 200) {
      const type = response.headers.get("content-type") || "";
      if (!type.includes("application/json")) {
        throw new Error("TERMINAL: readiness response not JSON");
      }
      const body = await response.json();
      if (body.ready === true && body.buildId === expectedBuild) {
        console.log("Readiness verified; attempts:", attempt);
        process.exit(0);
      }
      if (body.ready === true && body.buildId !== expectedBuild) {
        throw new Error("TERMINAL: wrong application build");
      }
    } else if (![429, 502, 503, 504].includes(response.status)) {
      throw new Error("TERMINAL: unexpected HTTP status");
    }
  } catch (error) {
    if (String(error.message).startsWith("TERMINAL:")) throw error;
    // Startup connection errors or request timeouts may be retried.
    console.log("Readiness retry attempt:", attempt);
  }

  const left = deadlineMs - (performance.now() - start);
  if (left <= 0) break;
  const backoff = Math.min(5_000, 500 * (2 ** Math.min(attempt, 4)));
  const jitter = Math.floor(Math.random() * 200);
  await new Promise(resolve =>
    setTimeout(resolve, Math.min(left, backoff + jitter)));
}
throw new Error("READY_TIMEOUT for staging build");
```

**Limits:** The endpoint is an example that must be implemented. Hostname suffix checks here are illustrative controls; production pipelines need anti-redirect/DNS-rebinding policies and credential protection if origins come from untrusted PRs. During rolling deploys, build mismatches may wait for orchestrator rollout completion before turning terminal. Network/TLS errors should be classified cleanly rather than retrying a bad certificate until timeout. Verifying health + build **still does not** mean DAST-ready.

## 7. Spring Boot Actuator and Kubernetes

### 7.1. Actuator Readiness

With Spring Boot Actuator availability probes enabled for your version:

```text
/actuator/health/liveness
/actuator/health/readiness
```

Illustrative configuration:

```properties
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
```

Exact paths and health groups depend on version, management port, security filters, and proxies. Never expose DB hosts, stack traces, or internal credentials via public health details.

### 7.2. Kubernetes Probes

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: document-api
  template:
    metadata:
      labels:
        app: document-api
    spec:
      containers:
        - name: app
          image: registry.example.test/document-api@sha256:REPLACE_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 40
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
```

This is an illustrative fragment omitting resource requests/limits, RBAC, security contexts, secrets, and real image digests. Passing probes neither seeds users nor ensures ZAP login. `kubectl rollout status` confirms orchestrator rollout state only—**not readiness of every security flow**.

### 7.3. Two Gates to Separate

```text
Infrastructure gate:
  desired/available replicas, ingress, TLS, DNS, build digest.

Application security preflight:
  schema/migration, functional canary, seed, identity, ZAP context.
```

Making `readinessProbe` overly complex can cause outages when downstream dependencies wobble; design probes around real availability, then add a **CI functional canary** for DAST.

## 8. Migrations and Dependencies: Health Can Be “False Green”

A DAST workflow relies on multiple dependencies:

- **Database:** connection succeeds yet schema migrations do not match the build.
- **Cache:** stale sessions/permissions or leftover data from earlier runs.
- **Search index:** document saved in DB yet absent from search results.
- **Queue/broker:** message enqueued yet worker has not processed it.
- **Identity provider:** login returns a token with mismatched issuer/audience/roles.
- **Frontend assets:** new backend paired with cached older JS bundles.
- **Feature flags:** security path enabled on one replica yet disabled on another.

### 8.1. Read-Only Functional Canary

Example:

```http
GET /internal/qa-readiness HTTP/1.1
Host: preview-427.example.test
Accept: application/json
Cache-Control: no-cache
```

Hypothetical response:

```json
{
  "ready": true,
  "buildId": "preview-427",
  "schemaVersion": "schema-427",
  "capabilities": {
    "documentRead": true,
    "documentWriteSandbox": true,
    "testIdentityConfigured": true
  }
}
```

Internal endpoints must be protected and expose minimal metadata. Never trust a client-sent `X-Environment` header to enable privileged seed routes. You can substitute deployment metadata plus protected API checks to avoid baking QA status endpoints into production artifacts.

### 8.2. Readback at the Actual Test Layer

If DAST tests a search endpoint, verifying the DB row exists is insufficient—wait for the index. If testing async mutations, never treat `HTTP 202 Accepted` as completed side effects. Use bounded polling for final state with a cutoff and clear `FIXTURE_NOT_READY` status.

## 9. Designing Fixtures for BOLA, BFLA, BOPLA, and Dynamic Data

A security dataset needs more than an admin user and one sample item. It needs **positive controls** and **negative controls** aligned with real permissions.

### 9.1. Identities

| Account Alias | Role | Tenant | Purpose |
|---|---|---|---|
| `qa-an` | VIEWER | Alpha | Reads own objects; tests cross-owner |
| `qa-binh` | VIEWER | Alpha | Owns separate private objects |
| `qa-chi` | VIEWER | Beta | Cross-tenant isolation |
| `qa-editor-an` | EDITOR | Alpha | Legitimate mutations |
| `qa-admin-alpha` | TENANT_ADMIN | Alpha | Function-level policy |
| `anonymous` | — | — | Authentication boundary |

### 9.2. Objects and Permissions

| Fixture | Owner / Tenant | Policy | Marker |
|---|---|---|---|
| `doc-an-427` | An / Alpha | Private | `AN_ONLY_427` |
| `doc-binh-427` | Bình / Alpha | Private | `BINH_ONLY_427` |
| `doc-chi-427` | Chi / Beta | Private | `CHI_ONLY_427` |
| `doc-binh-shared-427` | Bình / Alpha | READ grant to An | `SHARED_READ_427` |
| `doc-public-427` | Public per policy | Public read | `PUBLIC_427` |

**Having A and B with the same role inside the same tenant is mandatory**, because testing only across tenants can pass tenant filters while missing intra-tenant horizontal BOLA.

### 9.3. Data for Mutations and Input Validation

- An object an editor is allowed to rename, carrying `version`/`updatedAt` to detect side effects.
- Another editor's object expecting DENY + zero side effects.
- A READ share grant verifying no self-escalation to EDIT or SHARE.
- Sensitive fields like `privateNote` or fake owner email to test property-level access.
- Text containing Unicode and harmless HTML markers to check encoding/rendering.
- A nonexistent object ID to distinguish missing data from policy denials.
- Async job fixtures or event markers if services use queues/workers.

Never seed real payment/email data or trigger third parties; lock outbound network side effects per test environment.

## 10. Five Properties of a Proper Seed Job

**Deterministic:** Identical fixture specs/versions and run namespaces create consistent object structures/relationships. If IDs are randomized, emit a manifest mapping test aliases to real IDs.

**Idempotent:** Retrying a seed must not duplicate accounts, grants, or documents. Use unique test keys, upserts, or `Idempotency-Key` where supported instead of blindly retrying `POST`.

**Isolated:** Each preview/CI run gets its own namespace so jobs never overwrite each other. On shared staging, enforce locks/TTLs and never share mutable objects across runs.

**Observable:** Seeding returns counts/fixture IDs, yet readback verifies owners, tenants, grants, and markers. A `201` or “created 5 rows” does not prove permissions are right.

**Recoverable:** Cleanup deletes only this job's run namespace; track owners, TTLs, rollbacks, and cleanup failures. Never wipe the entire staging database to “clean up”.

```mermaid
flowchart TD
    A["CI runNamespace + fixture version"] --> B["Trusted provisioner"]
    B --> C["Create/upsert test identities"]
    C --> D["Create tenants/roles/objects/grants"]
    D --> E["Wait bounded consistency"]
    E --> F["Readback exact data + policy"]
    F --> G{"Fixture invariant PASS?"}
    G -->|"No"| H["SEED_INVALID\nabort DAST"]
    G -->|"Yes"| I["Redacted fixture manifest"]
    I --> J["DAST tests"]
    J --> K["Restore/cleanup runNamespace"]
```

### 10.1. Seeding Is Not a Public Admin Backdoor

The provisioner holds higher privileges than the scanner, so it must:

- Use a least-privilege, short-TTL identity backed by a secret store and audit logging.
- Run only in staging/previews verified server-side.
- Enforce tenant/namespace bounds and resource quotas.
- Never expose public or unauthenticated seed endpoints in production.
- Never pass provisioner tokens to ZAP instead of VIEWER tokens.
- Separate provisioners, scanner users, and CI metadata readers.
- Bound retries, enforce idempotency, clean up, and support revocation.

### 10.2. Seed via SQL or Application API?

Seeding via application APIs exercises real validation and hooks, yet can be slow or struggle with edge states. Direct database fixtures are fast yet bypass business events and derived indexes. Either way, **perform readback through the same flow DAST uses**; for search tests wait for the search index, and for mutations verify service policies and worker states.

## 11. Sample Test-Data Manifest

```yaml
fixture:
  schema: dast-fixture/v3
  runNamespace: ci-427
  environment: preview-427
  fixtureVersion: authorization-v3
  principals:
    - alias: qa-an
      role: VIEWER
      tenant: Alpha
    - alias: qa-binh
      role: VIEWER
      tenant: Alpha
    - alias: qa-chi
      role: VIEWER
      tenant: Beta
  objects:
    - alias: ownAn
      id: doc-an-427
      owner: qa-an
      tenant: Alpha
      marker: AN_ONLY_427
    - alias: ownBinh
      id: doc-binh-427
      owner: qa-binh
      tenant: Alpha
      marker: BINH_ONLY_427
    - alias: sharedBinhToAn
      id: doc-binh-shared-427
      owner: qa-binh
      tenant: Alpha
      grants:
        - target: qa-an
          permission: READ
      marker: SHARED_READ_427
  expectedSchema: schema-427
  cleanupOwner: ci-run-427
```

**This is an illustrative contract**, holding zero tokens or passwords. Real systems must verify objects/grants against the server rather than trusting self-declared manifests as permission proof.

### 11.1. Do Not Count Rows Alone

If tests expect `doc-binh-427` while seeding created `doc-binh-428`, An querying the old ID gets `404`, and the pipeline can misread that as fixed BOLA. **Bình must be able to read the exact same ID used in negative cases**; that positive control proves the object exists.

### 11.2. Eventual Consistency

For queues, search, and workers, a `202` seed response means only accepted. Poll final state within bounds against the exact projection/index the scanner will hit. On timeout, return `FIXTURE_NOT_READY`, never `DENY_CORRECT`.

## 12. Verifying Login: Cookies or HTTP 200 Are Not Enough

An app can issue an **anonymous session** and `JSESSIONID` cookie on `GET /login` without an authenticated user. Both login success and failure can return `302`; JSON/GraphQL auth errors can return HTTP `200`.

| Observation | Why Insufficient | What Else Is Needed |
|---|---|---|
| Login POST `302` | Might redirect to `/login?error` | Verify final path and protected resource |
| Login POST `200` | Might be form error or JSON error | Parse body/identity |
| `Set-Cookie: JSESSIONID` present | Anonymous sessions also get cookies | Call protected operation |
| Bearer token present | Token may have wrong issuer/audience/expiry | Server-side `whoami` + role |
| ZAP says “authenticated” | Indicator regex might be wrong | Probe using ZAP's actual session |
| `/api/me` returns right user | Strong identity check | Test permissions on owned object |
| User A reads own doc with marker | Confirms protected behavior | Confirm cannot read B's private object |

### 12.1. Login Success Conditions

```text
authenticatedAs(userA) when:
  - token/session is valid per server
  - whoami returns userA's subject/role/tenant
  - userA reads own private fixture (positive control)
  - anonymous is denied from private fixture
  - userA cannot read userB's private fixture per policy
  - requests actually hit the right app/build without redirecting to login
```

**Never count false denials** caused by expired tokens as proof of working object authorization. If both A→A and B→B return `401`, emit **`AUTH_NOT_VERIFIED`**.

## 13. Form Login, Session Fixation, and CSRF

### 13.1. Typical Flow

With Spring Security form login:

1. `GET` login page to obtain form/CSRF token if CSRF is enabled.
2. Create an **isolated cookie jar per test user**.
3. `POST` to exact `loginProcessingUrl` with username/password parameter names.
4. Follow controlled redirects and update cookies post-login.
5. Verify principal via `whoami` and a protected canary.
6. For state-changing requests, include the matching user/session CSRF token if required.

```text
GET /login:
  200 HTML + anonymous session cookie + CSRF token

POST /login:
  302 /app + possibly new session ID (session fixation protection)

GET /api/me with updated cookie:
  200 subjectAlias=qa-an
```

If the scanner keeps only the pre-login cookie, protected requests stay anonymous. An `HttpOnly` cookie is still sent automatically by HTTP clients/browsers even though JS cannot read it; `Secure` requires HTTPS, and `SameSite`/Domain/Path affect routing. Do not disable TLS or CSRF in staging just to make scanners run if doing so diverges from production behavior.

### 13.2. Independent Session Jars

```text
qa-an   → Session-A / CookieJar-A / CSRF-A
qa-binh → Session-B / CookieJar-B / CSRF-B
qa-chi  → Session-C / CookieJar-C / CSRF-C
```

Sharing a single global cookie jar between A and B easily turns A→B tests into “B reading B's data”. Never rely on user labels in test code; **verify the subject server-side** before using a session.

### 13.3. Bearer/JWT/OIDC

For API tokens:

- Issuer, audience, subject, expiry, scopes, roles, and tenant memberships must match.
- Fetch short-TTL tokens from a secret manager or test identity provider; never hardcode in YAML/Git.
- Provisioner/admin tokens must never stand in for viewer users.
- If a token expires mid-ZAP scan, refresh/reauth per policy and log any period with missing coverage.
- Never mint self-signed test JWTs accepted by staging if that bypasses real production auth controls.

### 13.4. GraphQL Login Errors

HTTP `200` can still contain:

```json
{
  "errors": [
    {
      "message": "Authentication failed",
      "extensions": { "code": "UNAUTHENTICATED" }
    }
  ]
}
```

Inspect `data`, `errors`, error codes/paths, and identity canaries rather than concluding success from HTTP status codes.

## 14. Pre-DAST Authorization Check: Positive and Negative Controls Together

Calling `/api/me` and seeing `qa-an` logged in does not prove seeded data is right. A useful preflight pairs an **exact matrix** of test user, object, policy, and marker.

| ID | Principal | Fixture | Expected | Goal |
|---|---|---|---|---|
| `PF-01` | An | `/api/me` | subject An, role VIEWER, tenant Alpha | Identity |
| `PF-02` | Bình | `/api/me` | subject Bình, role VIEWER, tenant Alpha | Session isolation |
| `PF-03` | An | `doc-an-427` | ALLOW + `AN_ONLY_427` | Positive A |
| `PF-04` | Bình | `doc-binh-427` | ALLOW + `BINH_ONLY_427` | Positive B |
| `PF-05` | An | `doc-binh-427` | DENY, zero `BINH_ONLY_427` leak | Same-tenant BOLA |
| `PF-06` | Bình | `doc-an-427` | DENY, zero `AN_ONLY_427` leak | Reverse check |
| `PF-07` | An | `doc-chi-427` | DENY cross-tenant | Tenant isolation |
| `PF-08` | An | `doc-binh-shared-427` | ALLOW READ | Avoid false positives on valid shares |
| `PF-09` | An | PATCH shared READ | DENY + no side effect | BFLA/BOLA |
| `PF-10` | Anonymous | `doc-an-427` | DENY | Authentication |
| `PF-11` | An | Nonexistent ID | `NOT_FOUND` | Data-existence control |
| `PF-12` | Editor with grant | Editable object | ALLOW UPDATE | Positive mutation |

Never mark `PF-05` PASS simply for HTTP `401`: **An might be logged out**. Likewise never mark PASS when `PF-04` fails `404`, since Bình's document may **not exist**.

### 14.1. Preflight Conclusion Table

| A→A | B→B | A→B | Conclusion |
|---|---|---|---|
| PASS | PASS | DENY per policy | Controls satisfied for this scenario |
| `401` | `401` | `401` | `AUTH_NOT_VERIFIED` |
| PASS | `404` | `404` | `SEED_INVALID` or wrong ID |
| PASS | PASS | Private B data returned | `FAIL_SECURITY_CANDIDATE` |
| PASS | PASS | `500` | `INCONCLUSIVE_RUNTIME` |
| PASS | PASS | Timeout | `INCONCLUSIVE` |

A genuine security failure spotted during preflight must be recorded rather than hidden under “fixture setup”. If A/B identities and fixtures are verified yet A reads B's private data against policy, that is a **finding candidate** requiring triage.

## 15. Playwright Two-Account API Preflight Example

The snippet below uses Playwright Test's `APIRequestContext` and QA tokens via env vars. This depicts a **hypothetical** API/contract and uses zero production credentials.

```javascript
import { test, expect } from "@playwright/test";

const origin = process.env.DAST_TARGET_ORIGIN;
const anToken = process.env.QA_AN_TOKEN;
const binhToken = process.env.QA_BINH_TOKEN;

async function apiGet(request, token, path) {
  return request.get(new URL(path, origin).toString(), {
    headers: { Authorization: "Bearer " + token },
    maxRedirects: 0
  });
}

test("DAST auth and fixture preconditions", async ({ request }) => {
  expect(origin).toBeTruthy();
  expect(anToken).toBeTruthy();
  expect(binhToken).toBeTruthy();

  const meA = await apiGet(request, anToken, "/api/me");
  const meB = await apiGet(request, binhToken, "/api/me");
  expect(meA.status()).toBe(200);
  expect(meB.status()).toBe(200);

  const identityA = await meA.json();
  const identityB = await meB.json();
  expect(identityA.subjectAlias).toBe("qa-an");
  expect(identityB.subjectAlias).toBe("qa-binh");
  expect(identityA.role).toBe("VIEWER");
  expect(identityB.role).toBe("VIEWER");
  expect(identityA.tenantAlias).toBe("Alpha");
  expect(identityB.tenantAlias).toBe("Alpha");

  const ownA = await apiGet(request, anToken,
    "/api/documents/doc-an-427");
  const ownB = await apiGet(request, binhToken,
    "/api/documents/doc-binh-427");

  expect(ownA.status()).toBe(200);
  expect(ownB.status()).toBe(200);
  expect(await ownA.text()).toContain("AN_ONLY_427");
  expect(await ownB.text()).toContain("BINH_ONLY_427");

  const cross = await apiGet(request, anToken,
    "/api/documents/doc-binh-427");
  expect([403, 404]).toContain(cross.status());
  expect(await cross.text()).not.toContain("BINH_ONLY_427");
});
```

**Limits:** `403/404` reflects a hypothetical denial contract; GraphQL may return `data: null` with `errors` on HTTP `200`. This snippet omits Beta tenant pairs, shares, mutations, and per-operation checks. `maxRedirects: 0` stops confusing login redirects with API `200`s. With cookie form login, use isolated cookie jars instead of tokens. Never log `response.text()` with real data; use synthetic markers and emit redacted summaries only.

### 15.1. Auth Preflight Does Not Replace Security Tests

Once preflight verifies identities and fixtures, ZAP and regression tests still must exercise remaining routes, methods, fields, and inputs. **Being ready to test does not mean the application is safe.**

## 16. ZAP Context: The Scanner Must Use the Exact Verified Session

OWASP ZAP uses Contexts, Users, Authentication Methods, Session Management, logged-in/logged-out indicators, Replacers/scripts, and the Automation Framework depending on version and add-ons.

### 16.1. Sample Context Design

```text
Context: dast-preview-427
Allowed origin: https://preview-427.example.test

Included:
  /app/.*
  /api/.*
  /graphql

Active-scan restrictions:
  no /internal/qa/seed
  no real payment or outgoing notifications
  no destructive DELETE/SHARE/TRANSFER operations
  no unapproved GraphQL mutations

Users:
  qa-an, qa-binh, qa-chi, qa-editor-an

Authentication:
  approved form/JSON/script/browser method

Session:
  per-user cookie or bearer-token context

Verified signals:
  /api/me matches expected principal
  own private document marker is readable
  anonymous protected read is denied
```

**This is not runnable Automation Framework YAML**; it is a scope contract. Regexes/paths, auth methods, browser/script add-ons, and session settings must be tested against your pinned ZAP version. On `POST /graphql`, a URL regex cannot separate read queries from mutating operations sharing one endpoint; enforce separation via operations/test harnesses.

### 16.2. Probing ZAP's Own Session

Passing Playwright preflight **does not prove ZAP holds the same session**. After configuring ZAP:

1. Issue a protected request through ZAP as **User A**.
2. Verify `/api/me` subject is An and own marker A appears.
3. Issue a protected request as User B, verifying Bình and marker B.
4. Verify anonymous/logout indicators fire properly.
5. Check ZAP History/scope summary to confirm requests actually hit expected APIs/fields.
6. Inspect JSON/GraphQL error bodies, not status codes alone.
7. If refresh tokens/sessions exist, verify post-refresh.
8. Never let a **global Authorization header Replacer** inject an admin token across every user.

Without proof that ZAP protected requests act as the right test principals, report **`ZAP_SESSION_INVALID`/`AUTH_NOT_VERIFIED`**, even if a separate Playwright harness passed.

### 16.3. Logged-In and Logged-Out Indicators

A “Logout” string on a UI page might be cached or embedded in a public JS bundle. Better signals are protected markers or server-side subject aliases. In GraphQL, `HTTP 200` with `errors[].extensions.code=UNAUTHENTICATED` means **unauthenticated**. In form login, a `302` redirect to `/login?error` is not success.

### 16.4. Authentication Methods

| Method | Fits When | What to Verify |
|---|---|---|
| Form-based | Spring Security form login | GET CSRF, POST param names, redirects, cookies |
| JSON-based | REST token/session login | JSON error vs success, token TTL |
| Browser/script-based | SPAs / OIDC / multi-step flows | JS callbacks/redirects, exact user identity |
| Preauthenticated / test IdP | Controlled staging identity | Do not create an auth backdoor diverging from production |
| Bearer header | API/OAuth2 services | Issuer/audience/subject/scope, refresh |
| Cookie session | Browser apps | Path/Domain/SameSite/Secure/CSRF |
| GraphQL login | Auth-semantic operations | `data`/`errors` and follow-up protected call |

### 16.5. Authentication During Long Scans

If a token expires mid-ZAP scan, subsequent requests may return only `401`. Passing initial preflight **is not enough**. Ensure:

- Session TTL covers scan duration.
- Use reauthentication/renewal supported by the auth flow and ZAP.
- Probe protected canaries before major test groups or mid-scan where possible.
- Report counts of confirmed authenticated requests/operations vs logged-out segments.
- Cap login retries to avoid account lockouts.
- Preserve valid findings discovered before expiry while marking overall coverage incomplete.

## 17. Passive DAST, Active DAST, and API Regressions Have Different Scopes

| Testing Type | Contribution | Limitation |
|---|---|---|
| ZAP proxy/history | Observes HTTP requests/responses | Does not understand owner/tenant policy |
| Passive/baseline | Headers/cookies/error leakage | Does not actively prove BOLA |
| Bounded active scan | In-scope input fuzzing | Can cause side effects; unaware of business rules |
| OpenAPI/GraphQL import | Discovers operations/fields | Schemas lack accounts and grants |
| API integration/security tests | Compares expected vs actual per fixtures | Depends on accurate baselines and data |
| Playwright browser tests | SPAs, DOM sinks, user interactions | Does not cover every backend API path |
| Semgrep/CodeQL | Code sources/sinks/configs | Lacks runtime route/session proof |

**“ZAP 0 high alerts” does not equal full DAST coverage.** One `/graphql` URL covers many operations and fields; one `GET /api/documents/{id}` endpoint covers many caller/object relations.

### 17.1. Never Active-Scan Destructive Operations

Routes such as DELETE, share permissions, payments, fund transfers, external emails, bulk exports, or third-party webhooks do not belong in generic active fuzzing. To verify write authorization, run **isolated tests with dedicated fixtures**, before/after snapshots, cleanup/rollback, and workload caps.

## 18. Designing CI/CD Stages with Explicit Dependencies

```mermaid
flowchart TD
    A["PR / build"] --> B["SAST + build artifact\nSemgrep, CodeQL"]
    B --> C["Deploy staging/preview"]
    C --> D["Wait rollout + readiness\nverify build/schema"]
    D --> E["Seed and verify fixtures"]
    E --> F["Verify A/B user login\npositive/negative canaries"]
    F --> G["ZAP Context + identity probe\nsafe scope"]
    G --> H["DAST within approved budget"]
    H --> I["Result + coverage gate\nfindings/NOT_RUN"]
    I --> J["Cleanup + redacted artifacts"]
    D -.->|"Precondition failure"| K["INCONCLUSIVE_PRECONDITION\nabort scan"]
    E -.->|"Seed failure"| K
    F -.->|"Auth failure"| K
    G -.->|"ZAP session invalid"| K
    K --> J
```

Pipelines may use `continue-on-error` to gather diagnostics, yet **must never** convert a precondition failure into `PASS`. Only diagnostic/cleanup steps should use `always()`, while the DAST stage must depend strictly on all prior gates.

### 18.1. Stage Contracts

```text
build_and_sast:
  artifact digest + SAST findings + file/rule scope

deploy:
  environment + ingress + build identity

wait_readiness:
  rollout ready + functional canary + deadline

seed_and_verify:
  fixture version + actual owner/tenant/grant readback

auth_preflight:
  A/B principals + positive controls + policy negatives

zap_auth_probe:
  ZAP user sessions + protected canary success

run_dast:
  actual routes/operations + auth coverage + findings

quality_gate:
  independently evaluate execution, setup, coverage and security

cleanup:
  remove only runNamespace fixtures, revoke test sessions
```

## 19. GitHub Actions Workflow Skeleton

The example below uses GitHub Actions YAML structure, where `./ci/*.sh` are **hypothetical scripts** that the project must implement and test. The `.example.test` host is not a real target.

```yaml
name: Authorized staging DAST
on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  dast:
    runs-on: ubuntu-latest
    environment: staging-dast
    timeout-minutes: 30
    env:
      DAST_TARGET_ORIGIN: https://preview-427.example.test
      EXPECTED_BUILD_ID: preview-427

    steps:
      - uses: actions/checkout@v4

      - name: Deploy approved preview artifact
        run: ./ci/deploy-preview.sh

      - name: Wait for readiness and correct build
        run: node ./ci/wait-readiness.mjs

      - name: Seed deterministic QA data
        env:
          QA_PROVISIONER_TOKEN: ${{ secrets.QA_PROVISIONER_TOKEN }}
        run: ./ci/seed-fixtures.sh

      - name: Verify identities and protected objects
        env:
          QA_AN_TOKEN: ${{ secrets.QA_AN_TOKEN }}
          QA_BINH_TOKEN: ${{ secrets.QA_BINH_TOKEN }}
        run: npx playwright test tests/security/dast-preflight.spec.js

      - name: Configure ZAP and verify its auth sessions
        env:
          QA_AN_TOKEN: ${{ secrets.QA_AN_TOKEN }}
          QA_BINH_TOKEN: ${{ secrets.QA_BINH_TOKEN }}
        run: ./ci/configure-zap-and-probe-auth.sh

      - name: Run safe, authorized DAST
        run: ./ci/run-safe-dast.sh

      - name: Evaluate scan coverage and findings
        run: ./ci/evaluate-security-gate.sh

      - name: Cleanup only this CI run's test namespace
        if: always()
        env:
          QA_PROVISIONER_TOKEN: ${{ secrets.QA_PROVISIONER_TOKEN }}
        run: ./ci/cleanup-fixtures.sh

      - name: Publish redacted artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: dast-redacted-evidence
          path: artifacts/redacted/
```

**Implementation notes:** This skeleton omits script implementations, commit-SHA pinning for Actions, per-run URL/build ID generation, environment approvals, OIDC, and concurrency/retention policies. Real workflows must never expose credentials to fork/untrusted PRs, must pin tool versions, and must verify allowlisted targets. Runner cleanup **must never delete shared staging data via wildcards**.

## 20. Preventing Flaky Tests: Responsible Timeouts

| Step | When Retries Are Valid | When to Stop |
|---|---|---|
| Startup readiness | Transient `502/503` within deadline | Invalid TLS, wrong host/build |
| Schema readiness | Migration running and making progress | Migration failed/incompatible |
| Fixture readback | Eventual consistency in bounded window | Wrong owner/tenant/grant |
| Seed POST | Has idempotency key/upsert | Request causes duplicate side effects |
| Login | Bounded refresh/relogin | Wrong password, broken session policy |
| Cross-owner security | Never retry waiting for DENY | Private data leaked or `500` |
| Active mutations | Controlled transactions/idempotency | Double-submit causes damage |
| ZAP session | Valid reauth | Persistent session loss |
| DAST findings | **Never** “retry until 0 alerts” | Findings need triage |

### 20.1. Stage Budgets

```text
deploy timeout          : 8 minutes
readiness timeout       : 2 minutes
fixture seed            : 2 minutes
async consistency       : 1 minute
identity preflight      : 1 minute
ZAP session check       : 1 minute
DAST scan budget        : 10 minutes
cleanup                : 2 minutes
overall workflow        : 30 minutes
```

Figures are **examples only**. Choose budgets based on telemetry/SLOs and scope; never wait indefinitely or loop logins until account lockout.

## 21. Classifying Precondition Failures and Security Gate Verdicts

| Result | Meaning | DAST PASS? |
|---|---|---|
| `READY_FOR_DAST` | Preflight complete; scan can start | Not yet; only prepared |
| `WRONG_TARGET` | Out-of-scope URL / wrong app | No |
| `WRONG_BUILD` | Artifact differs from target build | No |
| `READY_TIMEOUT` | Health/functional readiness timed out | No |
| `SCHEMA_NOT_READY` | Migration/schema incompatible | No |
| `SEED_INVALID` | Fixture has wrong owner/tenant/grants/markers | No |
| `FIXTURE_NOT_READY` | Async/index incomplete | No |
| `AUTH_NOT_VERIFIED` | Could not prove principal/session | No |
| `ZAP_SESSION_INVALID` | ZAP has wrong/expired session | No |
| `SCOPE_MISMATCH` | Wrong route, operation, or host | No |
| `INCONCLUSIVE_COVERAGE` | Mandatory test/operation did not run | No |
| `SCAN_FAILED` | Tool crash / report parse error | No |
| `FAIL_SECURITY` | Security invariant violated | No |
| `PASS_WITH_APPROVED_EXCEPTIONS` | Existing risk with valid approval | Release per policy only |
| `PASS` | Preflight, scan coverage, and security gate all met | PASS within tested scope |

**Never merge `PRECONDITION_FAILED` with `FAIL_SECURITY`.** Test infrastructure failures are not app vulnerabilities, and vulnerabilities caught during preflight must not be disguised as infrastructure glitches.

### 21.1. Fail-Closed Pseudocode

```javascript
function evaluatePreflight(p) {
  if (!p.targetAllowlisted || !p.artifactVerified)
    return "WRONG_TARGET_OR_BUILD";

  if (!p.ready || !p.migrationsComplete)
    return "PRECONDITION_FAILED";

  if (!p.fixturesVerified || !p.correctGrants)
    return "SEED_INVALID";

  if (!p.harnessIdentityVerified || !p.zapIdentityVerified)
    return "AUTH_NOT_VERIFIED";

  if (p.verifiedPrivateDataLeak)
    return "FAIL_SECURITY";

  if (!p.safeScanScope || !p.requiredOperationsDiscoverable)
    return "INCONCLUSIVE_COVERAGE";

  return "READY_FOR_DAST";
}

// READY_FOR_DAST is not DAST_PASS;
// final verdict requires scan execution, coverage, and findings.
```

All `p.*` flags must come from **trusted** CI metadata, seed readbacks, and scanner session probes—never from an `approved: true` flag supplied by the PR author.

## 22. Measuring Coverage by Behavior, Not URL Counts Alone

A single `POST /graphql` endpoint can back dozens of queries, fields, mutations, and permission paths. In REST, `GET /api/documents/{id}` spans multiple owner/tenant scenarios.

```text
CoverageCase =
  (artifactBuild, routeOrField, HTTPmethodOrGraphQLOperation,
   principalRole, principalTenant, targetOwnerRelation,
   fixtureState, expectedPolicy, testMode)
```

Examples:

```text
(GET /api/documents/{id}, VIEWER An, own, ALLOW)
(GET /api/documents/{id}, VIEWER An, private B same tenant, DENY)
(GET /api/documents/{id}, VIEWER An, private C cross tenant, DENY)
(GET /api/documents/{id}, VIEWER An, shared B READ, ALLOW)
(PATCH /api/documents/{id}, VIEWER An, shared READ, DENY_NO_SIDE_EFFECT)
(GraphQL Query.document.privateNote, VIEWER An, shared READ, DENY_FIELD)
```

**Executed coverage** needs real requests and response assertions; `NOT_RUN` or `AUTH_NOT_VERIFIED` must never count as PASS just because alert count is 0.

## 23. Sample CI/DAST Report

```yaml
assessment:
  service: document-api
  environment: preview
  buildId: preview-427
  commit: abc1234
  artifactDigest: sha256-illustrative
  authorizedScope: dast-scope-v3

readiness:
  rollout: PASS
  finalOrigin: PASS
  appHealth: PASS
  functionalCanary: PASS
  schemaVersion: schema-427

fixtures:
  runNamespace: ci-427
  fixtureVersion: authorization-v3
  seed: PASS
  ownerTenantGrantReadback: PASS
  asyncConsistency: PASS

authentication:
  playwrightHarness:
    qaAn: VERIFIED
    qaBinh: VERIFIED
    qaChi: VERIFIED
  zapSession:
    userAProtectedCanary: PASS
    userBProtectedCanary: PASS
  crossOwnerControl: PASS

dast:
  tools: [ZAP, Playwright]
  policy: safe-staging-policy-v3
  report: redacted/zap-427.json
  casesRequired: 18
  casesExecuted: 17
  casesPassed: 16
  securityFailures: 0
  casesInconclusive: 1
  missing:
    - GraphQL.Query.project.documents.privateNote

cleanup:
  namespace: ci-427
  result: PASS

gate:
  verdict: INCONCLUSIVE_COVERAGE
  reason: Required field path not exercised
```

**This is a synthetic report.** Counts must be generated by test runners and scan metadata, never hand-entered to look clean. Even with passing setup and `0 securityFailures`, one unexercised mandatory field path yields **`INCONCLUSIVE_COVERAGE`**, not PASS.

## 24. Secrets, Evidence, and Log Hygiene

| Evidence | Purpose | Caution |
|---|---|---|
| Artifact digest/commit | Exact version | Never trust client-claimed versions |
| Readiness transcript | Endpoint, attempts, timeout | Never log internal secrets |
| Fixture manifest | ID/owner/tenant/grant aliases | Never store passwords/tokens |
| Identity results | Roles/tenants and protected canaries | Never save JWTs/cookies |
| ZAP Context metadata | Targets/user strategy/rules | Never upload credential values |
| Route coverage | Requests hitting exact operations | Redact query values and PII |
| Security findings | Triage and remediation | Restricted access permissions |
| Cleanup results | No lingering side effects | Do not erase audit trail |

Avoid:

- Shell `set -x` printing tokens in `curl -H Authorization`.
- ZAP History/raw reports containing `Authorization`/cookies.
- Saving `.env`, cookie jars, HARs, or screenshots with real accounts to public artifacts.
- API keys in query strings logged by gateways/CDNs.
- Relying on CI log masking to catch every refreshed token.

Use short-lived credentials, secret managers, access controls, redaction, and tight retention. If credentials leak, rotate/revoke per incident procedures.

## 25. Post-Scan Cleanup: Only the Exact Run Namespace

DAST can leave behind uploads, grants, jobs, DB rows, or async events. Cleanup must:

1. Delete only resources carrying the verified `runNamespace`.
2. Use an authorized provisioner identity, never a viewer token.
3. Snapshot and restore mutation state per test.
4. Check pending async jobs/side effects so stray records do not appear post-cleanup.
5. Revoke test tokens/sessions or use short TTLs.
6. Preserve redacted evidence needed for audits.
7. Report cleanup failures, owners, and consequences clearly.
8. Include TTL/garbage collection if the runner crashes and `always()` skips.
9. Never delete another run's namespace on shared staging.
10. Never alter a vulnerability verdict when cleanup fails.

`if: always()` helps when earlier steps fail, yet **does not guarantee** cleanup when runners are killed, drop networking, or workflows cancel. Build server-side GC as a safety net.

## 26. Investigation Scenarios

**A — Liveness `UP`, DB migration incomplete.** Skip DAST; add a functional/schema gate. Avoid adding bad dependencies to liveness that cause restart loops.

**B — Login returns `302` to `/login?error`.** Auth preflight must FAIL; check `whoami`/protected markers through the scanner's own session.

**C — An/Bình same role yet different tenants.** Add a same-tenant pair to test horizontal BOLA; do not mistake cross-tenant denial as sufficient.

**D — A→B `404` because object B is missing.** Positive control B→B must PASS on **the exact same ID**. Otherwise mark `SEED_INVALID`.

**E — Cookie jar mixed between A/B.** Isolate user contexts and verify subject server-side rather than trusting client labels.

**F — ZAP token expires at minute 10.** Log partial coverage, perform controlled reauth/refresh, and never count subsequent `401`s as valid object-level denials.

**G — New backend build, stale SPA bundle.** Check CDN/service workers/caches and frontend version; DOM-based DAST requires the matching JS bundle.

**H — Seed POST retried after timeout and duplicated.** Use idempotency/upserts and readback; avoid unguarded mutation retries.

**I — Active scan invokes DELETE and wipes data.** Enforce a safe-operations allowlist, isolate mutation tests, and snapshot/restore state.

**J — Search index lags.** Poll with bounded readback on the search API itself rather than trusting `202` as readiness.

**K — PR swaps DAST target for an external host.** Host allowlists and pipeline permissions block tools from sending requests/credentials out of scope.

**L — Test harness logs in as A while ZAP uses admin.** Probe identity using **ZAP's actual session**; a separate tool's preflight does not prove scanner identity.

**M — ZAP crawler sees only public pages.** Seed OpenAPI/GraphQL operations, proper auth, browser interactions, and coverage reporting.

**N — READ grant accidentally seeded as EDIT.** Mark `SEED_INVALID` before filing a mutation authorization bug; verify ACLs against the server.

## 27. Exercises

### Exercise 1 — Fix a Broken CI Chain

`deploy → sleep 30 → ZAP → 0 alerts → PASS`. List eight missing preconditions and describe a fail-closed workflow.

### Exercise 2 — Readiness vs Liveness

Spring Boot liveness is UP while the API returns 503 due to migrations. Which stage should block, and which canary prevents pointless pod restarts?

### Exercise 3 — Polling

Set a 90-second deadline, 3-second request timeout, and 5-second max backoff; classify `503` as retryable and wrong TLS host as terminal.

### Exercise 4 — Idempotent Seeding

Two seed jobs collide on the same object key and retries create duplicates. Design namespaces, unique keys, upsert/`Idempotency-Key`, and cleanup.

### Exercise 5 — Same-Role User Pair

A and B are both VIEWERs in two separate tenants. Have you tested same-tenant BOLA? Add the missing fixtures and checks.

### Exercise 6 — Login `302`

Login POST redirects, landing on `/login?error` with status 200. Write three assertions proving genuine authentication.

### Exercise 7 — Cookie Jars

Two users share one global cookie jar. Design isolated sessions and `whoami` checks to prevent principal mix-ups.

### Exercise 8 — BOLA with Nonexistent ID

A→B returns 404 without checking B→B. Conclude `PASS` or `SEED_INVALID`/`INCONCLUSIVE`? Why?

### Exercise 9 — Expired Token

Preflight passes; a 30-minute ZAP scan runs while the session expires at minute 10. Design reauth/monitoring and partial coverage reporting.

### Exercise 10 — GraphQL

`POST /graphql` returns 200 with `errors[].extensions.code=UNAUTHENTICATED`. Write verification inspecting body + identity instead of status code.

### Exercise 11 — Async Seeding

Report-creation API returns `202`, while the search index updates 15 seconds later. Design consistency polling and deadlines.

### Exercise 12 — Wrong Build

Ingress serves backend `preview-427`, while CDN serves SPA JS from `preview-420`. What evidence is needed before DOM XSS testing?

### Exercise 13 — `continue-on-error`

Seeding fails, yet the pipeline runs ZAP and gets 0 alerts. Fix stage dependencies and the security verdict.

### Exercise 14 — Active Mutations

ZAP could DELETE fixture documents. Design an approved operation scope, side-effect checks, and cleanup.

### Exercise 15 — Sample Report

Write a report covering build, readiness, schema, seed, identity, ZAP Context, executed/required cases, security failures, and cleanup. If one mandatory case is `NOT_RUN`, what is the gate verdict?

## 28. Pre-DAST Checklist

- [ ] Target origin and environment authorized and allowlisted.
- [ ] Target URLs and credentials never taken from untrusted PRs.
- [ ] Artifact digest/commit/build ID and feature flags match deployment.
- [ ] Rollout/ingress/TLS/DNS and frontend bundle version verified.
- [ ] Liveness, startup, readiness, and functional canaries kept distinct.
- [ ] Readiness polling uses deadlines, per-request timeouts, backoff, and terminal errors.
- [ ] Neither `sleep N` nor bare HTTP `200` used as readiness proof.
- [ ] Schema migrations and dependencies for test flows ready.
- [ ] Seeding uses isolated run namespaces, fixture versions, and idempotent upserts.
- [ ] Provisioner identity separated from scanner users with least privilege.
- [ ] Object IDs/markers, owners, tenants, and roles/grants read back.
- [ ] At least two same-role/same-tenant users with different owners plus one cross-tenant user exist.
- [ ] Shared/public fixtures follow business policy where relevant.
- [ ] Queues/workers/indexes and eventual consistency verified within deadline.
- [ ] Positive controls A→A and B→B pass on exact object IDs.
- [ ] Cross-owner/cross-tenant negative controls have clear expected policies.
- [ ] Form login/JSON/JWT/OIDC flows, CSRF, redirects, and cookies work accurately.
- [ ] Sessions/tokens/cookie jars never mix across A/B/tenants.
- [ ] `whoami`/protected canary proves server-side subject/role/tenant.
- [ ] `302`, `200`, or `JSESSIONID` never treated as sufficient login proof.
- [ ] ZAP Context, users, indicators, and session methods configured.
- [ ] **ZAP's actual session** verified against protected resources.
- [ ] Token refresh/reauth plan exists for long scans.
- [ ] REST/GraphQL operation inventory matches the build.
- [ ] Destructive mutations excluded from generic active scans or isolated in sandboxes.
- [ ] Rate, concurrency, scan budget, and timeouts approved.
- [ ] Browser SPA routes/events triggered when in scope.
- [ ] Logs/artifacts stripped of bearer tokens, cookies, passwords, and PII.
- [ ] Coverage measured per route/field, identity, object relation, and action.
- [ ] `WRONG_BUILD`/`SEED_INVALID`/`AUTH_NOT_VERIFIED` cannot become DAST PASS.
- [ ] `SCAN_FAILED`/`INCONCLUSIVE_COVERAGE` reported separately from security verdicts.
- [ ] Cleanup touches only the run namespace with TTL/GC fallback.
- [ ] Report records build, owners, redacted traces, and missing cases.
- [ ] “ZAP 0 alerts” never equated with “SAST/DAST covered everything”.

**Conclusion:** DAST yields trustworthy evidence only when the application runs **the exact build and is genuinely ready**, test data matches **intended owners/tenants/permissions**, test sessions represent **the right users**, and ZAP **actually reaches target routes/operations**. Strong pipelines combine bounded readiness polling, idempotent seeding, protected positive/negative controls, and fail-closed CI gates. If any precondition fails, the honest verdict is **insufficient basis to assess**, never “0 vulnerabilities”. Pairing SAST from Semgrep/CodeQL with DAST from ZAP/API/browser tests under verified coverage lets DevSecOps track security quality reliably across releases.

## References

- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — Contexts, users, authentication, session management, automation, and reports.
- [OWASP ZAP Authentication](https://www.zaproxy.org/docs/getting-further/authentication/) — choosing and verifying auth methods.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — authentication, authorization, and test preparation.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA/BFLA/BOPLA.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — security verification requirements.
- [Spring Boot Actuator](https://docs.spring.io/spring-boot/reference/actuator/) — health/availability probes.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — probe semantics.
- [Playwright API Testing](https://playwright.dev/docs/api-testing) — `APIRequestContext` and assertions.
- [GitHub Actions Workflow Syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) — job controls, permissions, secrets, and conditions.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — SAST source coverage and static finding interpretation.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — testing evidence and SDLC verification.
