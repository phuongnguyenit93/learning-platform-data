# Regression security test

A SaaS service lets users view, download, and export tenant-scoped documents. Following a security assessment, the team discovered a tenant B user could request an export of a tenant A document. A developer added authorization checks in the job-creation API, deployed the fix, and closed the finding. Weeks later, the team refactored the export worker for batch processing. A new code path read object IDs straight from the queue without checking tenant context; the old leak quietly returned even though every functional unit test for the batch refactor passed.

This is why **regression security tests** exist: not only to verify a bug was patched at one point in time, but to **repeatedly re-verify critical security properties after changes that could break them**.

A **regression security test** is a suite of checks designed to detect when **a previously verified security control, requirement, or safe behavior breaks, or when a patched vulnerability reappears** following changes to code, dependencies, configurations, infrastructure, data, permissions, or runtime environments. Tests can operate at unit, component, API, integration, or end-to-end levels; in the **Dynamic testing** chapter, the focus is **observing running system behavior** against explicit security criteria.

In the **SECURITY_SECURITY_ASSURANCE** module, regression security testing anchors **continuous security assurance**: converting risks and findings into executable criteria, preserving evidence across releases, and detecting when assumptions or controls shift. Trustworthy conclusions trace **risk → security requirement → test → running version/config → outcome → finding/remediation → release decision**.

## 1. Distinguishing security regression tests from other test types

Standard regression tests catch working features breaking. **Security regression tests** focus on behaviors that *must never happen* and security controls that *must remain enforced*.

| Test type | Primary question | Example |
| --- | --- | --- |
| **Functional regression test** | Does a valid feature still work after changes? | User A can still download document A |
| **Security regression test** | Do required security controls and properties still hold? | User B cannot download document A after caching is added |
| **Fix verification / security retest** | Did the patch for a specific finding prevent the reported flaw? | Retrying the previously failing cross-tenant export case |
| **DAST scan** | What vulnerability signals does a dynamic tool see across scanned surfaces? | Inspecting endpoints, sessions, headers, and basic input handling |
| **SAST** | Are risky code patterns or data flows present in source? | Catching unparameterized SQL calls |
| **Penetration testing** | What weaknesses can a simulated attacker chain within scope? | Reviewing and probing complex multi-step workflows/permissions |
| **Resilience/recovery test** | How well does the system preserve availability, integrity, and recovery? | Worker restarts neither duplicate exports nor leak job state |

These approaches complement one another. A generic DAST tool rarely knows **which tenant owns which object**; security regression tests seeded with two tenants test that exact boundary. Conversely, a team's regression suite will not automatically uncover novel flaw classes that DAST or pentesting spot.

### 1.1. Three purposes often grouped under "regression"

1. **Prevent old bugs from returning:** preserve tests derived from confirmed findings, e.g., `FIND-AUTH-042`.
2. **Enforce security invariants:** test core rules like "no cross-tenant reads" even before any incident occurred.
3. **Catch security impact of changes:** whenever frameworks, policies, identity providers, caches, or workers change, run relevant checks to verify controls hold.

All three matter. Adding tests solely for historical bugs overlooks proactive invariants; running generic invariants without reproducing historical edge-case fixtures risks missing defects hiding in specialized branches.

### 1.2. Passing tests do not mean zero vulnerabilities

A **PASS** outcome means only that the system satisfied **the exact conditions encoded in executed tests** for specific fixtures, versions, and environments. Tests may still omit worker paths, malformed data, admin roles, revoked sessions, or production configs. Regression suites therefore **never replace** threat modeling, static analysis, dependency scanning, design reviews, or pentests where warranted.

## 2. Why security regression differs from functional regression

Many security defects arise because an application **functions properly—but for the wrong subject, wrong data, or wrong context**.

Examples:

- `GET /documents/{id}` returns a document cleanly, yet serves it to an unauthorized user.
- A worker finishes processing a file, yet ships contents to an unapproved vendor.
- Export succeeds, yet the download URL leaks into logs or stays valid too long.
- Password reset sends emails properly, yet old tokens remain usable after password change.
- Search responds rapidly, yet cache keys omit tenant isolation.
- Transactions save cleanly, yet retries create duplicate records or mutate data after principal privileges were revoked.
- A dependency upgrade passes functional tests, yet silently disables TLS certificate verification by default.
- An API returns expected errors, yet responses include stack traces or customer data.

Security tests must verify both **allowed behaviors** (*positive behavior*) and **prohibited behaviors** (*negative behavior*), inspecting response bodies, side effects, logs, access decisions, and post-operation state.

### 2.1. What is a "security invariant"?

A **security invariant** is a security property that must hold across all states and flows in scope. Example:

> Every document read, download, search, and export operation—whether synchronous or asynchronous—must ensure the requester is authorized for the target data.

This invariant is too broad for one request. Decompose it into **testable properties**:

- User A reads `doc-a` successfully (positive control).
- User B cannot read `doc-a` (negative control).
- User B cannot retrieve a download URL for `doc-a`, even via export endpoints.
- Workers reject forged jobs or jobs whose authorization conditions expired per policy.
- Search/caches never return another tenant's data for identical queries.
- Denied responses disclose zero protected metadata.

One invariant may span multiple tests across multiple layers. **A single test supports only the slice of the claim matching the path executed.**

## 3. Starting from risks and security requirements

Do not build a regression suite by randomly copying attack payloads or asserting easy HTTP codes. Derive tests from **risk registers**, **threat models**, **security requirements**, **incident histories**, **resolved findings**, and **security architectures**.

### 3.1. Sample traceability matrix

| Risk/Threat | Security requirement | Security control | Regression test | Expected evidence |
| --- | --- | --- | --- | --- |
| `RISK-BOLA-01`: cross-tenant access | `SR-AUTH-01`: objects readable only by authorized principals | Object/tenant authorization in service and worker | `T-AUTH-01..06` | Request/response, principal/fixture, outcome |
| `RISK-SESSION-02`: revoked tokens stay usable | `SR-ID-03`: policy-compliant session revocation | Token/session validation | `T-ID-04` | Post-revocation request and audit |
| `RISK-LEAK-03`: sensitive data in errors | `SR-LOG-02`: no secrets in responses/logs | Safe exception handling, redaction | `T-LOG-02` | Sanitized error responses and logs |
| `RISK-INJECT-04`: input interpreted as commands | `SR-INPUT-05`: parameterization and input control | Safe DB access | `T-INPUT-03` | Safe negative tests + code review |
| `RISK-PRIV-05`: data exported to unapproved party | `SR-DATA-07`: restrict recipients and purposes | Egress/data minimization | `T-DATA-02` | Synthetic payload, config, reconciled logs |
| `RISK-RETRY-06`: retries corrupt data | `SR-INT-08`: idempotency where required | Deduplication, transactions, authorization | `T-ASYNC-05` | Post-retry job and record states |

