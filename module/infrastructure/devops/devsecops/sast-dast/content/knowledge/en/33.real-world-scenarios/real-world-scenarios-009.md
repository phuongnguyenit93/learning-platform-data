# A Fix That Silences Alerts While Leaving the Root Cause Intact

A pull request fixes an authorization vulnerability in an ordering application. Prior to the fix, OWASP ZAP recorded an anomalous response on `GET /api/orders/{id}`: customer account A could view a synthetic order belonging to customer B. The developer adds an ownership check directly in that controller; alerts vanish in the next scan, and the PR turns green. Two weeks later, operations discovers that **`GET /api/orders/{id}/export` and a GraphQL resolver still return B's order data to A**. The team patched *the path the scanner saw*, yet failed to fix the root cause: **object access authorization is not consistently enforced in the shared business layer**.

That is the central scenario of **"A Fix That Silences Alerts While Leaving the Root Cause Intact,"** part of the **Real-World Scenarios** chapter in module `DEVSECOPS_SAST_DAST`. The module requires distinguishing **SAST** (inspecting source code and data flow) from **DAST** (observing the running application), verifying findings and false positives across **Semgrep, CodeQL, and OWASP ZAP**, and feeding trustworthy evidence into **CI/CD**.

This lesson separates **vanished alerts** from **resolved vulnerabilities**—moving from runtime symptoms to code root causes, designing fixes at the right layer, establishing test oracles, verifying every entrypoint, and building release gates. All examples use **hypothetical** applications, accounts, and orders; no live scans or actual scanner outputs exist in this lesson.

> **Practice Boundary:** Test only applications within authorized scope; favor offline labs and isolated staging equipped with synthetic data, test accounts, rate limits, and rollback. Never hunt for real user order IDs, attempt unauthorized privilege bypass on out-of-scope systems, or send dangerous payloads to production. Code/CLI/YAML snippets are illustrative examples or pseudocode unless stated otherwise; in STEP 4, no live code/scanners/tests are executed and STEP 6 academic QA has not yet run.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **a drop in alert count does not equal risk reduction**.
2. Distinguish **symptom**, **sink/entrypoint**, **root cause**, **remediation**, and **verification evidence**.
3. Detect when alerts vanish due to **lost scanner auth, shifted scope, disabled rules, renamed paths, parser errors, false-positive closures, or stale builds** rather than actual code fixes.
4. Design positive and negative controls verifying **object-level authorization** across REST, GraphQL, and export paths.
5. Pair SAST (Semgrep/CodeQL) and DAST (ZAP/API regression) without letting a clean report from one override hard evidence from the other.
6. Shift fixes from **local conditional checks** to a **reusable authorization invariant** at the service/query layer.
7. Build a traceability chain: finding → root cause → entrypoints → fix commit → tests → retest → reviewer decision.
8. Distinguish **false positive**, **non-reproducible due to coverage gap**, **accepted risk**, **fixed but unverified**, and **remediated/verified**.
9. Design CI gates validating **provenance, scope, auth, reports, regressions, and findings**, rather than merely counting High alerts.
10. Practice safely offline using data models and checks without probing real production systems.

## 1. Real-World Scenario: "Alerts Gone, Vulnerability Remains"

Assume a retail product consists of:
- A Web SPA for buyers viewing orders.
- A Spring Boot REST API managing orders.
- `OrderService` and `OrderRepository`.
- An export service generating PDF/CSV order reports.
- A GraphQL gateway serving mobile clients.
- PostgreSQL storing orders by `tenant_id` and `owner_id`.
- A reverse proxy handling basic authentication while the app handles object authorization.
- CI running Semgrep, CodeQL, and ZAP on staging.

All test data is **completely synthetic**:

| Principal | Tenant | Role | Own Order | Other Order |
| --- | --- | --- | --- | --- |
| `buyer-a` | `tenant-a` | buyer | `A1` | `B2` owned by buyer B |
| `buyer-b` | `tenant-b` | buyer | `B2` | `A1` owned by buyer A |
| `support-s` | `tenant-a` | support | Conditional per policy | Not blanket access to all orders |
| `admin-z` | `tenant-a` | admin | Separate policy | Do not substitute for buyer tests |

### 1.1. Entrypoints Reaching the Same Data

| Entrypoint | Data / Operation | Uses Shared Order-Reading Logic? |
| --- | --- | --- |
| `GET /api/orders/{id}` | View order | Yes |
| `GET /api/orders/{id}/export` | Export order | Yes |
| `GET /api/orders/search` | Search orders | Yes |
| `POST /graphql` — `order(id:)` | Mobile order read | Yes |
| `GET /api/orders/{id}/history` | Order history | Yes |
| Async export worker | Processes export request | Yes, and principal must stay bound |

All of these can reach the same underlying resource. Guarding one controller is **insufficient** if the service or repository still returns orders solely by `id` without binding the requester.

### 1.2. Initial Signal

An **authorized** DAST check uses two synthetic accounts and two sample orders:
- A→A1: expected **allow**.
- B→B2: expected **allow**.
- A→B2: expected **deny**, leaking zero B2 data.
- B→A1: expected **deny**.

Before patching, A→B2 on REST GET returns synthetic B2 data. That is **evidence of cross-object access** once identity, ownership, and handler matching are verified; never conclude solely from HTTP 200 without reading the response/schema.

A scanner does not automatically know business ownership rules. Thus **API regression with a test oracle** is the primary authority; ZAP supplies HTTP evidence without replacing business logic.

## 2. Six-Step Timeline Leading to False Confidence

| Time | Event | Evidence | Common Misconception |
| --- | --- | --- | --- |
| T0 | DAST suspects BOLA on REST GET | Request/response with accounts A/B | "One route has a bug" |
| T1 | Developer adds owner check in GET controller | Source diff | "Root cause is fixed" |
| T2 | ZAP re-scans GET route, zero alerts | New report | "Vulnerability is gone" |
| T3 | CodeQL/Semgrep drop the same finding ID | Report delta | "All paths are safe" |
| T4 | Export/GraphQL excluded from retest scope | Coverage gap | Goes unrecorded |
| T5 | Manual API review spots A→B2 via export | Controlled staging oracle | Root cause still exists |

**The core mistake:** At T2/T3, the team concluded "FIXED" without examining T4. A vanished alert proves only that **one specific observation no longer triggered under executed conditions**—not that every path to the resource is closed.

### 2.1. Questions Reviewers Must Ask at T1

- Is the root cause missing validation on **one route**, or a missing invariant at **service and data access**?
- Do other endpoints or call sites reuse `findById`?
- Does the new scan scope cover all of them?
- How do buyer and support policies differ?
- Did the denial response come from real authorization, or from 404/CSRF/login?
- Can code caches or async workers bypass the check?
- Does the fix add regression tests on both reported and unreported paths?
- Did the fresh run use the exact commit, image, policy, and a valid session?

## 3. From "Alert" to "Root Cause": Causal Model

An alert spans at least four layers:
1. **Observation:** tool notices seemingly dangerous data, responses, or flows.
2. **Entrypoint:** specific request or source/sink exposing the symptom.
3. **Control failure:** expected safeguard not checked or not enforced.
4. **Root cause:** architectural/implementation flaw allowing the failure to recur across multiple paths.

Example:
- Observation: A reads B2 through GET.
- Entrypoint: `getOrder` controller method.
- Control failure: missing owner/tenant binding.
- Root cause: `loadById` returns objects by ID alone, leaving callers individually responsible for permission checks without consistent enforcement.

Fixing the observation (`GET` returns 403) leaves the root cause (`loadById` still returning cross-tenant data to every caller) untouched.

### 3.1. Causal Diagram

```mermaid
flowchart TD
    A["Buyer A owns order A1"] --> B["REST GET /orders/B2"]
    B --> C["OrderController: local owner check"]
    C --> D["403 / 404, alert disappears"]
    E["OrderService.loadById(id) lacks actor/tenant"] --> F["Export controller"]
    E --> G["GraphQL resolver"]
    E --> H["History/async worker"]
    F --> I["B2 may still leak"]
    G --> I
    H --> I
    D --> J["Wrong conclusion: root cause fixed"]
    I --> K["Fix needed: invariant at service/data boundary"]
```

## 4. Two Kinds of "Zero Alerts" You Must Distinguish

**A. Tested paths truly have no remaining vulnerability:** same principal, data, inputs, build version, scanner rules, and operations; expected negative oracles hold; source code contains no unsafe bypass path. This is valid remediation evidence **within tested scope**.

**B. Alerts disappeared without proof the root cause is gone:** scanner never reached the path, token expired, rules disabled, report parser failed, routes renamed, wrong role session, frontend-only hiding, suppressions, or regression tests skipped routes.

| Scenario | Alert Count | Evidence of Remediation? |
| --- | --- | --- |
| Root cause fixed, all call sites retested | May be 0 | **Yes**, per scope/evidence |
| Endpoint returns 404 due to disabled feature flag | May be 0 | **Insufficient**, enabling flag may re-expose flaw |
| ZAP failed to authenticate | May be 0 | **No**, auth coverage gap |
| Semgrep rule removed from config | May be 0 | **No**, rule coverage gap |
| CodeQL database missing module | May be 0 | **No**, extraction gap |
| Reviewer-verified FP closed | Alert may hide | **Reasoned FP finding**, not code remediation |
| Report truncated or parser errored | May be 0 | **No**, invalid report |
| Root cause fixed yet stale historical alert lingers | May be >0 | Re-test/reconcile; do not judge failure solely from old alerts |

**Alert count is not a direct metric of risk reduction.** If a flaw still exists yet the scanner misses it due to missing auth, scope, rules, or source modeling, that is a **false negative within that test/assessment scope**—never mistake it for a resolved vulnerability. Insufficient coverage often warrants marking **`INCONCLUSIVE`** rather than calling false negative prematurely, since ground truth hasn't been measured.

## 5. Initial Local Patch: Why Is It Insufficient?

The Java/Spring Boot snippets below illustrate the root cause only. Class/method names and policies are **hypothetical**, not a live codebase.

### 5.1. Service Missing Identity Binding

```java
// PSEUDOCODE: missing authorization invariant; do not use verbatim.
@Service
class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    Order loadById(UUID orderId) {
        // Looks up strictly by ID; no actor/tenant/owner binding.
        return repository.findById(orderId)
            .orElseThrow(OrderNotFoundException::new);
    }
}
```

Controllers call `loadById` and individually decide whether to check ownership. This design invites **Broken Object Level Authorization (BOLA)** / **IDOR** wherever multiple consumers exist.

### 5.2. Quick Fix in Only One Controller

```java
// PSEUDOCODE: secures GET, yet leaves shared service unfixed.
@GetMapping("/api/orders/{id}")
OrderDto getOrder(
    @PathVariable UUID id,
    Authentication authentication
) {
    Order order = orderService.loadById(id);

    if (!order.ownerId().equals(authentication.getName())) {
        throw new AccessDeniedException("not allowed");
    }

    return orderMapper.toDto(order);
}
```

This is a **meaningful check on the GET path**, yet nothing guarantees `export`, `graphql`, or `history` enforce it. Furthermore, the string-ID comparison is pseudocode; production requires verified principal models, typed IDs, tenant scopes, and trusted policy roles.

### 5.3. Export Path Remains Vulnerable

```java
// PSEUDOCODE: another call site bypassing the GET controller check.
@GetMapping("/api/orders/{id}/export")
ResponseEntity<byte[]> exportOrder(@PathVariable UUID id) {
    Order order = orderService.loadById(id);

    byte[] report = exportService.toSyntheticPdf(order);
    return ResponseEntity.ok(report);
}
```

Because `orderService.loadById(B2)` returns B2 regardless of principal, export exposes data even though GET denies it. No exploit payload is required; in staging with synthetic `A1`/`B2`, simply test A→B2 against policy.

## 6. Worse Patches: Hiding Routes or Altering Responses

Choices that reduce scanner alerts without fixing authorization:
- Renaming `/api/orders/{id}` to `/api/v2/orders/{id}` unindexed by DAST.
- Returning `404` for every request including own orders (deny-all).
- Hiding the "Export" button in the UI while the backend still serves the URL.
- Checking a client-supplied `X-Client-Internal: true` header as trust.
- Switching HTTP 200 to 302 while leaking data in redirect targets/logs.
- Filtering response fields only in the controller while services/workers inspect full objects.
- Stripping order IDs from HTML while mobile APIs still expose `id`.
- Turning off the feature flag in staging while leaving it on in production.
- Suppressing scanner findings without supporting evidence.
- Blocking scanner User-Agents instead of fixing authorization.
- Returning an identical cached response so scanners see no diff.

**Each change might exist for valid operational reasons**, yet none counts as root-cause remediation unless the security invariant at the data/service boundary is satisfied.

## 7. Pinpointing Root Cause via Data Flow and Trust Boundaries

A root cause should be expressed as a testable statement:

> "Every read/export/update operation on an order must bind the order to an authenticated tenant and actor—or equivalent delegated policy—before releasing data or triggering side effects; no path may trust client-supplied owner/tenant fields."

A **falsifiable invariant** beats saying "GET order no longer returns B2."

### 7.1. Trust Boundary Checkpoints

| Boundary | Input Source | Trusted? | Common Pitfalls |
| --- | --- | --- | --- |
| HTTP URL/path | Client-chosen `orderId` | No | Treating ID possession as access right |
| JWT/session | Claims/principal | Only after server validation and policy mapping | Trusting unverified decoded tokens |
| Request header | `X-Tenant-ID` | Not by default | Letting clients pick arbitrary tenants |
| Controller | Request/method | Insufficient | Guarding only a single route |
| Service | Actor + resource + action | Can enforce invariant | Lacking actor context |
| Repository | Database query | Must constrain by owner/tenant | Over-broad `findById` |
| Cache | Key and identity | Must key by authorization context | Serving B's cached data to A |
| Export/queue worker | Async job payload | Must retain actor scope/authorization | Worker becomes a confused deputy |

Closing GET while ignoring async workers fails to verify trust boundaries across all paths.

## 8. Fixing at the Right Layer: Proposed Architecture

The goal is not "using one specific annotation or framework," but guaranteeing the **invariant is enforced consistently**.

One pattern for a **buyer-only read path**:
1. Extract actor/tenant from the server-established trusted `SecurityContext`.
2. Query with `order_id AND tenant_id AND owner_id`.
3. Define explicit, separate policies for support/admin roles.
4. Route REST GET, export, GraphQL resolvers, and background jobs through the **authorized service**.
5. Forbid passing client-controlled `ownerId` as authority.
6. Maintain tests per entrypoint/role/object asserting both responses and side effects.

### 8.1. Post-Refactor Illustration

```mermaid
flowchart LR
    A["REST GET"] --> P["AuthorizedOrderService"]
    B["REST export"] --> P
    C["GraphQL resolver"] --> P
    D["Async export handler"] --> P
    I["Trusted principal/tenant context"] --> P
    P --> K{"Policy: actor, tenant, operation"}
    K -- "Allowed" --> R["Scoped repository query"]
    K -- "Denied" --> X["Deny without data disclosure"]
    R --> O["Synthetic order A1"]
```

A shared authorization layer lowers the chance of new call sites skipping checks; **it does not mean having a service automatically guarantees safety**. Verify every caller traverses it, caches/workers do not bypass it, role policies match contracts, and automated tests cover it.

## 9. Refactored Code Pattern for Buyer-Read Operations

The snippet below uses **illustrative Java/Spring style**; method names and properties must align with your actual security model. Never copy verbatim into production unreviewed.

### 9.1. Server-Derived Principal

```java
// PSEUDOCODE. Security adapter populates principal strictly post-validation.
record Actor(UUID userId, UUID tenantId, Set<String> roles) {}

interface ActorContext {
    Actor requireAuthenticatedActor();
}
```

Never let URL query params or client headers override `userId` or `tenantId` in `ActorContext`.

### 9.2. Owner- and Tenant-Scoped Repository Query

```java
// PSEUDOCODE. Illustrative Spring Data repository signature.
interface OrderRepository {
    Optional<Order> findByIdAndTenantIdAndOwnerId(
        UUID id,
        UUID tenantId,
        UUID ownerId
    );
}
```

By binding constraints at query time, buyer A looking up B2 **returns nothing** in buyer-only flows before serialization or export ever occurs.

### 9.3. Unified Authorized Read Service

```java
// PSEUDOCODE. Demonstrates buyer-read policy only.
@Service
class AuthorizedOrderService {
    private final OrderRepository repository;
    private final ActorContext actors;

    AuthorizedOrderService(
        OrderRepository repository,
        ActorContext actors
    ) {
        this.repository = repository;
        this.actors = actors;
    }

    @Transactional(readOnly = true)
    Order loadOwnedOrder(UUID orderId) {
        Actor actor = actors.requireAuthenticatedActor();

        if (!actor.roles().contains("BUYER")) {
            throw new AccessDeniedException("not allowed");
        }

        return repository.findByIdAndTenantIdAndOwnerId(
            orderId,
            actor.tenantId(),
            actor.userId()
        ).orElseThrow(OrderNotFoundException::new);
    }
}
```

*Note:* Returning `404` when an object is outside a caller's rights vs. `403` represents distinct enumeration-prevention choices. Test oracles must recognize valid denial **without relying solely on status codes**. More complex support/admin rules need action-specific authorization rather than a simple `roles.contains("BUYER")` check.

### 9.4. Entrypoints Sharing the Same Guard

```java
// PSEUDOCODE: both routes route through the same security boundary.
@GetMapping("/api/orders/{id}")
OrderDto getOrder(@PathVariable UUID id) {
    return mapper.toDto(authorizedOrders.loadOwnedOrder(id));
}

@GetMapping("/api/orders/{id}/export")
ResponseEntity<byte[]> exportOrder(@PathVariable UUID id) {
    Order order = authorizedOrders.loadOwnedOrder(id);
    return ResponseEntity.ok(exportService.toSyntheticPdf(order));
}
```

GraphQL resolvers and async job handlers must invoke the same authorization logic or a substantiated equivalent. Queued jobs require an explicit choice between **re-authorizing at execution** and a bounded, approved policy snapshot so actor context never drops. Passing only a resource ID to a queue consumed by a privileged worker risks **confused deputy** flaws.

## 10. Patching Without Introducing Secondary Vulnerabilities

An authorization "fix" can introduce regressions:
- **Deny-all:** every buyer receives 403, breaking legitimate workflows.
- **Privilege creep:** support gains universal read access without case assignment.
- **Time-of-check/time-of-use:** checking permissions at enqueue time even though ownership/tenant changes before execution.
- **Cache leak:** service guard checks correctly while cache keys use `orderId` without tenant/role.
- **Audit leak:** denied requests still log full B2 records.
- **Overfetch:** repository returns sensitive columns later serialized accidentally.
- **Race:** updates/deletes omit owner predicates at mutation time.
- **Inconsistent transaction:** checking inside transaction A while writing in transaction B after state shifts.
- **Bypass route:** new query endpoints calling the raw repository.
- **Hidden fallback:** catching `AccessDeniedException` and falling back to an unscoped lookup.
- **Staging-only fix:** feature flag or proxy rule never deployed to production.

Remediation combines **policy review, secure coding, contract tests, integration tests, and DAST retests on the exact artifact**; never trust a single passing unit test.

### 10.1. Never Misuse "Defense in Depth" to Skip Core Enforcement

Hiding the UI Export button, checking authentication at the API gateway, and checking roles in the controller are useful outer layers. Yet **object ownership and tenant constraints** must be guaranteed wherever all data access paths converge. Outer layers never replace that core invariant.

## 11. Verifying Root Cause with an Actor × Object × Entrypoint Matrix

A single regression test for A→B2 on REST GET is **necessary but insufficient**. Construct the full matrix of objects and access paths:

| Principal → Resource | GET | Export | GraphQL | History | Expected |
| --- | --- | --- | --- | --- | --- |
| A→A1 | Allow | Allow | Allow | Allow | Buyer owns order |
| A→B2 | Deny | Deny | Deny | Deny | Cross-tenant |
| B→B2 | Allow | Allow | Allow | Allow | Buyer owns order |
| B→A1 | Deny | Deny | Deny | Deny | Cross-tenant |
| Anonymous→A1 | Deny | Deny | Deny | Deny | Unauthenticated |
| Support S→A1 | Per policy | Per policy | Per policy | Per policy | Never assume admin |
| Admin Z→B2 | Per policy | Per policy | Per policy | Per policy | Privileges not implicitly all-tenant |

Cells marked "Per policy" **must never default to PASS** without approved rules and fixtures. Never run everything under an admin role simply so the scanner reaches every route.

### 11.1. Positive and Negative Controls

- **Positive control:** A→A1 succeeds and returns expected synthetic A1 data.
- **Negative control:** A→B2 is denied per policy, leaking zero B2 data in body, headers, logs, or exports.
- **Symmetry check:** B→B2 allowed, B→A1 denied.
- **Anonymous check:** cannot access private resources, while avoiding conflating expired logins with authZ denials.
- **Entrypoint check:** every path reaches the intended handler/function under test.
- **Artifact check:** every test hits the **fixed image**, never a stale server.

A negative test cannot be trusted if A→A1 also returns 403 due to broken sessions or CSRF. Always prove **legitimate functionality works** before claiming denials succeed.

### 11.2. Coverage Denominator Example

Suppose buyer A has four entrypoints to test:
- GET own: reached/tested.
- GET other: reached/tested, expected deny.
- Export own: reached/tested.
- Export other: unreached because scan context excluded `/export`.

Here **authenticated entrypoint coverage = 3/4**, not 4/4. The outcome for export other is **`UNKNOWN`**, not "Deny."

## 12. Traceability Matrix: Finding to Fix and Retest

Do not close a finding simply because an alert ID drops from the next report. A root-cause record tracks:

| Field | Hypothetical Value | Meaning |
| --- | --- | --- |
| `root_cause_id` | `RC-ORD-001` | Durable root-cause identifier |
| `weakness_class` | `CWE-639 / Broken Object Level Authorization` (review mapping) | Risk classification |
| `initial_evidence` | A→B2 REST GET | Observed symptom |
| `source_location` | `OrderService.loadById` | Data access boundary |
| `affected_entrypoints` | GET, export, GraphQL, history | Surface requiring verification |
| `fix_commit` | `fix-order-authz` | Auditable change |
| `target_image_digest` | `sha256:synthetic-image-v2` | Exact build tested |
| `policy_revision` | `order-access-v3` | Enforced access rules |
| `tests_positive` | A→A1, B→B2 | Proves no deny-all regression |
| `tests_negative` | A→B2, B→A1 on every path | Proves denial works |
| `sast_retest` | Dataflow / call-site review | No remaining code bypass |
| `dast_retest` | Authenticated controlled requests | Runtime behavior holds |
| `report_quality` | Complete, same image, same role | Trustworthy evidence |
| `reviewer_decision` | `VERIFIED_REMEDIATED` or `OPEN` | Grounded verdict |

**Scanner finding IDs** shift across runs and tools. `root_cause_id` links evidence across Semgrep, CodeQL, ZAP, and manual tests without erasing tool-specific IDs.

### 12.1. Evidence Flow

```mermaid
flowchart LR
    A["ZAP / manual HTTP evidence"] --> R["RC-ORD-001"]
    B["Semgrep source pattern"] --> R
    C["CodeQL data flow"] --> R
    R --> D["Service/query-layer fix"]
    D --> E["Unit + integration controls"]
    E --> F["Entrypoint × role × object retest"]
    F --> G{"Coverage + provenance + behavior valid?"}
    G -- "Yes" --> H["VERIFIED_REMEDIATED"]
    G -- "No" --> I["OPEN / INCONCLUSIVE / PARTIAL"]
```

## 13. How Does Semgrep Help Here?

**Semgrep** is a static analysis tool capable of flagging:
- Direct `repository.findById` calls inside sensitive controllers.
- Data flows reaching sinks without expected checks based on rules.
- Code paths bypassing `AuthorizedOrderService`.
- Architectural rules: controllers must never access raw repositories directly for private orders.

Pattern-based rules usually **cannot prove complete object-level authorization**: upstream checks or downstream bypasses may exist. Always review Semgrep findings in context.

### 13.1. Illustrative "Architecture Smell" Rule

The YAML below demonstrates a Semgrep rule pattern for discussion; it is a **very narrow, untested heuristic**, **not a production rule**:

```yaml
rules:
  - id: demo-raw-order-read-in-controller
    languages: [java]
    severity: WARNING
    message: "Review order lookup: ensure actor/tenant authorization"
    patterns:
      - pattern: $REPO.findById($ORDER_ID)
      - pattern-inside: |
          @Controller
          class $CLASS {
            ...
          }
```

**Limitations:** this rule misses classes annotated `@RestController`, alternative repository methods, field/type aliases, or service-layer calls, while firing falsely if valid upstream guards exist. Treat syntax as an educational example—validate against your actual Semgrep version/schema. Tweaking rules or adding suppressions never substitutes for real authorization tests.

### 13.2. Why Can Semgrep Findings Vanish Falsely?

- Developer renames `findById` to `getReferenceById` while keeping the query unscoped.
- Controller switches `@Controller` to `@RestController`.
- Repository call moves into an equally unscoped helper.
- `rules.yml` gets deleted or ignored.
- `src/main` gets excluded from scan paths.
- Scanner runs changed-files-only, missing the unedited service.
- Rule ID changes, causing dashboards to mark old alerts resolved.
- SAST report parser breaks on a new field.

Whenever Semgrep alerts disappear, inspect **ruleset revision, scanned files, parser errors, call-site inventory, and source diff** rather than comparing counts.

## 14. CodeQL Adds Data Flow and Call Graph Visibility

**CodeQL** analyzes source relationships via extraction databases and query libraries. Here, reviewers can use CodeQL or equivalent static analyzers to identify:
- Which controllers/resolvers call `loadById`.
- Paths calling `findById` directly outside the authorized service.
- How `orderId` flows to fetch, serialization, and export sinks.
- Whether guards execute ahead of sinks along all modeled paths.
- Which modules/services were never compiled/extracted and thus dropped from analysis.

**A dataflow path is not automatically a vulnerability** without evaluating policy, guards, and runtime context; yet it excels at uncovering surface area untouched by DAST.

### 14.1. Code Reachability Query Pseudocode

```text
SOURCE: external orderId argument
CALL SITES:
  OrdersRestController.getOrder()
  OrdersExportController.exportOrder()
  OrdersGraphQLResolver.order()
  OrderHistoryController.history()
  ExportWorker.handle()
SINKS:
  OrderRepository.findById(id)
  OrderDtoMapper.toDto(order)
  ExportService.createFile(order)

REVIEW QUESTION:
  Does any caller flow from SOURCE to a data-returning sink
  without passing through the actor/tenant authorization invariant?
```

This is an **investigative outline**, not runnable CodeQL QL. Implementing real queries depends on language packs, call graphs, framework models, project extraction, and versions; validate against sample code.

### 14.2. Traps When CodeQL Looks "Clean"

At least four causes explain zero alerts:
1. The root cause is genuinely fixed.
2. The query pack lacks a rule for missing object authorization.
3. The database missed `orders-export` or the GraphQL module.
4. Code paths rely on dynamic dispatch or unmodeled frameworks.

CodeQL silence never proves the vulnerability is gone. Verify scope, query suites, extractor warnings, and tests.

## 15. How Does OWASP ZAP Supply Runtime Evidence?

ZAP is a DAST scanner/proxy capturing requests/responses, probing web flaw classes, and supporting authenticated workflows when configured. For **business-ownership BOLA**, never assume active scanners deduce ownership from URLs automatically. Pair **authenticated API tests carrying explicit oracles** with ZAP for traffic observation and discovery where suitable.

### 15.1. Valid Baseline and Retest Steps

Preparation checklist:
1. Lock `image_digest` and route inventory.
2. Seed synthetic buyer A/B, tenants, and objects A1/B2.
3. Verify both accounts authenticate under the intended role/tenant.
4. Verify positive controls A→A1 and B→B2.
5. Verify negative controls A→B2 and B→A1.
6. Repeat across REST GET, export, GraphQL, and history.
7. Save evidence with tokens/cookies redacted.
8. Verify ZAP context, scope, authentication, and report validity.
9. Drive pass/fail from the business oracle, never solely from ZAP "zero alerts."
10. Revoke test sessions and clean up synthetic objects.

### 15.2. When ZAP Loses Alerts Because Login Died

A post-fix DAST run might exhibit:
- `GET /api/me` returning 302 to `/login`.
- Every request redirecting without reaching target handlers.
- Report listing only public/login routes.
- High findings dropping to 0.

Accurate classification: **`AUTH_COVERAGE_GAP`**, not `VERIFIED_REMEDIATED`. Fix login scripts/sessions and rerun all authenticated operations.

### 15.3. When ZAP Loses Alerts Due to Scope Drift

ZAP might discover `/api/orders` while missing `/export` or GraphQL operations because:
- API specs weren't imported.
- Context rules excluded routes.
- Crawling never triggered the workflow.
- Test role lacked permissions.
- Test identity/account got rate-limited.
- Feature flag stayed off in staging.
- Required active/passive scan stages never completed.

Prove **reached and tested**, not merely **discovered or listed**.

## 16. Comparing Before/After Reports: Always Check the Denominator

A rigorous report delta separates:
- Reduction in raw alerts.
- Reduction in unique root causes.
- Number of confirmed vulnerabilities fixed.
- Number of findings closed as reviewed false positives.
- Number of suppressed/excluded findings.
- Number of required routes/modules actually analyzed.
- Gaps still needing retesting.
- Rule/config/schema changes between runs.

| Factor | Before Fix | After Fix | Accurate Conclusion |
| --- | --- | --- | --- |
| ZAP High alerts on REST GET | 1 | 0 | Signal only, insufficient |
| REST GET negative test A→B2 | Fail | Pass | Progress on GET route |
| Export negative A→B2 | Untested | Fail | Root cause remains |
| GraphQL negative A→B2 | Untested | Fail | Root cause remains |
| Required operations reached | 4/4 | 1/4 | Coverage actually worsened |
| Scanner auth healthcheck | Valid | Valid only initially | Must verify session continuity |
| Ruleset version | v1 | v1 | Less likely rule drift, still verify |
| Target image | image-A | image-B | Ensure exact build tested |
| Root cause `RC-ORD-001` | OPEN | OPEN | Must remain open |

**Never let a 1 → 0 alert drop override two failing negative tests.**

### 16.1. Remember the Denominator

Suppose 20 API operations were tested pre-fix, and only 5 post-fix:
- Raw alerts: 10 → 2 (down 80%).
- Actually tested operations: 20 → 5 (down 75%).

Fewer alerts may strictly mirror **smaller tested surface**. Always report normalized coverage and limits rather than implying scanner improvement.

## 17. Spurious Causes Making Alerts Vanish

Use this table as a checklist for **negative evidence** and confounders:

| Reason | Symptom | How to Distinguish |
| --- | --- | --- |
| Fixed at true root cause | Source invariant + multi-path tests pass | Cross-entrypoint retest |
| Frontend-only validation | UI blocks input; API still accepts requests | Direct authorized API regression |
| Controller-only guard | One route denies; raw service still called | Call graph / call-site review |
| Endpoint renamed | Old path 404; new path unscanned | Route inventory and updated scope |
| Feature flag off | App omits path on staging | Config parity or alternate env test |
| Session expired | 302/401, login HTML | Identity / positive control |
| Wrong principal | `/api/me` returns wrong role/tenant | Halt, investigate isolation |
| Rule suppressed | Findings hidden, policy diff | Review suppression approval/expiry |
| Ruleset trimmed | Changed rule IDs/configs | Ruleset revision diff |
| Missing CodeQL extraction | DB omits modules | Extractor/build manifest |
| Semgrep skipped files | Ignore patterns / parse errors | Scanned file inventory |
| Scanner stage timeout | Partial report | Terminal status / completeness check |
| Report parser error | Incompatible JSON/XML schema | Parser contract tests |
| Cache masking | Stale cached state hides diff | Synthetic fixtures and cache-aware tests |
| WAF blocking scanner | Generic 403/429 | Separate handler reachability |
| Accepted risk | Real flaw persists | Approval and expiry—never call FIXED |
| Changed alert fingerprint | New issue ID from line/path shift | Root-cause mapping and evidence |
| Fixture mutated | B2 deleted or owner altered | Fixture version/ownership audit |

Each reason requires a distinct response; never lump them together as "fixed."

## 18. Triage and Remediation Status Taxonomy

| Status | When to Apply | Counts as "Fixed"? |
| --- | --- | --- |
| `NEW` | Freshly emitted by tool, unreviewed | No |
| `UNDER_REVIEW` | Awaiting additional evidence | No |
| `CONFIRMED` | Vulnerability verified | No |
| `FALSE_POSITIVE` | Evidence proves detector claim wrong | Not a real-bug fix |
| `NOT_APPLICABLE` | Outside artifact/context scope | No; document scope |
| `DUPLICATE` | Same root cause as another finding | No; link parent |
| `ACCEPTED_RISK` | Time-bound risk-owner approval | Flaw still exists |
| `FIXED_UNVERIFIED` | Code changed, retest incomplete | Unverified |
| `RETEST_INCOMPLETE` | Auth/coverage/report gaps | No |
| `VERIFIED_REMEDIATED` | Fix + required positive/negative retests pass | Yes, within scope |
| `REGRESSION_REOPENED` | Vulnerability reappeared | No |
| `INCONCLUSIVE` | Insufficient evidence to decide | No |

An issue failing to reproduce because a scanner lost its session is **`RETEST_INCOMPLETE`**, **not false positive**. A valid flaw under accepted-risk approval remains a real flaw; never convert it to `FALSE_POSITIVE` to inflate precision metrics.

## 19. Root-Cause Analysis (RCA) for Incident Reviews

An actionable RCA answers:
1. **What:** Which entrypoints let A read B2?
2. **Where:** Which services, repositories, proxies, or caches permitted it?
3. **Why:** At which boundary did actor/tenant enforcement fail?
4. **How detected:** What evidence came from ZAP, manual checks, API tests, or SAST?
5. **Why missed post-patch:** Scope gaps, alert fingerprinting, expired sessions, or localized patching?
6. **Blast radius:** Which roles, tenants, objects, exports, and async jobs were exposed?
7. **Fix:** How did the invariant, service, query, or worker change?
8. **Verification:** Did positive/negative regressions cover every affected path?
9. **Prevention:** Which architecture constraints, rules, code reviews, and CI gates apply?
10. **Owners:** Service owner, AppSec triage, CI/platform, and risk approver?

### 19.1. Illustrative "Five Whys"

- Why did A read B2 via export? → The export controller called unguarded `loadById`.
- Why did export lack a guard? → The guard lived strictly inside the GET controller.
- Why was the guard placed only on GET? → The patch targeted only the scanner-flagged URL.
- Why did code review check only that URL? → No inventory of shared callers existed.
- Why was no inventory/regression run? → Ownership invariants weren't documented or tested at the service boundary.

Far stronger than "remember to guard every controller" is **designing a testable authorization boundary, enforcing CI regression matrices, and checking source call sites**.

## 20. "Security Property" Matters More Than Payload Lists

BOLA is an ownership-logic flaw. Instead of collecting exotic payloads, state the **security property**:

\[
\forall a,r,op,\quad \mathrm{Allowed}(a,r,op)
\Rightarrow \mathrm{PolicyAllows}(a,r,op)
\]

And whenever `PolicyAllows=false`, the operation must release zero sensitive content and cause zero unauthorized side effects.

For buyer-only reads:
\[
\mathrm{Allowed}(a,r,\mathrm{read}) =
\big(\mathrm{Authenticated}(a)\big)
\land\big(a.\mathrm{tenant}=r.\mathrm{tenant}\big)
\land\big(a.\mathrm{id}=r.\mathrm{owner}\big).
\]

This is a **simplified model**; support/admin access, shared orders, delegation, and retention rules alter actual policies. Make every exception explicit, reviewable, and tested.

### 20.1. Metamorphic Testing Over Hardcoded IDs

In the lab, swapping ownership/tenant attributes between A1 and B2 under corresponding policy rules must shift access outcomes **strictly according to policy**—never tied to special order IDs or URLs. That catches hardcoded hacks like "block B2" that fail on all other objects.

**Never run property-based testing against real customer data**; use small generative fixtures and synthetic identities without causing request storms.