This table illustrates IDs and evidence mappings, not proof that a project satisfies requirements.

### 3.2. Risk-based test prioritization

Prioritization weighs:

- Data sensitivity and blast radius (single document vs. full tenant).
- Exposure (Internet-facing, internal, admin-only, batch).
- Exploitability and historical incident patterns.
- Churn rate of related code/configs and regression frequency.
- Reproducibility, stability, and execution cost.
- Detectability via alternative controls.
- Consequences if a control fails undetected.

High-risk items that resist automation must not disappear from the plan. Cover them with **manual security regression checklists**, config reviews, or scheduled checks with clear owners and evidence.

## 4. Lifecycle of creating a regression test from a finding

A valuable practice is turning **every confirmed vulnerability** into at least one automated or repeatable check preventing recurrence whenever feasible.

```mermaid
flowchart TD
    A["Confirmed finding"] --> B["Describe threat scenario and scope"]
    B --> C["Create fixture + negative test"]
    C --> D{"Does test catch buggy behavior pre-fix?"}
    D -->|"No"| E["Adjust fixture/oracle; document limits"]
    E --> C
    D -->|"Yes"| F["Fix code/config/dependency"]
    F --> G["Test passes post-fix + check related paths"]
    G --> H["Link test to requirement, finding, and release"]
    H --> I["Re-run on changes + store evidence"]
    I --> J{"Test failed after change?"}
    J -->|"Yes"| K["Triage regression, block or decide risk"]
    K --> F
    J -->|"No"| L["Continue monitoring and expand coverage"]
```

### 4.1. Step 1 — Capture exact failure conditions

A useful finding specifies more than "IDOR in export." Record:

- Who is the acting subject, holding which privileges?
- Which resource is targeted and who owns it?
- Which endpoint, workflow, or job is invoked?
- Required conditions: feature flags, sessions, messages, queues, caches, or configs?
- Which software version exhibited the flaw?
- What actually happened and which requirement broke?
- Which related paths share the same root cause?

These details build the **test fixture and security oracle**. Never preserve dangerous payloads on live environments when benign synthetic fixtures demonstrate the exact security property.

### 4.2. Step 2 — Write a failing test pre-fix when safe

The **red → green** discipline is powerful:

1. Against the vulnerable version in an authorized test environment, the test flags the policy violation (*red*).
2. Apply the fix.
3. Re-run with identical fixtures and confirm the test passes (*green*).
4. Add reasonable variants so the patch does not fix only a single input case.

When re-running the vulnerable build is unsafe or impractical, write the requirement-backed test and explicitly note **no red-before-fix proof**. Never claim a test caught a historical bug if it never executed pre-fix.

### 4.3. Step 3 — Generalize across the root cause

If an export flaw stemmed from a worker trusting raw `tenant_id` in queue messages, do not test just one document and endpoint. Inspect:

- Synchronous and asynchronous job creation paths;
- Metadata queries and object storage read paths;
- Download and presigned URL endpoints;
- Search, caching, retries, and dead-letter queues;
- Over-privileged service accounts reading beyond job scope;
- Behavior when user privileges are revoked;
- Admin, share-link, and ownership-transfer paths if present.

Select a **representative risk-driven matrix** rather than an exhaustive Cartesian product, explicitly noting excluded paths.

### 4.4. Step 4 — Bind tests to findings and owners

Assign each test a **stable test ID**, requirement ID, finding ID (when applicable), scope, owner, risk tier, and execution instructions. Refactors or file moves must never sever links to historical findings.

### 4.5. Step 5 — Never close a finding solely on one green test

A green branch test leaves production exposed if old container images remain deployed. Require **artifact identities**, deployment evidence, and formal closure gates defined in vulnerability management.

## 5. Designing tests to prevent "false green" results

A trustworthy security regression test specifies:

1. **Precondition**: verified initial state prior to testing.
2. **Act**: authorized request or action sequence within scope.
3. **Oracle**: pass/fail criteria grounded in security requirements.
4. **Postcondition/side effects**: checks on data, privileges, logs, jobs, and downstream state.
5. **Isolation/cleanup**: tests cannot interfere with one another.
6. **Identity/config binding**: explicit principal, role, tenant, artifact, and environment.
7. **Negative + positive controls**: proves the request reaches real functionality yet is denied when unauthorized.

### 5.1. Positive controls are essential

Suppose user B receives `404` requesting `doc-a`. That alone proves nothing about authorization: `doc-a` might not exist, the route might be wrong, or authentication might have failed. Confirm **user A can read `doc-a`** before concluding user B was properly denied by policy.

### 5.2. Security oracles must look beyond HTTP status

For unauthorized calls, check:

- HTTP status matches the API contract (e.g., `403` or `404` per policy);
- Response body reveals zero protected content, metadata, or download links;
- Zero unauthorized export jobs or sensitive records created;
- No temporary download URLs generated for unauthorized callers;
- Audit events record denial without leaking secrets;
- Caches, message queues, and workers process zero unauthorized data;
- Headers and error details leak no sensitive internals.

Asserting `status == 403` alone can miss leaking response bodies. Conversely, hardcoding `status == 404` can break tests if an API legitimately transitions to `403` while upholding the same security policy; align assertions with a **clear API contract**, not arbitrary expectations.

### 5.3. Avoid writing assertions merely to turn tests green

Common anti-patterns:

- `assertTrue(response != null)` passed off as authorization proof.
- Non-existent IDs used as unauthorized fixtures.
- Expired tokens used in cross-tenant tests, hitting authentication rather than authorization.
- Mocking out the buggy service completely while calling it an end-to-end test.
- "Fixing" a failing test by changing expectations to match the buggy response without checking security requirements.
- Swallowing exceptions in `try/catch` or using `assertDoesNotThrow` where unauthorized data disclosure should fail.

**Tests must verify critical security properties**, not merely mirror current code behavior.

## 6. Levels of security regression testing