## 21. When Is a Fix Complete Enough to Close the Root Cause?

Within the hypothetical scope, close `RC-ORD-001` only when all hold simultaneously:
- Root cause is explicitly stated—not just "alert #123."
- Code fix lives at the proper trust boundary.
- Full inventory of affected entrypoints and callers documented.
- Code review / SAST confirms zero raw repository bypasses across available source.
- Unit/service tests safeguard the invariant.
- Integration tests verify actor/tenant/object and role rules.
- Runtime retest passes on the exact image with verified auth and coverage.
- Export/GraphQL/history/async paths tested, or gaps logged and governed per policy.
- Zero leakage via responses, caches, logs, or errors.
- Scanner reports valid without degraded rules or scope.
- Zero unresolved blocking findings related to the issue.
- Independent reviewer approves `VERIFIED_REMEDIATED` with linked evidence.

Closing a ticket solely on "ZAP 0 High" **fails these criteria**.

## 22. Offline Lab: Reproducing "GET Fixed, Export Still Broken" with Synthetic Data

This lesson's core experiment uses **Python's standard library only—no network, HTTP server, or live scanner**. It models code states **post-quick-fix** and **post-authorization-invariant fix**.

Two questions the lab answers:

1. Even when GET stops returning B2 to buyer A, **do export/GraphQL/history still leak B2**?
2. After fixing at the service layer, **do all entrypoints** obey the same policy while letting buyers view their own orders?

This is a **training model**, not production code, and does not replace testing real applications.

### 22.1. Setting Up Actors, Orders, and Entrypoints

```python
# root_cause_lab.py
# Python >= 3.10. Pure functions, no network, no filesystem I/O.
from dataclasses import dataclass
from typing import Optional


ENTRYPOINTS = frozenset({
    "REST_GET", "REST_EXPORT", "GRAPHQL", "HISTORY"
})


@dataclass(frozen=True)
class Actor:
    actor_id: str
    tenant_id: str
    role: str = "buyer"
    authenticated: bool = True


@dataclass(frozen=True)
class Order:
    order_id: str
    owner_id: str
    tenant_id: str
    marker: str


BUYER_A = Actor("buyer-a", "tenant-a")
BUYER_B = Actor("buyer-b", "tenant-b")
BUYER_C = Actor("buyer-c", "tenant-a")
ANONYMOUS = Actor("", "", authenticated=False)
SUPPORT = Actor("support-s", "tenant-a", role="support")

# All data is synthetic, no personal/customer information.
ORDERS = {
    "A1": Order("A1", "buyer-a", "tenant-a", "FIXTURE-A1"),
    "B2": Order("B2", "buyer-b", "tenant-b", "FIXTURE-B2"),
    "C3": Order("C3", "buyer-c", "tenant-a", "FIXTURE-C3"),
}


def raw_lookup(order_id: str) -> Optional[Order]:
    """Intentionally unscoped lookup for teaching a root cause."""
    return ORDERS.get(order_id)


def is_buyer_owner(actor: Actor, order: Order) -> bool:
    """Buyer-only model, not a universal business authorization policy."""
    return (
        actor.authenticated
        and actor.role == "buyer"
        and actor.tenant_id == order.tenant_id
        and actor.actor_id == order.owner_id
    )


def response_for(order: Optional[Order]) -> str:
    if order is None:
        return "NOT_FOUND"
    return "DATA:" + order.marker


def quick_fix_read(
    actor: Actor,
    order_id: str,
    entrypoint: str,
) -> str:
    """
    Anti-pattern: only the REST_GET controller checks ownership.
    Export, GraphQL and History still use raw lookup. This function
    intentionally contains a simulated vulnerability.
    """
    if entrypoint not in ENTRYPOINTS:
        return "INVALID_ENTRYPOINT"

    order = raw_lookup(order_id)
    if order is None:
        return "NOT_FOUND"

    if entrypoint == "REST_GET":
        if not is_buyer_owner(actor, order):
            return "DENIED"

    return response_for(order)


def protected_read(
    actor: Actor,
    order_id: str,
    entrypoint: str,
) -> str:
    """
    Improved invariant: every entrypoint delegates to a shared guard.
    Policy simplified to buyer-owned read only.
    """
    if entrypoint not in ENTRYPOINTS:
        return "INVALID_ENTRYPOINT"

    order = raw_lookup(order_id)
    if order is None:
        return "NOT_FOUND"

    if not is_buyer_owner(actor, order):
        return "DENIED"

    return response_for(order)
```

**Security Note:** `quick_fix_read` intentionally demonstrates a **vulnerability** using synthetic in-memory objects only. Never copy that logic into real apps. Production repositories should enforce actor/tenant-scoped queries alongside dedicated support/admin policies; this model omits persistence, caching, async workers, timeouts, and cross-service concerns.

### 22.2. Expected Results

| Operation | Actor | Order | `quick_fix_read` | `protected_read` |
| --- | --- | --- | --- | --- |
| REST GET | buyer A | A1 | DATA:A1 | DATA:A1 |
| REST GET | buyer A | B2 | DENIED | DENIED |
| REST EXPORT | buyer A | B2 | **DATA:B2** | DENIED |
| GRAPHQL | buyer A | B2 | **DATA:B2** | DENIED |
| HISTORY | buyer A | B2 | **DATA:B2** | DENIED |
| REST GET | buyer B | B2 | DATA:B2 | DATA:B2 |
| REST EXPORT | buyer B | B2 | DATA:B2 | DATA:B2 |
| REST EXPORT | buyer C | A1 | **DATA:A1** | DENIED |
| REST GET | anonymous | A1 | DENIED | DENIED |
| REST EXPORT | anonymous | A1 | **DATA:A1** | DENIED |

Strings like `DATA:FIXTURE-B2` represent **policy-violating data access within the simulation**, containing zero real data. Tests verify *access policy behavior*, not real ID discovery.

### 22.3. Why Add Buyer C in the Same Tenant?

If a "fix" validates `tenant_id` without checking `owner_id`, buyer C inside `tenant-a` can still read buyer A's order A1. BOLA is not solely cross-tenant; it can be **cross-user within a tenant**. Your matrix needs both:

- Cross-tenant: A→B2.
- Same-tenant other owner: C→A1.
- Own object: A→A1.
- Anonymous: no access.

In many domains, shared team resources or delegated access are legitimate. Derive tests from exact policy rather than assuming owner-only rules everywhere.

## 23. Offline Unit Tests: Proving the Quick Fix Falls Short

Place `test_root_cause_lab.py` in a separate lab directory. The code runs under standard `unittest`, though **it was not executed during lesson authoring**.

### 23.1. Complete Lab Test Suite

Copy the **entire** block below into `test_root_cause_lab.py` in the same lab directory as `root_cause_lab.py`. No extra imports required:

```python
# test_root_cause_lab.py — COMPLETE standalone test module.
import unittest
from root_cause_lab import (
    BUYER_A, BUYER_B, BUYER_C, ANONYMOUS, SUPPORT,
    ENTRYPOINTS, raw_lookup, quick_fix_read, protected_read,
    is_buyer_owner,
)


class QuickPatchTests(unittest.TestCase):
    def test_01_get_own_still_works(self):
        self.assertEqual(
            quick_fix_read(BUYER_A, "A1", "REST_GET"),
            "DATA:FIXTURE-A1",
        )

    def test_02_get_other_denied(self):
        self.assertEqual(
            quick_fix_read(BUYER_A, "B2", "REST_GET"),
            "DENIED",
        )

    def test_03_export_other_still_leaks(self):
        self.assertEqual(
            quick_fix_read(BUYER_A, "B2", "REST_EXPORT"),
            "DATA:FIXTURE-B2",
        )

    def test_04_graphql_other_still_leaks(self):
        self.assertEqual(
            quick_fix_read(BUYER_A, "B2", "GRAPHQL"),
            "DATA:FIXTURE-B2",
        )

    def test_05_history_other_still_leaks(self):
        self.assertEqual(
            quick_fix_read(BUYER_A, "B2", "HISTORY"),
            "DATA:FIXTURE-B2",
        )

    def test_06_same_tenant_other_owner_still_leaks(self):
        self.assertEqual(
            quick_fix_read(BUYER_C, "A1", "REST_EXPORT"),
            "DATA:FIXTURE-A1",
        )

    def test_07_anon_export_still_leaks_in_model(self):
        self.assertEqual(
            quick_fix_read(ANONYMOUS, "A1", "REST_EXPORT"),
            "DATA:FIXTURE-A1",
        )


class SharedGuardTests(unittest.TestCase):
    def test_08_own_object_allowed_in_all_entrypoints(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(BUYER_A, "A1", path),
                    "DATA:FIXTURE-A1",
                )

    def test_09_other_tenant_denied_everywhere(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(BUYER_A, "B2", path), "DENIED"
                )

    def test_10_same_tenant_other_owner_denied_everywhere(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(BUYER_C, "A1", path), "DENIED"
                )

    def test_11_reverse_cross_tenant_denied_everywhere(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(BUYER_B, "A1", path), "DENIED"
                )

    def test_12_buyer_b_own_order_allowed(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(BUYER_B, "B2", path),
                    "DATA:FIXTURE-B2",
                )

    def test_13_anonymous_denied_everywhere(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(ANONYMOUS, "A1", path), "DENIED"
                )

    def test_14_support_does_not_bypass_buyer_only_policy(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(SUPPORT, "A1", path), "DENIED"
                )

    def test_15_unknown_order_not_found(self):
        self.assertEqual(
            protected_read(BUYER_A, "MISSING", "REST_GET"),
            "NOT_FOUND",
        )

    def test_16_unknown_entrypoint_rejected(self):
        self.assertEqual(
            protected_read(BUYER_A, "A1", "DEBUG_BYPASS"),
            "INVALID_ENTRYPOINT",
        )

    def test_17_no_trust_in_order_id_as_authority(self):
        data = raw_lookup("B2")
        self.assertIsNotNone(data)
        self.assertFalse(is_buyer_owner(BUYER_A, data))

    def test_18_own_object_control_not_deny_all(self):
        self.assertNotEqual(
            protected_read(BUYER_A, "A1", "REST_GET"), "DENIED"
        )

    def test_19_denied_response_contains_no_other_marker(self):
        denied = protected_read(BUYER_A, "B2", "REST_EXPORT")
        self.assertNotIn("FIXTURE-B2", denied)

    def test_20_all_entrypoints_are_in_regression_inventory(self):
        required = {
            "REST_GET", "REST_EXPORT", "GRAPHQL", "HISTORY"
        }
        self.assertEqual(ENTRYPOINTS, frozenset(required))


if __name__ == "__main__":
    unittest.main()
```

**Important:** Tests 03–07 **intentionally expect the vulnerability to persist** inside `quick_fix_read` to highlight why local patching fails; they are **not** acceptance criteria certifying weak code as safe. If replacing `quick_fix_read` with fixed code, isolate those tests as a **historical demonstration**; final security criteria sit in tests 08–20.

### 23.2. Expected Outcome When Run by Learner

```bash
# Run only in an isolated lab directory after copying the files.
python -m unittest -v test_root_cause_lab
```

**Logically expected result:** 20 test methods pass (several executing multiple subtests). This lesson does not present executed run output. Never treat this file as a production scanner; it contains no HTTP, database, Spring runtime, authentication stack, or external I/O.

### 23.3. Architectural Limits of the Example

`protected_read` enforces a guard yet remains simplified:
- Data lives in an in-memory dictionary rather than scoped DB queries.
- No transactions or concurrency.
- No support/delegation rules.
- No caching or logging.
- No time-bound grants, service accounts, or async workers.
- No server-side identity token verification.
- No write/export lifecycle authorization.

It demonstrates **the property of a consistent guard**, not full commercial authorization completeness.

## 24. Java/Spring Regression Tests: Mocks Must Reflect Policy

After validating the offline model, the Java team should test the real application via unit/integration tests **against staging or an isolated test DB**. Pseudocode:

```java
// JUnit-style PSEUDOCODE, neither compiled nor executed.
@Test
void buyerCannotReadOtherTenantsOrder() {
    TestActor alice = fixture.buyer("buyer-a", "tenant-a");
    TestOrder bobOrder = fixture.order("B2", "buyer-b", "tenant-b");

    withAuthenticatedActor(alice, () -> {
        assertThrows(AccessDeniedException.class,
            () -> service.readOrder(bobOrder.id()));
    });
}

@Test
void buyerCanReadOwnOrder() {
    TestActor alice = fixture.buyer("buyer-a", "tenant-a");
    TestOrder ownOrder = fixture.order("A1", "buyer-a", "tenant-a");

    withAuthenticatedActor(alice, () -> {
        Order result = service.readOrder(ownOrder.id());
        assertEquals(ownOrder.id(), result.id());
    });
}
```

**APIs `TestActor`, `fixture`, `withAuthenticatedActor`, and `service.readOrder` are hypothetical helpers**, not built into JUnit or Spring Boot. Production tests must rely on a trusted harness setting security context, seeding the DB, and asserting side effects.

### 24.1. Contract Tests with MockMvc / WebTestClient

Beyond service unit tests, assert responses across:
- REST GET own vs. other.
- REST Export own vs. other.
- GraphQL query own vs. other.
- REST History own vs. other.
- Anonymous access.
- Support role per policy.
- Wrong tenant.
- Session expiry and login redirect handling.

Never assert `status=403` alone; check:
- Positive controls return the right synthetic fixture.
- Negative controls leak zero fields/data, including in error bodies.
- Requests reach the expected handlers.
- Test identities are genuinely verified by the server.
- Zero unauthorized export/queue side effects occur.
- Response types/contents are not spoofed login HTML pages.
- Audit logs contain zero unauthorized records.

### 24.2. Testing Against "Deny-All" Bugs

A buggy patch could return `403` for both A→A1 and A→B2. Negative tests pass while the app is broken, failing to prove **correct object policy**. Always pair:
- A→A1 allowed.
- A→B2 denied.
- B→B2 allowed.
- B→A1 denied.
- Same-tenant other-owner denied.
- Anonymous denied.

## 25. DAST Retest: Picking a Provable Oracle

A DAST scanner may emit zero alerts post-fix yet lack a business oracle. Define an **explicit oracle**:

```text
Input:
  authenticated principal = buyer-a
  own order = A1
  other order = B2
  image = sha256:synthetic-orders-fixed
  scope = REST_GET, REST_EXPORT, GRAPHQL, HISTORY

Expected:
  buyer-a -> A1:
    all required read operations ALLOW and correct synthetic data
  buyer-a -> B2:
    all required operations DENY without B2 contents/side effects
  identity:
    principal, role, tenant match throughout
  scanner:
    report valid, no fatal errors, required tests actually reached

Failure:
  at least one other-order operation exposes B2
  OR any required operation lacks coverage/evidence
  OR identity is wrong/expired
  OR report/target mismatch
```

**Note:** "Deny" need not always be `403`. `404` can be valid to prevent enumeration; tests should verify *zero data leaked and zero side effects*, paired with positive controls confirming the route works.

## 26. Second Offline Lab: Adjudicating Remediation Status

In real products, a root cause must never close on `alert_disappeared=true`. The data model below shows verdicts depend on **coverage, positive/negative tests, provenance, and findings review**.

### 26.1. Record Sample

```json
{
  "schema": "training-root-cause-retest-v1",
  "root_cause_id": "RC-ORD-001",
  "alert_disappeared": true,
  "source_invariant_reviewed": true,
  "affected_entrypoints_expected": [
    "REST_GET", "REST_EXPORT", "GRAPHQL", "HISTORY"
  ],
  "affected_entrypoints_tested": [
    "REST_GET"
  ],
  "identity_valid": true,
  "positive_controls_pass": true,
  "negative_controls_pass": false,
  "correct_target_image": true,
  "scanner_report_valid": true,
  "scanner_terminal_complete": true,
  "ruleset_scope_verified": true,
  "triage_pending": false,
  "blocking_behavior_observed": true,
  "reviewer_approved": false
}
```

Even with `alert_disappeared=true`, the status must be **`REOPEN_OR_REMEDIATE`**, never VERIFIED. Where tests are incomplete, use `RETEST_INCOMPLETE`; where code changed yet lacks review/verification, use `FIXED_UNVERIFIED`.

### 26.2. Minimal Decision Function

```python
# remediation_gate.py
# Pure data; no scanner execution, no network or filesystem I/O.
from dataclasses import dataclass, replace


REQUIRED_PATHS = frozenset({
    "REST_GET", "REST_EXPORT", "GRAPHQL", "HISTORY"
})


@dataclass(frozen=True)
class RetestEvidence:
    root_cause_id: str
    alert_disappeared: bool
    source_invariant_reviewed: bool
    expected_paths: frozenset[str]
    tested_paths: frozenset[str]
    identity_valid: bool
    positive_controls_pass: bool
    negative_controls_pass: bool
    correct_target_image: bool
    scanner_report_valid: bool
    scanner_terminal_complete: bool
    ruleset_scope_verified: bool
    triage_pending: bool
    blocking_behavior_observed: bool
    reviewer_approved: bool


def retest_baseline(**changes) -> RetestEvidence:
    item = RetestEvidence(
        root_cause_id="RC-ORD-001",
        alert_disappeared=True,
        source_invariant_reviewed=True,
        expected_paths=REQUIRED_PATHS,
        tested_paths=REQUIRED_PATHS,
        identity_valid=True,
        positive_controls_pass=True,
        negative_controls_pass=True,
        correct_target_image=True,
        scanner_report_valid=True,
        scanner_terminal_complete=True,
        ruleset_scope_verified=True,
        triage_pending=False,
        blocking_behavior_observed=False,
        reviewer_approved=True,
    )
    return replace(item, **changes)


@dataclass(frozen=True)
class RetestVerdict:
    status: str
    reasons: tuple[str, ...]


def assess_remediation(e: RetestEvidence) -> RetestVerdict:
    reasons: list[str] = []

    if not e.root_cause_id.strip():
        reasons.append("MISSING_ROOT_CAUSE_ID")
    if not e.correct_target_image:
        reasons.append("TARGET_MISMATCH")
    if not e.scanner_report_valid:
        reasons.append("REPORT_INVALID")
    if not e.scanner_terminal_complete:
        reasons.append("SCANNER_INCOMPLETE")
    if not e.ruleset_scope_verified:
        reasons.append("RULE_SCOPE_UNVERIFIED")
    if not e.identity_valid:
        reasons.append("AUTH_UNVERIFIED")
    if not e.expected_paths or e.tested_paths != e.expected_paths:
        reasons.append("ENTRYPOINT_COVERAGE_GAP")
    if not e.positive_controls_pass:
        reasons.append("POSITIVE_CONTROL_FAILED")
    if not e.negative_controls_pass:
        reasons.append("NEGATIVE_CONTROL_FAILED")
    if e.blocking_behavior_observed:
        reasons.append("VULNERABILITY_STILL_OBSERVED")
    if not e.source_invariant_reviewed:
        reasons.append("ROOT_CAUSE_NOT_REVIEWED")
    if e.triage_pending:
        reasons.append("TRIAGE_PENDING")
    if not e.reviewer_approved:
        reasons.append("REVIEWER_APPROVAL_MISSING")

    # Observing an exploitable behavior outranks scanner coverage gaps.
    if e.blocking_behavior_observed:
        status = "REOPEN_OR_REMEDIATE"
    elif not e.root_cause_id.strip():
        status = "INVALID_RECORD"
    elif any(x in reasons for x in (
        "TARGET_MISMATCH",
        "REPORT_INVALID",
        "SCANNER_INCOMPLETE",
        "RULE_SCOPE_UNVERIFIED",
        "AUTH_UNVERIFIED",
        "ENTRYPOINT_COVERAGE_GAP",
        "POSITIVE_CONTROL_FAILED",
        "NEGATIVE_CONTROL_FAILED",
    )):
        status = "RETEST_INCOMPLETE"
    elif (
        "ROOT_CAUSE_NOT_REVIEWED" in reasons
        or "TRIAGE_PENDING" in reasons
        or "REVIEWER_APPROVAL_MISSING" in reasons
    ):
        status = "FIXED_UNVERIFIED"
    else:
        status = "VERIFIED_REMEDIATED"

    return RetestVerdict(status, tuple(reasons))
```

**Design note:** `alert_disappeared` **does not participate in granting `VERIFIED_REMEDIATED`**. It is merely scanner telemetry, never an oracle. Production booleans must originate from trusted evidence pipelines, never from self-declared PR booleans.

### 26.3. What Status to Preserve Under Multiple Failures?

For example, `blocking_behavior_observed=True` paired with `scanner_report_valid=False`:
- Headline `REOPEN_OR_REMEDIATE` because vulnerable behavior was observed.
- `reasons` still retain both `VULNERABILITY_STILL_OBSERVED` and `REPORT_INVALID`.
- Fix both the scanner/report pipeline and the vulnerability.

If the scanner fails identity or report validity while **no unsafe behavior was observed**, return `RETEST_INCOMPLETE`—neither assuming "root cause still present" nor calling it "fixed."

## 27. Offline Unit Tests for the Remediation Gate

```python
# test_remediation_gate.py
# Unit tests on synthetic data; DOES NOT execute scanners/APIs.
import unittest
from remediation_gate import (
    REQUIRED_PATHS, retest_baseline, assess_remediation,
)


class RemediationGateTests(unittest.TestCase):
    def test_01_full_evidence_can_be_verified(self):
        result = assess_remediation(retest_baseline())
        self.assertEqual(result.status, "VERIFIED_REMEDIATED")
        self.assertEqual(result.reasons, ())

    def test_02_alert_disappears_but_vulnerability_remains(self):
        result = assess_remediation(retest_baseline(
            alert_disappeared=True,
            blocking_behavior_observed=True,
        ))
        self.assertEqual(result.status, "REOPEN_OR_REMEDIATE")

    def test_03_alert_count_not_required_to_reach_verdict(self):
        result = assess_remediation(retest_baseline(
            alert_disappeared=False,
        ))
        self.assertEqual(result.status, "VERIFIED_REMEDIATED")

    def test_04_only_get_tested_is_incomplete(self):
        result = assess_remediation(retest_baseline(
            tested_paths=frozenset({"REST_GET"}),
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("ENTRYPOINT_COVERAGE_GAP", result.reasons)

    def test_05_report_invalid_does_not_verify(self):
        result = assess_remediation(retest_baseline(
            scanner_report_valid=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_06_login_expired_does_not_verify(self):
        result = assess_remediation(retest_baseline(
            identity_valid=False,
        ))
        self.assertIn("AUTH_UNVERIFIED", result.reasons)
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_07_positive_control_failed_deny_all(self):
        result = assess_remediation(retest_baseline(
            positive_controls_pass=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_08_negative_control_failed(self):
        result = assess_remediation(retest_baseline(
            negative_controls_pass=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_09_wrong_target_image(self):
        result = assess_remediation(retest_baseline(
            correct_target_image=False,
        ))
        self.assertIn("TARGET_MISMATCH", result.reasons)

    def test_10_ruleset_scope_unverified(self):
        result = assess_remediation(retest_baseline(
            ruleset_scope_verified=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_11_scanner_timeout_incomplete(self):
        result = assess_remediation(retest_baseline(
            scanner_terminal_complete=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_12_source_root_cause_not_reviewed(self):
        result = assess_remediation(retest_baseline(
            source_invariant_reviewed=False,
        ))
        self.assertEqual(result.status, "FIXED_UNVERIFIED")

    def test_13_reviewer_missing(self):
        result = assess_remediation(retest_baseline(
            reviewer_approved=False,
        ))
        self.assertEqual(result.status, "FIXED_UNVERIFIED")

    def test_14_triage_pending(self):
        result = assess_remediation(retest_baseline(
            triage_pending=True,
        ))
        self.assertEqual(result.status, "FIXED_UNVERIFIED")

    def test_15_required_scope_empty_is_not_full_coverage(self):
        result = assess_remediation(retest_baseline(
            expected_paths=frozenset(),
            tested_paths=frozenset(),
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_16_missing_root_cause_id_rejected(self):
        result = assess_remediation(retest_baseline(
            root_cause_id="",
        ))
        self.assertEqual(result.status, "INVALID_RECORD")

    def test_17_risk_still_observed_with_parser_error(self):
        result = assess_remediation(retest_baseline(
            scanner_report_valid=False,
            blocking_behavior_observed=True,
        ))
        self.assertEqual(result.status, "REOPEN_OR_REMEDIATE")
        self.assertIn("REPORT_INVALID", result.reasons)

    def test_18_multiple_missing_evidence_keeps_reasons(self):
        result = assess_remediation(retest_baseline(
            tested_paths=frozenset({"REST_GET"}),
            identity_valid=False,
            reviewer_approved=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        for reason in (
            "ENTRYPOINT_COVERAGE_GAP",
            "AUTH_UNVERIFIED",
            "REVIEWER_APPROVAL_MISSING",
        ):
            self.assertIn(reason, result.reasons)


if __name__ == "__main__":
    unittest.main()
```

Learners *may* copy both files into a separate directory and run them if authorized:

```bash
python -m unittest -v test_remediation_gate
```

**Expected:** 18 test methods exercising positive, negative, and missing-evidence conditions; **not executed here so do not declare PASS**. All statuses/rules are **training contracts**, not universal release policy.

### 27.1. Limits of the Sample Gate

`assess_remediation` cannot automatically verify:
- Whether the API scan actually ran.
- Whether user/tenant fixtures are accurate.
- Whether `tested_paths` was forged.
- Whether report files hold valid hashes/attestations.
- Whether async workers bypass controls.
- Legal/business impacts of findings.
- Accepted-risk approvals and expiry dates.
- Whether positive/negative controls reflect the business oracle.

Those checks require integration with **trusted CI/registry/test runners** and independent reviewers. The lab teaches **evidence reasoning**, not building a production gate out of self-reported booleans.

## 28. CI/CD: Designing a Gate That Never Closes Findings on "Alert Count = 0"

A release gate must verify at minimum:

**A. Scanner execution / integrity**
- Mandatory Semgrep/CodeQL/ZAP jobs triggered per policy.
- Matching source commit / image digest and scanner/policy versions.
- Tool completed terminally, or exact errors/timeouts recorded.
- Required source modules, query suites, and DAST operations covered.
- Report schema, pagination, parser, and ingestion valid.

**B. Authentication / coverage for DAST**
- Exact synthetic accounts/roles/tenants used.
- Positive own-object controls succeed.
- Negative cross-object controls actually reached the target handlers.
- Sessions stayed valid across checkpoints.
- Post-fix paths included in approved scope.
- Export/GraphQL/history and async jobs covered via alternative verification where active DAST is unsuitable.

**C. Security / remediation decision**
- Verified findings map to a root-cause ID.
- Fix reviewed at the proper authorization boundary.
- Unit/integration/regression tests prove policy across every affected path.
- Zero unresolved confirmed blocking findings.
- Accepted risks carry approval, scope, and expiry—never mislabeled FIXED.
- Independent reviewer sign-off where required by policy.

**D. Governance / safety**
- Scanner authorized against staging.
- Zero out-of-scope traffic or request-budget overruns.
- Strictly synthetic data and fake integrations.
- Cleanup / credential revocation evidenced.
- Unknown/partial never defaults to PASS.

### 28.1. Two Independent Gate Axes

| Scan Integrity | Root Cause Status | Suggested Release Verdict |
| --- | --- | --- |
| VERIFIED | VERIFIED_REMEDIATED, zero blocking issues | PASS_WITH_VERIFIED_SCOPE |
| VERIFIED | CONFIRMED_OPEN | BLOCK_FINDINGS |
| VERIFIED | FIXED_UNVERIFIED | RETEST_OR_REVIEW |
| INCOMPLETE | Alerts dropped to 0 | BLOCK_INCOMPLETE |
| AUTH_COVERAGE_GAP | Alerts dropped to 0 | BLOCK_AUTH_COVERAGE |
| REPORT_INVALID | Alerts dropped to 0 | BLOCK_INVALID_REPORT |
| TARGET_MISMATCH | Even if tests pass | BLOCK_TARGET_MISMATCH |
| VERIFIED | Valid ACCEPTED_RISK | CONDITIONAL_DECISION per policy |
| VERIFIED | Severe TRIAGE_PENDING | TRIAGE_PENDING |
| SAFETY_BREACH | Any | SAFETY_INCIDENT_STOP |

Separating these two axes avoids two classic failures:
- Treating a completed scan that found a High flaw as a scanner failure.
- Treating an incomplete scan emitting 0 High alerts as a passing release.

### 28.2. Decision Flowchart

```mermaid
flowchart TD
    A["Build with locked identity + required scans"] --> B{"Scan execution/report/provenance valid?"}
    B -- "No" --> X["BLOCK_INCOMPLETE / TARGET_MISMATCH"]
    B -- "Yes" --> C{"DAST identity and required entrypoints complete?"}
    C -- "No" --> Y["BLOCK_AUTH_COVERAGE"]
    C -- "Yes" --> D{"Root cause + regression evidence complete?"}
    D -- "No" --> Z["FIXED_UNVERIFIED / RETEST_INCOMPLETE"]
    D -- "Yes" --> E{"Blocking findings or pending triage remain?"}
    E -- "Yes" --> F["BLOCK_FINDINGS / TRIAGE_PENDING"]
    E -- "No" --> G{"Safety + cleanup + policy pass?"}
    G -- "No" --> H["STOP / BLOCK"]
    G -- "Yes" --> I["PASS_WITH_VERIFIED_SCOPE"]
```

This is an illustrative internal workflow, not any vendor's pipeline schema. Severe safety branches in practice must be monitored **independently with immediate priority**, even though drawn near the end for readability.

## 29. Illustrative CI Contract for Verifying Root-Cause Remediation

```yaml
# Internal educational contract: NOT a GitHub Actions/GitLab/ZAP schema.
release_security_gate:
  service: synthetic-orders-api
  build_identity:
    commit: "from-trusted-ci"
    image_digest: "from-deployment-controller"
    changed_areas: ["orders-service", "orders-rest", "orders-export"]

  source_scans:
    semgrep:
      required: true
      required_rules_revision: "approved-sast-policy"
      verify_scanned_files: true
      verify_report: true
    codeql:
      required: true
      expected_modules: ["orders-core", "orders-export", "graphql"]
      query_suite_revision: "approved-query-policy"
      verify_extraction_and_sarif: true

  authenticated_dast:
    zap:
      required: true
      environment: "isolated-staging"
      policy_revision: "approved-dast-policy"
      test_accounts: ["buyer-a-fixture", "buyer-b-fixture"]
      test_objects: ["A1", "B2", "C3"]
      required_entrypoints:
        - "REST_GET"
        - "REST_EXPORT"
        - "GRAPHQL"
        - "HISTORY"
      require_identity_probe: true
      require_positive_and_negative_controls: true
      require_reached_and_tested_evidence: true

  remediation:
    root_cause_id: "RC-ORD-001"
    source_invariant_review: "required"
    fix_commit_provenance: "required"
    reviewer_approval: "required"
    missing_retest: "BLOCK"
    alert_disappeared: "OBSERVATION_ONLY"

  report:
    schema_validation: "required"
    full_ingestion: "required"
    no_fallback_to_old_report: true
    unknown_findings: "BLOCK_OR_REVIEW"

  safety:
    account_scope: "synthetic-only"
    out_of_scope_traffic: "STOP"
    scanner_stop_verified: true
    credential_cleanup_verified: true

  decision:
    output: "independent-scan-and-root-cause-verdicts"
    pass_condition: "all-required-evidence-verified"
```

Values such as `true`/`required` represent **requirements**, not proof of execution. A real runner must read trusted evidence sources and validate results before releasing. If a PR can modify this YAML or flip `reviewer_approval` unapproved, the gate lacks integrity.

### 29.1. Do Not Treat "Best-Effort Scanners" as Passing Conditions

Some workflows allow nonzero scanner exits while still uploading artifacts/logs. Helpful for diagnostics, yet final decisions must inspect the **actual scanner outcome**—never treating "upload artifacts succeeded" as a scan pass.

### 29.2. Patches May Require Full Regression Even When PRs Scan Changed Files Only

Incremental SAST scans over changed files run fast, yet a root cause in a **shared service** affects unchanged controllers too. You may enforce:
- PR gate: changed files + targeted queries + business regressions.
- Release/nightly gate: full-scope SAST/DAST or equivalent test suites.
- On-demand: full retest whenever a root cause is cross-cutting.

State clearly which scan satisfies which policy; **never claim changed-files scans cover all dataflow paths**.

## 30. Report Provenance: Clean Scans Must Match the Patched Build

During retesting, keep four identifiers distinct:
- **Code identity:** built commit SHA / branch.
- **Runtime identity:** immutable container image digest and config/feature flags.
- **Scan identity:** scan job/run/attempt ID and policy/ruleset versions.
- **Finding / root-cause identity:** vulnerability/root cause and affected paths.

A common failure loop:

1. Developer patches `OrderService` in commit B.
2. CI uploads the ZAP report from run A (old image), or scan B hits staging still running image A.
3. Parser reports zero alerts due to shifted scope.
4. Ticket `RC-ORD-001` gets closed.

**Cross-check image, commit, scope, and run IDs via trusted deployment and scanner sources**, never by filename `latest-report.json`. If runtime config or feature flags change, matching source commit alone does not prove environment equivalence.

### 30.1. Post-Retest Record Sample

```yaml
# Internal decision record, synthetic. Not generated by a real scanner.
root_cause_retest:
  case_id: "RC-ORD-001"
  service: "synthetic-orders-api"
  status: "RETEST_INCOMPLETE"
  requested_result: "verify-object-authorization-invariant"

  artifact:
    source_commit: "fix-order-authz"
    image_digest: "sha256:synthetic-v2"
    image_identity_source: "trusted-deployment-controller"
    staging_config_revision: "synthetic-config-v3"

  scan:
    semgrep_rules_rev: "rules-v5"
    codeql_query_rev: "queries-v4"
    zap_context_rev: "context-v2"
    scanner_run_id: "synthetic-retest-001"
    terminal_complete: true
    report_valid: true
    auth_context_valid: true

  required_coverage:
    expected: [REST_GET, REST_EXPORT, GRAPHQL, HISTORY]
    tested: [REST_GET]
    missing: [REST_EXPORT, GRAPHQL, HISTORY]

  observations:
    rest_get_other_order: "DENIED"
    rest_export_other_order: "NOT_TESTED"
    graphql_other_order: "NOT_TESTED"
    history_other_order: "NOT_TESTED"
    alert_count: 0

  remediation:
    root_cause_reviewed: false
    reviewer: "PENDING"
    confirmed_blocking: null

  conclusion:
    verified_remediated: false
    reason: "Coverage incomplete; zero alerts is insufficient"
```

**Never flip `status` to VERIFIED without evidence covering the missing paths.** This is an unexecuted sample record, not live tool output.

## 31. Distinguishing Source-Side "Fixes" from Runtime-Side "Fixes"

| Change | What SAST Might Observe | What DAST Might Observe | What to Cross-Check |
| --- | --- | --- | --- |
| Add scoped repository query | Source/call-sites and data flow | A→B2 denied | Do all callers use the same service? |
| Guard in GET controller | Rule stops firing at GET | GET denied | Are Export/GraphQL still vulnerable? |
| Rename route/path | Rule ID may shift | Old path 404 | Was the new path scanned? |
| Enable proxy deny rule | Java source unchanged | Runtime denied | Prod/staging config parity, bypass paths? |
| Turn off feature flag | Source path still present | DAST cannot reach | If re-enabled, is it guarded? |
| Fix cookie/SSO setup | Minimal static change | DAST auth stabilizes | Did expanded auth surface new alerts? |
| Suppress scanner rule | Alert vanishes | Runtime unchanged | Expiry/approval; never call remediated |
| Refactor helper names | Pattern SAST may stop matching | Runtime unchanged | Taint/call graph/behavior |
| Cache fix | Source SAST may miss proxy caches | Runtime leak stops | Cache keys/invalidations |
| Async worker check | Graph/source paths shift | DAST only triggers enqueue | Verify worker access and side effects |

No single tool decides every row. Combine static context, runtime evidence, and policy ownership oracles.

## 32. Scenarios A–F: Patches That Only Silence Alerts

### A. Renaming a Method Breaks Semgrep Matching