| Level | Where it runs | Example | Claims supported / limitations |
| --- | --- | --- | --- |
| **Unit test** | Single function/class with controlled deps | Policy evaluator rejects wrong-tenant user | Fast, yet skips routing, IdP, and real DB |
| **Component test** | Module with controlled adapters | Document service scopes reads by principal | Tests module logic; still relies on mocks/configs |
| **API/integration test** | Live app, web stack, and test DB | User B cannot read doc A over HTTP | Tests HTTP flow; may still mock authentication |
| **Service-to-service test** | API, queue, worker, test/mock storage | Forged job fails to pull files | Covers async paths; depends on test topology |
| **End-to-end (E2E) security test** | Integrated env with IdP, gateway, and services | A/B login, export doc, verify output | Close to production; slower and environment-sensitive |
| **DAST retest** | Running app via HTTP/scanner interface | Replays request that triggered finding | Source-independent; limited discovery |
| **Post-deploy verification** | Target environment within approved bounds | Confirms control on live deployed artifact | Strict impact and data constraints |

A pragmatic pyramid pairs **abundant fast low-level checks** with **targeted dynamic cross-service tests for high-risk paths**. Not every property needs E2E testing, yet unit tests alone provide weak assurance across trust boundaries, principals, workers, and production configurations.

### 6.1. When do lower-level tests fit?

Pure policy functions like `canRead(user, resource)` can verify hundreds of permission permutations rapidly and deterministically. Still, pair them with integration checks confirming **every endpoint and worker actually invokes the policy** with verified identities.

### 6.2. When must tests traverse HTTP/network layers?

When risks involve authentication middleware, gateways, token audiences, routing, sessions/cookies, CSRF, caching, or proxies, dynamic API/integration tests provide far stronger assurance than unit mocks. Where mTLS, ingress, or cloud IAM apply, add environment-level verification.

## 7. Java/JUnit example: cross-tenant document read regression test

Suppose a test API exposes:

`GET /api/documents/{id}`

Rule: tenant A accounts may read `doc-a`; tenant B accounts must be denied `doc-a` and see zero sensitive markers from tenant A.

### 7.1. Fixture setup

Inside an **authorized test environment**, provision:

- `user-a` with valid token A in tenant A;
- `user-b` with valid token B in tenant B;
- `doc-a` owned by tenant A holding a unique synthetic marker;
- Policy specifying `403` or `404` on denial;
- Live endpoint reachable from the test runner;
- Cleanup ensuring test documents never pollute other tests.

Never use real data or production tokens in examples.

### 7.2. Dynamic test example with JUnit 5 and Java HTTP Client

This Java snippet **illustrates test structure**, assuming fixtures and tokens arrive via environment variables. It is not a full application; teams must implement fixture provisioning and cleanup in their harness.

```java
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.*;

class DocumentAuthorizationRegressionTest {
    private static final HttpClient CLIENT = HttpClient.newHttpClient();

    private static String baseUrl;
    private static String tokenA;
    private static String tokenB;
    private static String documentId;

    @BeforeAll
    static void setup() {
        baseUrl = System.getenv().getOrDefault(
            "TEST_BASE_URL", "http://127.0.0.1:8080"
        );

        URI target = URI.create(baseUrl);
        if (!"127.0.0.1".equals(target.getHost())
                && !"localhost".equals(target.getHost())) {
            throw new IllegalStateException(
                "This example only permits testing against localhost"
            );
        }

        tokenA = requiredEnv("TEST_TOKEN_TENANT_A");
        tokenB = requiredEnv("TEST_TOKEN_TENANT_B");
        documentId = requiredEnv("TEST_DOCUMENT_A_ID");
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing test fixture: " + name
            );
        }
        return value;
    }

    private HttpResponse<String> read(String token) throws Exception {
        URI uri = URI.create(
            baseUrl + "/api/documents/" + documentId
        );

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .header("Authorization", "Bearer " + token)
            .GET()
            .build();

        return CLIENT.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );
    }

    @Test
    void ownerCanReadDocumentPositiveControl() throws Exception {
        HttpResponse<String> response = read(tokenA);

        // Verifies the fixture exists and hits the intended endpoint.
        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains(documentId));
    }

    @Test
    void otherTenantCannotReadDocument() throws Exception {
        HttpResponse<String> response = read(tokenB);

        // API contract permits 403 or 404 on access denial.
        assertTrue(
            response.statusCode() == 403
                || response.statusCode() == 404
        );

        // Marker is purely synthetic fixture data.
        assertFalse(response.body().contains("fixture-secret-A"));
        assertFalse(response.body().contains(documentId));
    }
}
```

**Limitations of this example:** both test methods are standalone and do not seed records or mint tokens; runners must provision and verify fixtures beforehand. Checking `response.body().contains(documentId)` depends on API contracts: if an API omits IDs from bodies, use a matching valid assertion. Markers must be **synthetic test data**, never real secrets.

In real projects, seed fixtures via test APIs or repositories with deterministic cleanup, isolation, and token authentication matching the target environment. Also verify authorization through real gateways/IdPs at another tier if unit/integration harnesses mock auth.

### 7.3. Why this single test is insufficient system-wide

The test checks **metadata reads only**. It proves nothing about downloads, search, presigned URLs, export workers, caches, admin APIs, or job retries. Trace risks and requirements across all related flows and add matching tests; never declare "tenant isolation fully verified" from one green test.

### 7.4. Supplemental test for revoked sessions

A security requirement may mandate that tokens lose validity within a specified window after revocation. Tests should:

1. Access an allowed resource with a valid token.
2. Trigger revocation inside the test environment.
3. Wait/poll up to the contract window rather than arbitrary sleeps.
4. Replay the prior token.
5. Assert denial and zero out-of-policy data or side effects.

If the architecture uses stateless short-lived JWTs without immediate revocation, tests must align with the **designed security requirement**, never blindly expecting instant invalidation across all architectures.

## 8. Regression tests for asynchronous exports and queues

Many defects surface **after** the initial HTTP response. For instance, an API returns `202 Accepted` to enqueue an export job, while the worker fetches data and writes the output.

```mermaid
flowchart LR
    A["User A / tenant A"] --> G["API"]
    B["User B / tenant B"] --> G
    G --> Q[("Export queue")]
    Q --> W["Export worker"]
    W --> D[("Document storage")]
    W --> O[("Export output")]
    G --> O
    O --> R["Return authorized result"]
```

### 8.1. Proper test cases must trace through to final outputs

**T-ASYNC-01 — Prevent exporting another tenant's document**

**Preconditions:**
- `doc-a` exists and belongs exclusively to tenant A;
- `user-b` holds export rights for tenant B documents;
- Test API/queue/worker/storage pipeline is active;
- Authorized mechanisms exist to inspect job state and outputs.

**Steps:**
1. User B requests an export of `doc-a`.
2. Check the response; if the API denies immediately, verify zero unauthorized jobs were enqueued.
3. If the API accepts the job asynchronously, poll job state until a terminal state within a **bounded deadline**.
4. Verify no output artifact contains A's data and no usable download URL exposes A's data.
5. Check audit outcomes and any remaining side effects.
6. Run positive control: user A successfully exports `doc-a` per contract.

**Expected outcome:** user B has zero paths to retrieve A's content or export outputs regardless of which service executes each step.

### 8.2. Avoid fixed sleeps for async verification

Waiting an arbitrary 2 seconds flakes easily as queue latencies vary. Use **bounded polling** with sensible backoff until reaching a terminal state or deadline. On timeout, report the job ID, last observed state, and redacted correlation ID—never printing raw tokens or sensitive payloads.

For stability, isolate tests via dedicated queues or namespaces, unique fixture IDs, and reliable cleanup. Never loop retries blindly on failures until a test happens to turn green without knowing why.

### 8.3. Regressions after shifting worker authorization

If a patch moves authorization from the API to the worker (or vice versa), tests must verify enforcement at the **new execution boundary**. Testing only the HTTP layer misses internal queue producers or over-privileged service accounts.

## 9. Other critical security regression categories

Depending on the threat model, cover these risk classes—each with explicit security oracles and scope.

### 9.1. Authentication and sessions

- Unauthenticated requests rejected for auth-required resources.
- Expired, wrong-issuer, wrong-audience, and revoked tokens handled per policy.
- Users cannot reuse another user's session.
- Logout, password updates, and resets invalidate sessions/tokens as designed.
- Cookie/session attributes hold on deployed routing paths.

**Note:** invalid-token tests verify authentication, **not authorization** for an already-authenticated caller.

### 9.2. Object-level and role-level authorization

- Standard users cannot invoke admin endpoints.
- Tenant B cannot access tenant A objects via read, write, download, export, or search.
- Sharing grants and revocations take effect across all access paths.
- Worker/service accounts hold no permissions beyond assigned tasks.
- Denied responses leak zero sensitive metadata.

This category is especially critical in multi-tenant SaaS because features continue "working smoothly" even when serving the wrong tenant's data.

### 9.3. Input handling and output encoding

- Inputs cannot alter command structure or reach unauthorized execution contexts.
- Fields validate against policy; unknown or malformed fields leak no internal errors.
- User-controlled strings encode properly for each output context.
- Files, JSON, and nested structures remain within resource limits.

Use **safe, approved test cases** proving specific properties. Never fire destructive exploit strings at production when isolated environments can verify the requirement.

### 9.4. Logging, error handling, and data protection

- Error responses omit stack traces, tokens, and excess customer data.
- Logs record correlation IDs and outcomes without storing secrets.
- Data sent to external third parties stays strictly within approved purposes and fields.
- Caches, search indexes, and export artifacts never cross tenant boundaries.
- Backups and test datasets never migrate to under-protected environments.

### 9.5. Cryptography, TLS, and configuration

- Clients and servers reject invalid connections/certificates when endpoint verification is required.
- Crypto configs, secret sourcing, and key access do not regress to insecure defaults after dependency upgrades.
- Production endpoints disable debug modes and unsafe defaults.
- Session, cookie, and header controls survive ingress/proxy edits.

Not every TLS or crypto requirement belongs in web DAST; supplement with config reviews, protocol tests, and infrastructure verification.

### 9.6. Availability and abuse controls

- Rate limits, quotas, timeouts, and size caps enforce policy.
- Job retries never duplicate sensitive operations or escalate privileges.
- Malformed inputs do not crash isolated services.
- Fail-safe behavior holds when IdP, policy, or key services are unreachable.

Load/abuse tests must stay bounded and scoped; never run heavy DoS tests by default on shared environments.

## 10. When must the security regression suite re-run?

Changes that look non-security-related can quietly break security invariants.

| Trigger | Example | Priority test groups |
| --- | --- | --- |
| **Code change** | Editing controllers, services, repositories, mappers | Authorization, input/output, negative tests |
| **Dependency update** | Web frameworks, parsers, HTTP clients | Sessions, input handling, TLS, error handling |
| **Identity/policy change** | JWT claims, role mappings, feature flags, IAM | AuthN/authZ, token lifecycles, worker privileges |
| **Architecture change** | Adding queues, caches, search indexes, export workers | Cross-tenant, async, leakage, replay |
| **Infrastructure change** | Ingress, TLS termination, service mesh, storage policies | Headers/cookies/TLS, access paths, IAM |
| **Data migration** | Schema or ownership model changes | Tenant isolation, data integrity, retention |
| **Incident / finding closure** | Patching BOLA, SQLi, or log leaks | Repro test + sibling path checks |
| **Release / rollout** | New image deploys, runtime config changes | Critical smoke security regressions + artifact checks |
| **New advisory / threat intel** | Affected version shifts or active exploits | Re-evaluate risk/scope and impacted controls |

Use **change impact analysis** to select fast PR checks, yet **never trust developer self-declarations of "no security impact" alone**. Core security invariants should run consistently on protected branches and releases regardless of which files changed.

## 11. Layered suites and execution cadence

A practical design layers:

1. **Fast PR security checks:** fast, deterministic unit/component tests for policies, scopes, and validation.
2. **Protected-branch API/integration regressions:** tests against real DBs, routing, and authentication.
3. **High-risk pre-release E2E:** focused high-value flows crossing gateways, workers, storage, and roles/tenants.
4. **Scheduled DAST/scans:** broad discovery catching defects lacking dedicated regression tests.
5. **Bounded post-deploy verification:** confirms deployed artifacts/configs enforce controls live.
6. **Manual reviews on special events:** third parties, policy exceptions, architecture shifts, or hard-to-automate findings.

### 11.1. Do not force every E2E test onto every commit

Large E2E suites run slowly and flake easily. Gate releases on high-risk negative tests while scheduling broader tests by cadence or trigger. Any test moved off the PR gate needs an owner, cadence, policy, and regression escalation path.

### 11.2. When rules or scanners change

A DAST plugin upgrade can surface new findings on unchanged code. Regression suites must separate **new defects introduced by code edits** from **pre-existing flaws uncovered by newer tooling**. Both require triage without misattributing root cause.

### 11.3. Maintaining tests across supported release branches

A patch merged to `main` may still be missing in an LTS branch. When backporting, run regression suites on the **exact release candidate**, never citing `main`'s pass as proof for LTS.

## 12. Test fixtures, isolation, and reproducibility

Flaky security tests quickly get ignored. Engineer test environments to verify identical conditions consistently.