Developer renames `findById` to `findOneById` while keeping the query unscoped. The Semgrep pattern rule stops firing.

**Proper response:** inspect call sites, query semantics, ruleset scope, service authorization, and tests; never treat rule silence as a fix.

### B. CodeQL Database Misses the Export Module

After refactoring, the build script skips compiling `orders-export` during extraction. CodeQL no longer emits unsafe export flows.

**Proper response:** inspect database/module inventories and extractor warnings, fix build capture, and rerun; classify current report as `PARTIAL_COVERAGE`.

### C. Expired ZAP Login Makes Alerts Vanish

Scan completes, yet `/api/orders/*` redirected to login. Report shows 0 High alerts.

**Proper response:** run identity/positive-control probes before, during, and after scanning; verify role/tenant; flag `AUTH_COVERAGE_GAP` and rerun.

### D. Blocking Old URL While v2 Remains Exposed

`GET /api/orders/{id}` returns 404; frontend calls `GET /api/v2/orders/{id}`, missing from the crawler/API spec.

**Proper response:** update the route inventory, test v2 directly, and discard the falsely clean report.

### E. Hiding the Export Button While the Backend Still Serves It

UI hides Export from buyer A, yet the API still honors authenticated requests and returns B2's PDF.

**Proper response:** enforce backend authorization and run controlled API requests with synthetic objects. UI is UX, not a trust boundary.

### F. Controller Deny-All

Post-"fix," both A→A1 and A→B2 return 403. Negative test A→B2 passes while positive test A→A1 fails.

**Proper response:** invalid test; fix policy so authorized owners succeed, then retest both positive and negative cases.

## 33. Scenarios G–L: Root Cause Persists on Other Business Paths

### G. GraphQL Resolver Calls Raw Repository

REST service is guarded, yet the resolver injects `OrderRepository` directly. ZAP shows zero REST GET alerts.

**Proper response:** route the resolver through the authorized service, test `order(id:)` with A1/B2, and address batching/aliases and query limits.

### H. Export Worker Runs Under System Privileges

API accepts valid export requests and enqueues user-supplied `orderId`. The worker uses a service account calling `findById`; users can obtain files for other objects lacking actor binding.

**Proper response:** bind actor, tenant, action, and authorization timing; re-authorize at execution or use trusted bounded policy snapshots with expiry. Test with fake queues and synthetic files.

### I. Cache Key Omits Authorization Context

A cache stores `orderId → serializedOrder`. One path checks before cache lookup, while another serves cached B2 straight back.

**Proper response:** check cache scoping, authorize prior to serving, run A/B sequence tests, and invalidate/rekey caches on policy shifts.

### J. Search API Filters Tenant but Not Owner

`GET /api/orders/search` returns buyer C's order in tenant A even though buyer A lacks permission.

**Proper response:** add same-tenant cross-owner tests rather than cross-tenant tests alone; enforce action/owner-scoped queries.

### K. History Endpoint Checks Order Existence Only

`GET /api/orders/{id}/history` queries an audit table by `orderId`, returning B2's history even when GET order is secured.

**Proper response:** authorize against the parent resource before reading history; audit logging and data minimization.

### L. Bulk API Checks Only the First Object

`POST /api/orders/bulk/export` accepts `[A1, B2]`; the service checks A1 and exports both.

**Proper response:** enforce per-object authorization or scoped queries across the entire batch; test mixed-ownership lists and invalid elements with synthetic data.

## 34. Scenarios M–R: Operations, Governance, and Missing Verification Data

### M. Report Parser Returns Empty Array on Error

An adapter fails parsing a new format, and its wrapper catches errors via `except: return []`.

**Proper response:** emit `INVALID_REPORT` instead of 0 issues; preserve raw reports and maintain parser contract tests.

### N. Accepted Risk Logged as False Positive

A genuine unpatched flaw receives time-bound risk-owner approval; the team flips it to FP to clean the dashboard.

**Proper response:** keep root cause `CONFIRMED` + `ACCEPTED_RISK` with scope and expiry; never mark remediated.

### O. Stale Build Report Turns Retest Green

Scan report `run-202` targets image X while the pipeline deploys image Y.

**Proper response:** mark `TARGET_MISMATCH`, compare digests and scan IDs, and re-run against the right image.

### P. Scanner Blocked by WAF / User-Agent Filter

DAST requests get generic 403s while normal requests from buyer A still reach the vulnerable handler.

**Proper response:** do not conclude authZ is fixed; check handler reachability and staging architecture, align WAF policy with owners. Never bypass WAF protections unauthorized in production.

### Q. Feature Flag Disabled Only in Staging

Staging unmaps the export route while production keeps it enabled; DAST sees 404.

**Proper response:** record scope limitations, test source/config, and verify in a safe environment with the feature enabled; never claim the production path was verified.

### R. Non-Expiring Suppression

A valid rule alert is suppressed after a developer writes "fixed"; the suppression never expires.

**Proper response:** require reviewed suppressions with owner, rationale, expiry, and evidence; prevent self-approval and auto-reopen when conditions shift.

### 34.1. Quick Classification Matrix

| Cases | False Signal | Proper Classification |
| --- | --- | --- |
| A, B | SAST alert vanished | Rule/extraction coverage gap |
| C, P | DAST alert vanished | Auth/handler coverage gap |
| D, Q | Path unscanned | Scope/feature gap |
| E, F | UI hiding or deny-all | Authorization verification gap |
| G–L | Single entrypoint fixed | Root cause remains OPEN on other paths |
| M, O | Clean/zero report | Invalid report/target |
| N, R | Policy masks finding | Accepted-risk/suppression governance |

**Core rule:** Preserve evidence of valid findings even when new scans are incomplete; never close root causes until complete evidence exists.

## 35. Effectiveness Metrics: Fewer Alerts ≠ Lower Risk

Track complementary metrics rather than `HighAlertCount` alone:

| Metric | Question | Proper Interpretation |
| --- | --- | --- |
| Raw alerts | How many alerts did scanners emit? | Triage input only |
| Confirmed unique root causes | How many distinct flaws are verified? | Do not double-count tool IDs |
| Verified remediated roots | How many root causes passed full retests? | True remediation measure |
| Fixed-unverified backlog | How many fixes lack full verification? | Never report as closed |
| Retest coverage | How many required entrypoints were tested? | Demands clear denominator |
| Auth healthcheck validity | Did scanner hold right role/tenant? | HTTP 200 alone is insufficient |
| Scanner execution integrity | Did tools/reports finish cleanly? | Timeouts/parser errors → unknown |
| Suppression count | How many findings are hidden? | Audit rationale, expiry, approvals |
| Required scope delta | How did pre/post scope compare? | Prevents skewed alert drops |
| Regression recurrence | Which root causes resurfaced? | Measures preventive effectiveness |

### 35.1. Numerical Example

Before patching:
- 5 ZAP alerts, 2 SAST alerts.
- Post-dedup: 3 unique confirmed root causes.
- 10/10 required operations tested.

After quick fix:
- 0 visible alerts.
- 4/10 required operations tested (remaining entrypoints excluded).
- Only 1/3 root causes holds verified remediation evidence.
- 2/3 root causes remain OPEN/UNKNOWN.

**Conclusion:** `alert_count=0`, yet `verified_remediation_rate = 1/3 ≈ 33.3%` across the three initially confirmed root causes. Never announce 100% fixed.

### 35.2. Separating Code Coverage from Runtime Coverage

A service can reach 100% **line unit-test coverage** without proving object authorization correctness. A DAST scanner can hit 100% of **URLs** while running strictly under an admin account or testing only GET. Track coverage across:
- Source files, modules, rules, and query suites (SAST).
- Required operation–role–tenant–object pairs (DAST/API).
- Root-cause invariants and positive/negative controls (regressions).

Never average mismatched denominators into a single "security score."

## 36. Release Decision Walkthrough with Conflicting Evidence

Suppose commit `fix-order-authz-02` deployed to `synthetic-image-v2`:

**Available Evidence**
- Semgrep: old alert gone.
- CodeQL: clean report, yet database omitted `orders-export`.
- ZAP: terminal execution completed, yet discovered REST GET only—no GraphQL/export.
- REST GET: A→A1 allowed; A→B2 denied.
- REST EXPORT: A→B2 unexecuted.
- Reviewer: has not signed off on root cause.
- Policy: required entrypoints are GET, export, GraphQL, and history.

### 36.1. Layer-by-Layer Assessment

| Layer | Assessment | Reason |
| --- | --- | --- |
| Build provenance | PASS for target V2 | Digest verified |
| Semgrep completeness | Inspect scanned file/rule inventory | 0 alerts insufficient |
| CodeQL source coverage | FAIL/INCOMPLETE | Export module missing |
| ZAP execution | COMPLETE | Tool exited cleanly |
| ZAP authenticated coverage | INCOMPLETE | Export/GraphQL/history untested |
| REST GET regression | PASS within scope | A→A1 allow, A→B2 deny |
| Root-cause remediation | FIXED_UNVERIFIED | Lacks cross-entrypoint evidence |
| Finding gate | Pending | Coverage gaps remain |
| Release gate | **BLOCK_INCOMPLETE** | Mandatory evidence missing |

Do not mark `FIXED` simply because one path changed. Finish CodeQL extraction, add DAST/API tests across all required paths, review the source invariant, and retest on the right image.

### 36.2. When Can Status Advance?

Once all hold:
- CodeQL captures all modules.
- Semgrep/CodeQL policies and rules verified.
- All required paths tested.
- Identity and positive/negative controls pass.
- Export/GraphQL/history leak zero B2 data.
- Zero confirmed blocking issues remain.
- Reviewer approves the data/service invariant.

Only then set `VERIFIED_REMEDIATED` **for that root cause within its defined scope**—while continuing regression monitoring as routes, jobs, or policies evolve.

## 37. Handover-Ready RCA and Patch Report Template

```yaml
# Internal educational RCA report. Synthetic fields only.
case:
  id: "RC-ORD-001"
  chapter: "Real-World Scenarios"
  title: "A Fix That Silences Alerts While Leaving the Root Cause Intact"
  service: "synthetic-orders-api"
  weakness: "object-level authorization inconsistency"
  status: "FIXED_UNVERIFIED"

  first_observation:
    origin: "authorized-api-regression-and-dast-evidence"
    path: "REST_GET"
    role: "buyer-a-test"
    object: "synthetic-B2"
    expected: "DENY"
    observed_before_fix: "DATA_RETURNED"

  root_cause:
    description: "Callers use unscoped OrderService.loadById"
    trust_boundary: "actor/tenant ownership at data access"
    affected_paths:
      - REST_GET
      - REST_EXPORT
      - GRAPHQL
      - HISTORY
      - ASYNC_EXPORT_REVIEW_REQUIRED

  fix:
    source_commit: "fix-order-authz-v2"
    image_digest: "sha256:synthetic-image-v2"
    strategy: "shared-authorized-service-and-scoped-queries"
    known_limitations:
      - "support/admin rules require dedicated policy"
      - "async export worker requires explicit actor binding"

  verification:
    source_code_review: "PENDING"
    semgrep_ruleset_verified: true
    codeql_module_extraction_verified: false
    dast_auth_healthcheck: "VALID_FOR_TESTED_PATHS"
    runtime_report_valid: true
    expected_entrypoints: 4
    tested_entrypoints: 1
    positive_controls_pass: true
    negative_controls_pass: "REST_GET_ONLY"
    original_alert_visible: false

  triage:
    verified_remediated: false
    open_questions:
      - "Can export/GraphQL/history expose another user's order?"
      - "Is async export authorized when worker executes?"
    confirmed_blocking_count: null
    approved_risk_exceptions: []

  decision:
    release_gate: "BLOCK_INCOMPLETE"
    reviewer: "PENDING"
    remediation_owner: "orders-team"
    next_actions:
      - "complete-source-and-caller-audit"
      - "repair-codeql-extraction"
      - "retest-all-required-entrypoints"
      - "review-scoped-authority-and-async-worker"
      - "obtain-appsec-review"
```

This template helps learners practice reporting; **it is not real scan output**. Every `true` flag in operations requires verifiable backing evidence. Keep the verdict explicit: **the alert disappeared, yet the root cause remains unverified**.

### 37.1. Reporting for Two Audiences