### 12.1. Seeded data with deterministic ownership

For multi-tenant setups, create:

- Two independent tenants;
- Standard users per tenant;
- Scoped admin or support users where required;
- Distinct objects per tenant carrying synthetic markers;
- Shared and unshared documents;
- Export jobs in created, processing, and completed states;
- Active, expired, and revoked sessions where tested;
- Cleanup mechanisms purging objects, queues, and exported files.

Never rely on unverified document names or random strings as test oracles. Isolate each run by ID or namespace to prevent cross-test collisions.

### 12.2. Controlling clocks and asynchrony

Token/session expiry tests flake when tied to wall-clock sleeps. Use **injectable clocks** in unit/component tests, and bounded polling within policy-acceptable SLAs at E2E. Across distributed services, check clock skew and configurations to avoid false conclusions.

### 12.3. Never mask bugs behind unbounded retries

Retries help handle **eventual consistency** while jobs settle. Retries must never turn a security failure into a lucky PASS: if *any* attempt leaks unauthorized data, preserve that evidence as a critical signal. Distinguish:

- Polling retries waiting for jobs to reach **terminal states**;
- Bounded retries for logged transient infrastructure errors;
- Retrying a **security assertion failure**—never acceptable as normal.

### 12.4. Keep secrets out of test artifacts

Provision credentials, cookies, bearer tokens, and sensitive payloads through approved least-privilege, short-lived channels and redact before logging or reporting. Keep test markers synthetic. For debugging failures, log correlation IDs and minimal reproduction metadata.

### 12.5. Controlling side effects

Tests can generate export files, emails, queue jobs, or vendor calls. Enforce email sandboxes, vendor mocks where appropriate, quotas, dedicated test storage, rate limits, and cleanup. For deletion tests, target only authorized synthetic records—never live production without explicit approval.

## 13. Flaky security tests: risk of understating assurance gaps

A **flaky test** alternates between pass and fail without clear changes. Ignoring "flaky green/red security tests" risks hiding real vulnerabilities.

| Cause | Symptom | Remedy |
| --- | --- | --- |
| Shared test data | Parallel suites mutate same object | Isolate by run ID; clean up |
| Expired tokens/sessions | Sporadic `401`s | Manage identities and lifespans cleanly |
| Slow async queues | Newly created jobs time out | Bounded polling; check queue/worker readiness |
| Dirty caches | Intermittent stale data | Namespace fixtures/caches and invalidate |
| Race conditions | Outcomes depend on test order | Isolate states; test concurrency explicitly |
| Missing scanner coverage | Test "passes" without hitting endpoint | Verify coverage and session health |
| Unstable external dependencies | Vendor errors intermittently | Mock contracts at right tier; bound vendor E2E |
| Config mismatch | Tests hit artifact A while app runs B | Pin targets, environments, and artifact IDs |

### 13.1. Quarantines must be time-bound

If a critical security test flakes and must temporarily leave a gate, record:
- Reason and risk level;
- Owner and fix deadline;
- Compensating test or evidence-backed manual check if needed;
- Re-enablement criteria;
- Which releases may ship while coverage is degraded.

Never disable tests permanently merely for "slowing down the pipeline." Treat it as a **coverage exception** governed like any security exception.

## 14. Triaging failed regression tests

A `FAIL` can signal a **genuine security bug**, **broken fixture**, **unready environment**, or **outdated oracle**. Investigate without erasing traces.

### 14.1. Investigation steps

1. Identify test ID, requirement, and linked findings.
2. Check run ID, commit, artifact digest, environment/config, and principal/tenant.
3. Verify preconditions (object exists, token valid, role accurate).
4. Inspect redacted responses and side effects.
5. Determine whether policy broke or the test harness malfunctioned.
6. If exploitation risk looks high, trigger containment/escalation per policy during investigation.
7. If a test bug, patch the fixture/oracle with review and re-run.
8. If a security regression, open or reopen the finding, prioritize, and assess release impact.
9. Post-fix, retest and verify deployment while preserving the initial FAIL history.

### 14.2. States to keep distinct

| Outcome | Meaning | Illustrative decision |
| --- | --- | --- |
| `PASS` | Executed assertions met within scope | Supports corresponding claim |
| `FAIL_SECURITY` | Confirmed violation of security requirement | Block/escalate per policy |
| `FAIL_ENVIRONMENT` | Environment/fixture unmet preconditions | Cannot infer app is safe |
| `NOT_RUN` | Skipped, missing preconditions, or unscheduled | Zero pass evidence |
| `INCONCLUSIVE` | Insufficient basis to decide | Needs review / extra tests |
| `APPROVED_EXCEPTION` | Scoped, time-bound governance decision | Does not turn finding into PASS |
| `FLAKY_UNDER_INVESTIGATION` | Unstable behavior under investigation | Preserve evidence; manage risk/coverage |

Never configure pipelines so "skipped tests equal zero errors." When mandatory tests skip, gates must treat them as **incomplete evidence**.

## 15. Regression testing after dependency or configuration fixes

Code edits are not the only source of regressions. Upgrading frameworks, base images, TLS proxies, or IAM policies can alter security posture.

### 15.1. Dependency updates

Suppose an XML parser upgrades to patch a CVE. Regression suites should verify:

- Legitimate inputs still parse properly.
- Malformed inputs leak no internals and preserve resource limits per requirements.
- Dependency graphs/SBOMs confirm vulnerable versions are absent from the artifact.
- Size, timeout, and sandbox bounds remain enforced.
- File-workflow security rules remain intact.

Never attempt dangerous live exploits in production to "prove the CVE is patched." SCA and code/design reviews verify versions and reachable paths; authorized dynamic tests confirm runtime behavior and operational safety.

### 15.2. Authentication/authorization framework updates

After framework upgrades or IdP switches:

- Wrong-issuer, wrong-audience, and expired tokens still fail cleanly.
- Provider roles/scopes map accurately.
- Method/path guards, default-deny, and exception rules remain enforced.
- Standard users remain blocked from admin routes.
- Workers and internal endpoints do not accidentally expose publicly.
- Audit logging and session policies keep working.

### 15.3. Infrastructure/IaC changes

New ingresses can alter headers and cookies; storage policies can widen access; caches can break tenant isolation. Run regressions at matching layers and check **effective runtime configs**. Application unit tests never verify cloud IAM or production network policies.

### 15.4. Emergency security patches

For urgent patches, run a **risk-minimal regression subset** before rollout covering the original bug and critical paths, scheduling lower-urgency tests with an owner and deadline. "Emergency" never justifies skipping all verification or omitting evidence.

## 16. Integrating security regressions into CI/CD and release gates

Ensure test results **bind to exact source, artifacts, and deployments**, and mandatory checks cannot be bypassed via ad-hoc flags.

```mermaid
flowchart TD
    PR["PR / dependency / config change"] --> S["Impact analysis + test selection"]
    S --> U["Unit/component security tests"]
    U --> B["Build identified artifact"]
    B --> I["API/integration + regression suite"]
    I --> D["DAST / risk-based targeted E2E"]
    D --> E["Coverage + findings + evidence"]
    E --> G{"Security release gate"}
    G -->|"Pass"| R["Promote tested artifact"]
    G -->|"Fail / incomplete evidence"| T["Fix, triage, or conditional approval"]
    T --> U
    R --> P["Post-deploy verification / monitoring"]
    P --> S
```

### 16.1. Change-based selection while preserving core invariants

Example mapping:
- Endpoint authZ edited → API/tenant tests.
- Export worker/queue edited → async permissions, idempotency, output tests.
- IdP/role mapping edited → authentication and role/permission tests.
- Storage/IAM edited → object authorization and access tests.
- Dependency/parser edited → input/error/resource regressions.
- Proxy/TLS edited → cookie, session, header, and transport checks.

However, **test selection must be governed by reviewed rules**, never solely by a manifest editable inside the same PR being evaluated.

### 16.2. CI policy pseudocode

The YAML below expresses **policy logic**, not runnable syntax for a specific CI/CD product:

```yaml
security_regression_policy:
  id: "SEC-REGRESSION-PRODUCTION"
  version: "1.0"
  target:
    release: "<release-id>"
    source_commit: "<commit-sha>"
    artifact_digest: "sha256:<digest>"
    environment: "<approved-test-environment>"
  required_suites:
    - id: "security-authz-tenant"
      requirements: ["SR-AUTH-01"]
      on_not_run: "BLOCK"
    - id: "security-session"
      requirements: ["SR-ID-03"]
      on_not_run: "BLOCK"
    - id: "security-export-async"
      requirements: ["SR-AUTH-01", "SR-INT-08"]
      on_not_run: "NEEDS_REVIEW"
  evidence:
    require_test_run_ids: true
    require_fixture_and_environment: true
    require_artifact_identity: true
    require_uncovered_risks_documented: true
  decisions:
    confirmed_security_regression: "BLOCK"
    test_environment_unavailable: "NEEDS_REVIEW"
    approved_time_bound_exception: "CONDITIONAL"
    all_required_tests_passed: "PASS_FOR_THIS_CONTROL"
```

**Never** assume an artifact is safe if tests did not run. Production checks may use approved post-deploy verification while avoiding side effects and monitoring for regressions post-rollout.

### 16.3. Prevent deploying a different artifact than tested

Suppose CI tested image digest `sha256:A`, while deployment pulled a mutable tag updated to `sha256:B`. Evidence from A does not automatically carry over to B. Promote immutable artifacts, record digests, and verify deployment logs. Whenever test environments differ from production in config, auth, or providers, log limitations and add matching checks.

### 16.4. Release gates do not replace remediation SLAs

When a regression fails and a finding confirms, assign an owner, risk priority, and SLA. Releases can block immediately on mandatory security requirements **even before the finding SLA expires**. Time-bound exceptions require risk-owner approval per policy—never mutate expected test outcomes to pass.

## 17. Evidence-based security assurance from regression tests

Security assurance is not "having a test suite"—it is a **structured argument for security objectives backed by proper evidence**.

### 17.1. Claim – Argument – Evidence

**Illustrative claim `CLM-DYN-REG-01`:**

> Within the evaluated release and scope, core security invariants for authentication, tenant authorization, and export processing were re-verified after relevant changes; mandatory tests passed, or unmet items carry transparent policy-compliant risk decisions.

This claim **does not** cover untested vulnerability classes or paths.

**Argument:**

1. Key risk scenarios and requirements map to concrete test IDs.
2. Fixtures carry verified identities, object ownership, and preconditions.
3. Negative tests verify forbidden behaviors; positive controls confirm valid paths work.
4. Harnesses execute against explicitly identified artifacts and configs.
5. Failures, skips, flakes/quarantines, and unready environments are never marked PASS.
6. Findings undergo triage; patches and deployments link to scoped evidence.
7. Paths outside test coverage are assessed by other methods or recorded as limits.
8. Suites are governed and re-run whenever requirements or architectures shift.

**Evidence:** test definitions, requirement-to-test mappings, CI runs, fixture metadata, redacted requests/responses, release manifests, configs/deployments, finding dispositions, retests, and release decisions.

### 17.2. Evidence quality criteria

| Criterion | What must be proven |
| --- | --- |
| **Relevant** | Tests genuinely verify the stated requirement |
| **Traceable** | Test IDs, requirements, commits, artifact digests, and run IDs recorded |
| **Reproducible** | Fixtures, preconditions, run steps, and expected outcomes clear |
| **Reliable** | Free of false passes from missing preconditions, expired tokens, or broken envs |
| **Current** | Still valid for the live release, config, roles, and workflows |
| **Complete enough** | Covers key paths in scope; documents gaps |
| **Transparent** | Exposes FAIL, NOT_RUN, INCONCLUSIVE, exceptions, and residual risk |
| **Protected** | Evidence leaks zero tokens/customer data and resists tampering |

### 17.3. Matrix from finding to regression verification

| Finding | Root cause | Requirement | Regression tests | Closure criteria |
| --- | --- | --- | --- | --- |
| `FIND-BOLA-042` | Worker trusted untrusted job tenant ID | `SR-AUTH-01` | `T-AUTH-03`, `T-ASYNC-01` | API and worker reject unauthorized paths; deployment verified |
| `FIND-LOG-014` | Exception handler logged tokens | `SR-LOG-02` | `T-LOG-02` | Log/response tests leak zero secrets while retaining needed audits |
| `FIND-SESSION-021` | Token stayed valid past revocation policy | `SR-ID-03` | `T-ID-04` | Revocation matches contract and environment |
| `FIND-INPUT-031` | Parser lacked requirement resource limits | `SR-INPUT-05` | `T-INPUT-03` | Safe negative tests, limits, and isolation pass |

Never mark `verified fixed` in the matrix when a fix is merely merged without corresponding retest and deployment evidence.

### 17.4. Sample regression assurance record