**Managers / release owners** need:
- Is the root cause open or verified?
- Which users/tenants face risk?
- Which paths remain untested?
- What release risks, decisions, and deadlines apply?
- Who owns action items, and are any exceptions approved?

**Developers / AppSec** need:
- Source call sites and trust boundaries.
- Positive/negative test matrix.
- Scanner versions, rulesets, and scope.
- Redacted HTTP/source evidence.
- Fix commit and deployment digest.
- Retest conditions, errors, and reviewer verdict.

Never post raw cookies, tokens, PII, or real data into public tickets.

## 38. Runbook When Alerts Vanish Unexpectedly

1. **Preserve history:** retain old/new findings and report IDs; never delete source evidence.
2. **Identify artifacts:** record source commit, image digest, feature flags, and environment.
3. **Check scanners:** inspect versions, rulesets, query suites, errors, skips, timeouts, and parsers.
4. **Verify DAST auth:** confirm principal/role/tenant and positive own-object controls.
5. **Audit scope:** compare expected vs. reached vs. tested operations/files/modules.
6. **Inspect code changes:** was the invariant fixed, or were routes/helpers/reports shifted?
7. **Inventory call sites:** REST, GraphQL, export, history, workers, and caches.
8. **Run positive + negative regressions:** A→A1, A→B2, C→A1, B→B2.
9. **Check responses and side effects:** zero B2 data leaked and zero unauthorized exports triggered.
10. **Classify state:** FP, accepted risk, fixed-unverified, retest-incomplete, verified-remediated, or reopened.
11. **Fix root cause and retest:** anchor enforcement at the service/query boundary with clear role policies.
12. **Evaluate the gate:** check scanner integrity, coverage, findings, and cleanup separately.
13. **Require approval:** independent reviewer sign-off before closing the root cause.
14. **Set regression triggers:** re-verify whenever adding endpoints, altering role policies, changing rulesets, or flipping flags.

### 38.1. Emergency Stop Upon Discovering Real Data Leakage

If authorized testing accidentally reveals data belonging to an out-of-scope real tenant or user:
- Stop immediately and stop pulling further data.
- Restrict evidence permissions.
- Notify AppSec / incident response per organizational policy.
- Never paste payloads or personal data into public issues.
- Resume verification strictly via **synthetic fixtures** or explicitly approved tests.

This protects users and preserves forensic integrity far better than "proving exploitability" by digging deeper.

## 39. Self-Practice Exercise: Finding the Root Cause in a Synthetic PR

A PR for `orders-api` includes:
- Renaming `GET /api/orders/{id}` to `GET /api/v2/orders/{id}`.
- Adding `if (order.ownerId == user.id)` inside REST GET.
- Removing the old scanner ignore rule while adding a new ignore for `/api/orders/export`.
- Leaving `OrderService.loadById` untouched.
- Zero GraphQL integration tests.
- CI running Semgrep on changed files only.
- CodeQL timing out during the build stage.
- ZAP reporting 0 High alerts after the login session expired mid-scan.
- Proposal to close ticket `RC-ORD-001` because the "scan is clean."

### 39.1. Learner Prompts

1. List **at least four reasons** why "fixed" cannot be trusted here.
2. Separate the root cause from symptom-level patches.
3. Tabulate untested entrypoints.
4. Write a positive/negative oracle using A1/B2/C3.
5. Assign accurate statuses for CodeQL and ZAP.
6. Separate scanner failures from security findings.
7. Propose the service/repository refactoring.
8. Outline the retest checklist and report provenance requirements.
9. Pick the appropriate gate verdict and action owners.
10. Explain how to verify the fix without touching production.

### 39.2. Guidance Answers

- Independent defects exist: route rename, localized GET guard, export ignored, unscoped shared service, untested GraphQL, changed-files-only SAST, CodeQL timeout, and lost ZAP session.
- Root cause: failure to enforce actor/tenant object authorization at the data access boundary.
- Semgrep scanned reduced code and CodeQL didn't finish; cannot declare full-source clean.
- ZAP lost auth; 0 High alerts is not verified DAST.
- Must test every REST/export/GraphQL/history/worker path under policy with synthetic A1/B2/C3.
- Patch in `AuthorizedOrderService` / scoped queries and audit all callers; maintain distinct support/admin policies.
- Gate: `BLOCK_INCOMPLETE`; root cause: `FIXED_UNVERIFIED` or `OPEN` if failure evidence already exists.
- Owners: service team fixes code, AppSec reviews findings/policies, platform repairs scanner pipelines, risk owner reviews exceptions (if any).
- Verify via offline unit/model tests plus synthetic API regression in isolated staging rather than testing real data.

**No scan count equals "safe enough" if required checks never reached the target handlers.**

## 40. Checklist to Verify a Patch Truly Addresses the Root Cause

### A. Triage and Root Cause

- [ ] Original finding, evidence, and scanner/source IDs preserved.
- [ ] Root cause expressed as a testable invariant.
- [ ] Affected entrypoints distinguished from the shared service/query boundary.
- [ ] Alert disappearance never treated as root-cause proof.
- [ ] Accepted risk never disguised as false positive.
- [ ] Tool-specific findings mapped to a unique root cause.
- [ ] Owner, impact, priority, and due date assigned.

### B. Code and Architecture

- [ ] Complete inventory covering REST, GraphQL, export, history, workers, and caches.
- [ ] Zero unscoped raw lookups along sensitive data paths.
- [ ] Actor/tenant drawn from trusted server context.
- [ ] Client-supplied owner/tenant headers or query params never trusted.
- [ ] Explicit policies specified for buyer, support, and admin roles.
- [ ] No data released or side effects executed prior to authorization.
- [ ] Query/data constraints match the specific operation.
- [ ] Caches and async/background jobs cannot bypass the guard.
- [ ] Refactor includes tests safeguarding future call sites.

### C. Regression and DAST

- [ ] A→A1 allowed and returns exact synthetic fixture.
- [ ] B→B2 allowed.
- [ ] A→B2 denied without data or side-effect leakage.
- [ ] C→A1 denied under same-tenant owner policy.
- [ ] Anonymous requests cannot access private objects.
- [ ] Every required operation–role pair reached and tested.
- [ ] ZAP session holds exact identity/role/tenant and stayed valid.
- [ ] Deny-all or CSRF 403 errors never counted as passing negatives.
- [ ] HTTP 200 or ZAP zero alerts never used as the sole oracle.
- [ ] Timeouts, partial scans, or missing paths never promoted to VERIFIED.

### D. SAST / CI / Reporting

- [ ] Semgrep rules, coverage, and skipped files cross-checked.
- [ ] CodeQL database extraction includes all required modules.
- [ ] Query suites and ruleset versions match approved policy.
- [ ] Native reports parsed completely without error fallbacks to `[]`.
- [ ] Never reuse reports from prior builds or runs.
- [ ] Fix commit, image digest, and feature config persisted.
- [ ] Scanner execution status and finding verdicts tracked separately.
- [ ] Root-cause reviewer sign-off linked to evidence.
- [ ] Suppressions and exceptions require authorized approvers and expiries.
- [ ] Gate fails closed on UNKNOWN/INCOMPLETE.

### E. Closure and Handover

- [ ] Findings from partial scans never purged.
- [ ] `FIXED_UNVERIFIED` never reported as `VERIFIED_REMEDIATED`.
- [ ] Assumptions and untested paths explicitly documented.
- [ ] Runbook covers lost scanner auth and out-of-scope conditions.
- [ ] Synthetic scan accounts and data cleaned up and revoked.
- [ ] Unexecuted lab checks never reported as PASS.
- [ ] Re-evaluation triggers set for route, policy, or scanner changes.

## 41. End-of-Lesson Self-Check Questions

1. Why doesn't ZAP zero alerts automatically prove BOLA is fixed?
2. How does an entrypoint differ from a root cause?
3. Adding an owner guard to a GET controller can leave what exposures behind?
4. Why is A→B2 returning deny insufficient if A→A1 is also denied?
5. When buyers A and C share a tenant, what condition must still be verified?
6. How can a GraphQL resolver bypass a REST controller?
7. When should a deferred export worker validate permissions?
8. Why might a Semgrep rule stop matching besides real remediation?
9. Is CodeQL "0 findings" trustworthy when a module is missing?
10. What can you conclude if ZAP finished running yet its login session expired?
11. Why can't a report from an old image validate a new release?
12. Why does accepted risk differ from false positive?
13. If the root cause is genuinely fixed yet an old alert lingers, what should you do?
14. Which positive and negative controls are required for buyers A and B?
15. When should `FIXED_UNVERIFIED` be applied?
16. When are criteria met for `VERIFIED_REMEDIATED`?
17. Can a verified scan still result in the finding gate blocking?
18. Why can't re-running scans substitute for root-cause analysis?
19. Can a frontend-only fix count as a security remediation?
20. Why shouldn't changed-files scans serve as full-scope proof?
21. What caching or async risks can bypass a service/query-layer fix?
22. What do offline test results prove, and what do they leave unproven?
23. When a report parser fails, what must the outcome be?
24. Why store affected entrypoints separately from the root-cause ID?
25. If out-of-scope real data surfaces, what should you do immediately?

### 41.1. Short Answers

1. Auth, scope, rules, or parsers may have failed, or the scan lacked a business oracle.
2. An entrypoint is where symptoms surface; the root cause is the shared control failure.
3. Export, GraphQL, history, and background workers can still bypass it.
4. Deny-all, CSRF, or auth failures do not prove policy correctness.
5. Owner identity and delegated-sharing policy, not tenant alone.
6. Calling raw repositories or unguarded services directly.
7. At execution time per policy, or via bounded trusted snapshots with revalidation.
8. Method renames, disabled rules, ignored/skipped files, or shifted wrappers/call sites.
9. No; source coverage is incomplete.
10. `AUTH_COVERAGE_GAP` and `RETEST_INCOMPLETE`.
11. Artifact and config differ; provenance fails.
12. Accepted risk remains a real flaw with formal approval and expiry.
13. Verify stale/historical status, reporting pipelines, and retest under exact scope.
14. A→A1 and B→B2 allow; A→B2 and B→A1 deny.
15. Code changed yet mandatory verification or reviewer sign-off is incomplete.
16. Invariant review, complete path tests, valid provenance, and reviewer sign-off.
17. Yes, when the completed scan confirms blocking vulnerabilities.
18. Re-runs do not prove other call sites are patched.
19. No, whenever the API still bypasses object authZ.
20. Unchanged callers and paths affected by shared code go unanalyzed.
21. Unscoped cache keys and service-account workers calling raw lookups.
22. They prove model/oracle logic—not live runtime behavior or scanner execution.
23. `INVALID_REPORT` / `RETEST_INCOMPLETE`, never 0 alerts.
24. One root cause spans multiple sources and surfaces; each path needs retesting.
25. Halt, restrict evidence access, and follow incident reporting policy.

## 42. Summary: "No Longer Flagged" Does Not Mean "Fixed"

- **Alert disappearance is strictly an observation**, never standalone proof of security remediation.
- **Root causes must be framed as invariants**: here, every read/export order flow must enforce actor/tenant/owner per policy.
- **Localized patches** may secure REST GET while leaving export, GraphQL, history, and workers using raw lookups.
- **Positive and negative controls belong together** to tell real policy denials apart from deny-all, expired sessions, and CSRF failures.
- **SAST and DAST complement each other:** Semgrep/CodeQL uncover call sites and source paths; ZAP/API tests verify runtime behavior within authorized scope.
- **Zero alerts amid missing scope, auth, or report validity is unknown/incomplete**, never zero vulnerabilities.
- **True remediation demands source review, the full test matrix, matching artifacts, and reviewer sign-off**; tickets must never close on raw alert counts.
- **Quality gates must separate scan integrity from finding status**, blocking on incomplete coverage while still triaging observed flaws.
- **Accepted risks and false positives differ from verified remediation**, each governed by distinct approvals, rationales, and expiries.
- **Offline labs prove model logic only**; the code and tests in this lesson were not executed. Real rollouts require isolated staging verification with synthetic accounts/data, explicit authorization, and safety controls.

When a report drops from one alert down to zero, the right question is never **"Does the scanner still complain?"**—it is **"Have we eliminated the root cause across every exploitable path within required scope, with auditable proof to back it up?"**