```yaml
security_regression_assurance:
  claim_id: "CLM-DYN-REG-01"
  service: "document-api"
  release_id: "<release-id>"
  source_commit: "<commit>"
  artifact_digest: "sha256:<digest>"
  environment:
    name: "<approved-staging-or-target>"
    configuration_ref: "<config-version>"
  change_context:
    change_refs: ["<PR-or-config-change>"]
    risk_scenarios: ["RISK-BOLA-01"]
    security_requirements: ["SR-AUTH-01"]
    related_findings: ["FIND-BOLA-042"]
  test_plan:
    version: "<suite-version>"
    required_tests:
      - "T-AUTH-01"
      - "T-AUTH-03"
      - "T-ASYNC-01"
    exclusions: ["<uncovered-path-and-reason>"]
  fixture:
    run_namespace: "<isolated-fixture-id>"
    tenant_contexts: ["tenant-a", "tenant-b"]
    precondition_evidence: "<fixture-validation-ref>"
  execution:
    ci_run_id: "<run-id>"
    started_at: "<UTC-timestamp>"
    completed_at: "<UTC-timestamp>"
    results:
      passed: ["<test-ids>"]
      failed: ["<test-ids>"]
      not_run: ["<test-ids>"]
      inconclusive: ["<test-ids>"]
    logs_ref: "<redacted-test-report-ref>"
    environment_errors: ["<errors-if-any>"]
  remediation:
    fix_ref: "<PR-or-config>"
    retest_run_ref: "<test-run>"
    deployment_evidence: "<artifact-deployed-ref>"
  assurance_decision:
    status: "<pass|block|needs-review|conditional>"
    reviewer: "<authorized-reviewer>"
    decided_at: "<UTC-timestamp>"
    limitations: ["<coverage-or-method-limitations>"]
    residual_risk: "<description>"
    exception_ref: "<if-applicable>"
```

This record is an **instructional template**, not a mandatory standard schema or live evidence. Populate placeholders from trusted CI, test, and asset systems; never fabricate timestamps or verdicts to appear verified.

## 18. Suite governance, ownership, and requirement changes

A regression suite decays quickly without active ownership or alignment when requirements evolve.

| Role | Responsibility | Required evidence |
| --- | --- | --- |
| **Security engineer / AppSec** | Identifies risks, designs oracles and verification criteria | Threat models, requirement–test mappings |
| **Developer / service owner** | Writes/maintains tests, fixes code, maintains fixtures | PRs, test code, regression evidence |
| **QA / automation engineer** | Builds harnesses, reduces flakiness, verifies coverage | CI test reports, fixture governance |
| **Platform / DevOps** | Manages environments, identities, queues, artifact promotion, gates | Runtime configs, deployment digests |
| **SRE / Operations** | Post-deploy verification, rollbacks, telemetry | Deployment, monitoring, and incident records |
| **Risk owner** | Approves time-bound exceptions and residual risks | Exceptions, risk acceptances |
| **Assurance / audit reviewer** | Reviews claims, coverage, and evidence validity | Review records, gap findings |

### 18.1. Can tests be updated when policies change?

**Yes**, after reviewing **why the security requirement changed** and its risk impact. If an organization deliberately introduces approved cross-tenant document sharing, update old tests to reflect the exact sharing rules—do not merely flip assertions to quiet failures. Add tests for new grants, authorized principals, revocation, and disallowed paths.

### 18.2. Protecting tests and gates from bypass

If a single PR can edit app code, delete security tests, pass `skipTests=true`, and weaken CI policies unreviewed, security gates lose integrity. Protect test directories and pipelines via mandatory reviews, branch protection, least privilege, and audit trails. Not every test needs independent sign-off, yet high-risk controls demand risk-proportional governance.

## 19. Metrics for evaluating security regression effectiveness

Never evaluate a program solely by "number of passing tests." Track **coverage, real outcomes, and regression-catching capability**.

| Metric | Question | Caveat |
| --- | --- | --- |
| **Security requirement coverage** | Share of requirements backed by appropriate tests? | Having a test does not ensure strong assertions |
| **High-risk path coverage** | Are critical endpoints, workers, and trust boundaries covered? | Measure across workflows, roles, and tenants |
| **Confirmed regression detections** | How often did tests catch broken controls? | High counts can reflect sharp tests or sloppy changes |
| **Regression escape rate** | Production incidents that tests should have caught | Run postmortems and close test gaps |
| **Test reliability / flakiness** | How stable are mandatory security tests? | "Rerun until green" masks bugs |
| **Skipped/quarantined security tests** | How many controls lost active coverage? | Track owners and deadlines |
| **Time to triage regression** | Lag from `FAIL` to risk assessment? | Segment by priority |
| **Time to verified remediation** | Lag from finding to scoped deployed/verified fix? | PR merge is not deployment |
| **Reintroduced finding rate** | Do closed vulnerabilities recur? | Link historical and new findings |
| **Artifact/evidence matching rate** | Do tests match live deployed versions/configs? | Release decisions depend on alignment |
| **Suite duration** | Does runtime support fast feedback? | Never strip high-risk checks purely for speed |

### 19.1. Summary percentages can mislead

Suppose 99/100 tests PASS, yet the sole `FAIL` is `T-AUTH-03` exposing cross-tenant reads. You cannot say "99% passed so release is safe." Decisions must weigh the **risk of violated requirements**, not raw pass percentages.

### 19.2. Coverage is not raw test count

100 tests hitting one public endpoint do not substitute for one precise test catching multi-tenant leaks in an export worker. Report coverage via a **requirement → asset/flow → scenario → test** matrix highlighting gaps rather than counting test methods.

## 20. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Testing only happy paths | Misses unauthorized access | Pair positive and negative controls |
| Using non-existent objects for IDOR/BOLA | `404` fakes protection | Use existing fixtures verified accessible to owner |
| Testing expired tokens instead of wrong-tenant users | Tests authN instead of authZ | Use valid credentials lacking resource rights |
| Asserting only HTTP status codes | Misses data leaks in bodies or side effects | Inspect bodies, outputs, audits, workflows |
| Testing only async job-creation APIs | Workers may leak data after `202` | Follow through to terminal states and outputs |
| Patching code without adding regression tests | Bugs return in later releases | Convert findings into owned tests with IDs |
| Claiming prod safety from unit test passes | Gateways, queues, IAM, configs untested | Layer integration/E2E and deployment checks |
| Retrying failing security tests until green | Hides intermittent security bugs | Separate eventual consistency from true `FAIL` |
| Leaving flaky tests disabled indefinitely | Silent loss of coverage | Time-bound quarantine with owner and review |
| Treating `NOT_RUN` as `PASS` | Shipping without evidence | Gates must surface missing data |
| Seeding customer data or prod tokens in tests | Creates fresh exposure during testing | Isolated synthetic data, least privilege, redaction |
| Unlinking tests from releases/artifacts | Evidence from A falsely covers B | Bind commit, digest, and config |
| Editing expected results to match new code unreviewed | Security baseline silently erodes | Require requirement/risk review before oracle changes |
| Counting raw passes | Masks single high-risk failure | Risk-weighted decisions and gap tracking |
| Ignoring old releases, workers, or regions | Exposure persists outside test targets | Maintain asset and deployment inventories |
| Closing findings upon PR merge | Patch remains unverified live | Retest, verify rollout, record closure proof |
| Deleting negative tests after clean DAST | Business logic goes untested | DAST complements, never replaces custom tests |

## 21. Checklist for designing and operating security regression tests

- [ ] Specific security objective, risk, and requirement mapped for each test group.
- [ ] Confirmed findings backed by reproducible tests wherever safe and feasible.
- [ ] Tests carry stable IDs, owners, scopes, triggers, and requirement links.
- [ ] Preconditions, acts, expected outcomes, and postconditions defined.
- [ ] Positive controls verify valid fixtures and paths work.
- [ ] Authorization tests include negative cases using valid under-privileged principals.
- [ ] Oracles inspect sensitive data and side effects beyond status codes.
- [ ] Sync/async flows, queues, caches, downloads, and exports covered per risk.
- [ ] Tokens, roles, tenants, object ownership, and session states verified.
- [ ] Test data isolated, cleaned up, and free of real secrets or customer data.
- [ ] Tests cause zero out-of-scope side effects.
- [ ] Scanner/DAST coverage and limitations verified when cited.
- [ ] Mandatory tests never skip silently or convert failures to PASS.
- [ ] Flakiness actively reduced; security assertions never retried until green.
- [ ] Suites and CI gates protected against unauthorized edits or bypasses.
- [ ] Results bound to exact commit, build, artifact digest, config, and environment.
- [ ] Fixes retested on new versions and verified across target deployments.
- [ ] Findings and exceptions carry owners, deadlines, and closure evidence.
- [ ] Regression suites trigger on code, dependency, policy, or architecture edits.
- [ ] Untested areas record rationales, compensating plans, and owners.
- [ ] Release decisions state met vs. unmet requirements and residual risk.
- [ ] Post-incident reviews add tests or refine oracles after production escapes.

## 22. Practical scenarios

### Scenario A: False `404` test

User B calls the API to read `doc-a`, gets `404`, and the test passes—yet `doc-a` was never seeded in the test DB. Can you conclude tenant isolation passed?

**No.** The test never proved the object existed. Add a positive control for user A or fixture verification, followed by a negative test with user B holding a valid token.

### Scenario B: Fix merged while old worker remains live

API security regressions pass on the latest commit, while a production region still runs an older export worker image. Can cross-tenant exposure be closed globally?

**No.** Verify async paths and live running artifacts. Staging/commit passes do not prove fleetwide remediation.

### Scenario C: Flaky authorization test

A test occasionally leaks tenant A's document to user B, yet passes on the second retry. The team wants to bump retries until green. Is that valid?

**No.** Even one observed data leak requires investigation. Preserve evidence and examine race conditions, cache/session mix-ups, and environment state—never retry away unauthorized access.

### Scenario D: Changing requirements

The product adds approved cross-tenant sharing. Old tests reject all cross-tenant reads. Should the test simply be deleted?

**No.** Define the new sharing policy: who can grant, approve, or revoke access, on which documents, for what duration, and with what rights. Update tests for authorized sharing while preserving negative tests for unapproved sharing.

### Scenario E: DAST reports zero findings

Staging DAST returns 0 findings, yet `T-ASYNC-01` did not run because the worker was down. Can export authorization be marked satisfied?

**No.** DAST cannot substitute for missing workflow tests. Record incomplete coverage and handle via gates or authorized exceptions.

### Scenario F: Dependency CVE patched

A parser library upgraded and SCA no longer flags the CVE, yet file-handling error regression tests did not run. Is behavior fully verified?

**Not yet.** SCA confirms version/advisory resolution; security regressions verify runtime behavior, resource limits, and workflow integrity proportionate to requirements and risk.

### Scenario G: Export returns `202`

A cross-tenant export request returns `202`; the test checks only the initial response and reports "no bugs." Why is that insufficient?

The worker may still process unauthorized data asynchronously. Inspect terminal states, outputs, download rights, and side effects—or tighten requirements and tests so the API rejects upfront per contract.

### Scenario H: Security tests skipped in an emergency release

A hotfix ships and CI skips mandatory authorization tests because test accounts are missing. A developer wants to manually flip status to PASS. What should happen?

Record the missing evidence; provision fixtures or run approved alternative checks, assess risk, assign an owner and deadline, or block the release if mandatory. Never convert `NOT_RUN` into `PASS`.

### Scenario I: Closing a logging bug on PR merge

Token logging was fixed in source, yet log tests ran only against a mock logger. Is that enough to prove production logs leak zero tokens?

**Not yet.** Mocks test code logic, not live logging pipelines or configs. Test with synthetic tokens in representative configs and verify deployed versions in scope.

### Scenario J: 99% regression pass rate

Out of 200 tests, 198 PASS, one is `NOT_RUN`, and one is `FAIL_SECURITY` involving admin permissions. Should the release ship under a 99% pass threshold?

**Never decide by aggregate percentage.** A single critical permission `FAIL` can mandate `BLOCK`, while `NOT_RUN` leaves an unassessed gap. Decide by security requirements, policy, risk, and evidence.

## 23. Conclusion

**Regression security testing** translates security requirements, invariants, and confirmed vulnerabilities into repeatable checks as systems evolve. In **Dynamic testing**, its core value lies in **observing live application behavior**—especially across authentication, authorization, sessions, async flows, sensitive data, and configurations.

A credible suite requires **explicitly owned fixtures, positive/negative controls, precise security oracles, side-effect controls, deterministic stability, representative environments, and traceability to commits, artifacts, and releases**. Failures, skipped tests, and exceptions must stay distinct; fixes apply strictly within verified deployment scope.

In **SECURITY_SECURITY_ASSURANCE**, regression security tests are not "checked boxes." They are **reproducible evidence** supporting arguments that verified controls continue meeting security objectives across releases, while honestly exposing unverified gaps and residual risk.

**A security regression test holds value not simply because it stays green today, but because it is accurate enough to turn red whenever a critical security property breaks—and traceable enough to help teams fix the exact risk on the exact running system.**
