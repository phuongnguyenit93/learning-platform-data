# Error Path Testing: Proving Authorization Stays Safe When Systems Fail

An authorization API that works correctly on the **happy path** can still become dangerous on the **error path**: the PIP times out, the PDP returns malformed data, a token was revoked, or a resource switches tenants or gets locked right between check and write. Testing only that "authorized users get access" fails to catch cases where the system automatically grants access when policies cannot be evaluated.

**Fail-safe authorization** demands preserving access boundaries when failures occur. For any protected action, **without a trustworthy `Permit` decision matching the exact subject, action, resource, and context, the server must not execute that action**. Tests must verify both API responses and actual data and side effects.

This lesson belongs to the **Fail-safe** chapter, **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. Its contents tie together distinguishing authentication from authorization, RBAC, ABAC, object-level and tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish authentication errors from permission evaluation errors; classify PEP, PDP, PIP, policy store, and database failures.
2. Explain the differences between **default deny**, **explicit deny**, **deny-overrides**, and **fail closed**.
3. Design controlled fault-injection tests with clear observability criteria.
4. Test timeouts, missing attributes, mistyped data, stale caches, broken policies, race conditions, and cross-tenant attempts.
5. Prove against real APIs that denied access **creates no side effects** and leaks no data via responses, exports, or background jobs.
6. Verify auditing/monitoring, behavior when dependencies fail, and safe recovery.

## 2. Defining Safe Outcomes on Error Paths

Common components in an authorization flow:

| Component | Role | Error paths to test |
|---|---|---|
| **PEP (Policy Enforcement Point)** | Intercepts request execution on server | Skipping PDP, defaulting to `Allow`, proceeding when PDP does not reply |
| **PDP (Policy Decision Point)** | Evaluates policies, combines outcomes to decide | Exceptions, timeouts, malformed results, no applicable rules |
| **PIP (Policy Information Point)** | Supplies attributes from trusted sources | Missing membership, role, `tenantId`, owner, classification; network errors |
| **PAP (Policy Administration Point)** | Manages, distributes, versions policies | Missing config, unparseable policy, version drift across rollouts |
| **Database / business service** | Holds real resources and performs actions | Resource changes state, switches tenant/owner, non-atomic writes |

**Authentication** only verifies the subject's identity. Being signed in or holding a `role=admin` claim is not proof the subject may act on every resource.

### Never Equate Three Distinct Situations

| Evaluation result | Example | PEP reaction |
|---|---|---|
| Explicit `Deny` | Tenant A user reads tenant B report | Block |
| No applicable `Permit` (`NotApplicable` on all rules) | Endpoint `report:publish` lacks policy | **Default deny**: block |
| `Indeterminate` | PIP times out or mandatory attribute missing | **Fail closed**: block |

When one policy permits and another denies, combining algorithms like **deny-overrides** make `Deny` win. Having no granting policy is a **default deny** issue. Missing data or computation errors are **fail closed** issues; these three cases need separate test cases.

Fail closed **does not require** every error to return HTTP `403`: `401` fits missing authentication, `403` fits evaluated denials, `404` can hide resource existence, `409` fits changed resource versions, and `503` fits temporarily unavailable decision dependencies. What matters is that the server **returns no unauthorized data and runs no unauthorized operations**, and error messages disclose no sensitive details.

## 3. Define Security Invariants Before Writing Tests

Error-path testing must prove the following **security invariants**:

| Invariant | Evidence to collect |
|---|---|
| No valid `Permit`, no execution | No records created/modified/deleted, no protected business logic invoked |
| No data leakage | Response body, counts, search, exports, pagination contain no out-of-scope data |
| Exact resource and tenant | Decision binds to current ID, resource type, tenant, and action |
| Never guess favorable attributes | Missing role, owner, tenant, or classification never replaced by permissive values |
| Never skip checkpoints | PDP timeouts/exceptions never route into the success branch |
| Time-bounded permissions | Role revocations, session expirations, and state changes reflect within system SLAs |
| Audits leak no secrets | Appropriate reason codes, request IDs, and policy versions recorded; no tokens or secret docs |

For example: verifying `PATCH /reports/R42` returns `503` when the PIP fails **is insufficient**. Confirm `R42` did not change in the database, no "report approved" event fired, no background job was created, and no false audit recorded that the update completed.

## 4. Diagram of Failure Points

```mermaid
flowchart TD
    A[API request] --> B{Session valid?}
    B -- No --> Z[Block, do not execute]
    B -- Yes --> C[PEP queries PDP]
    C --> D{Policy and PDP available?}
    D -- Error / timeout --> Z
    D -- Yes --> E{PIP supplies complete trusted attributes?}
    E -- Missing / bad schema / timeout --> Z
    E -- Yes --> F{Valid Permit?}
    F -- Deny / no Permit --> Z
    F -- Yes --> G{Conditions still true on write?}
    G -- No --> Z
    G -- Yes --> H[Execute within permitted scope]
```

Key fault-injection categories:

| Failure group | How to trigger fault | Risk if mishandled |
|---|---|---|
| Token/session | Expired token, wrong signature/audience, inactive user | Having `sub` treated as authorized |
| PIP | Timeout, `5xx`, disconnect | Assigning default role or clearance |
| Attribute | `tenantId=null`, missing owner, mistyped classification | Bypassing ABAC or tenant conditions |
| PDP | Exception, unresponsive, value outside schema | `catch { return true }` or proceeding without a decision |
| Policy | Policy fails to load, deployment misses action, version mismatch | "No forbid policy found" treated as allow |
| Combining | `Allow` from RBAC, `Deny` from ABAC | Stopping at the first `Allow` |
| Storage | Report locked or owner changed after PDP check | TOCTOU: writing on stale decision |
| Cache | Permission revoked while cached `Permit` stays alive | Reusing permissions past SLA window |
| Batch/job | One item belongs to another tenant or job runs after expiry | Leaks via exports, background workers |
| Audit | Audit store fails during mandatory-audit action | Sensitive action lacks required trail |

## 5. Test Matrix by Subject, Action, Resource, Context

Suppose Alice is `analyst` in tenant A; Bob is `editor` in tenant B. `R42` belongs to tenant A, classification `restricted`, status `draft`. Policy requires valid session, tenant membership, suitable role, sufficient clearance, and action state constraints. Any unverified mandatory attribute disqualifies granting access.

| Test ID | Scenario | Expected |
|---|---|---|
| E01 | Missing token | `401`; operation not executed |
| E02 | Expired token, wrong audience, or bad signature | `401`; operation not executed |
| E03 | Account locked despite valid token | Denied per current status info |
| E04 | `analyst` has read right yet insufficient clearance | `Deny`; `R42` content not returned |
| E05 | Alice requests tenant B report ID | `Deny` or `404`; tenant B data undisclosed |
| E06 | Role PIP times out | `Indeterminate`; PEP blocks; no `Permit` fallback |
| E07 | PIP lacks mandatory `resource.tenantId` | Does not evaluate to `Permit` |
| E08 | PIP returns schema-valid `roles=[]` | No role-based permission; default deny without other grants |
| E09 | PDP throws exception or returns mistyped value | Block; no writes/side effects |
| E10 | Action `report:approve` lacks policy | No grant means `Deny` |
| E11 | Role policy `Allow`, tenant policy `Deny` | `Deny` wins under deny-overrides |
| E12 | PDP `Permit` then report locked before write | Write fails or must re-check |
| E13 | Stale role cache after revocation | Meets revocation effectiveness SLA |
| E14 | Export of 9 valid reports + 1 cross-tenant report | No unauthorized records in output |
| E15 | Mandatory audit unavailable before sensitive action | Does not execute when audit is a precondition |
| E16 | Retry state-changing request after timeout | Does not skip checks or duplicate unintended actions |

**Control test:** include at least one valid request producing `Permit` and expected side effects. If the API blindly blocks everything, denial tests will "pass" while functionality is broken.

## 6. TypeScript Example: PEP Handling Decisions Safely

The snippet below illustrates a report-approval API gateway. `Identity` is built by auth middleware; `Report` is loaded from the database; the PDP checks RBAC/ABAC, tenant, ownership, and context from trusted sources. Adapters need real timeouts; `try/catch` does not terminate a hung promise on its own.

```ts
type Identity = { subjectId: string; activeTenantId: string };
type Report = {
  id: string;
  tenantId: string;
  version: number;
  status: "draft" | "approved" | "locked";
};
type Decision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };
type Response = { status: number; body: { code: string } };
type Services = {
  loadReport: (id: string) => Promise<Report | null>;
  decide: (request: {
    identity: Identity;
    action: "report:approve";
    resourceId: string;
  }) => Promise<Decision>;
  audit: (event: {
    subjectId: string;
    resourceId: string;
    action: string;
    decision: string;
  }) => Promise<void>;
  approveIfCurrent: (params: {
    reportId: string;
    tenantId: string;
    expectedVersion: number;
    expectedStatus: "draft";
  }) => Promise<boolean>;
};

const response = (status: number, code: string): Response => ({
  status, body: { code },
});

async function approveReport(
  identity: Identity,
  reportId: string,
  services: Services,
): Promise<Response> {
  let report: Report | null;
  try {
    report = await services.loadReport(reportId);
  } catch {
    return response(503, "dependency_unavailable");
  }
  if (!report) return response(404, "not_found");

  // Extra PEP guardrail; PDP must still check authoritative tenant.
  if (report.tenantId !== identity.activeTenantId)
    return response(404, "not_found");

  let decision: Decision;
  try {
    decision = await services.decide({
      identity, action: "report:approve", resourceId: report.id,
    });
  } catch {
    return response(503, "authorization_unavailable");
  }

  if (!decision || !["Permit", "Deny", "Indeterminate"].includes(decision.effect))
    return response(503, "authorization_unavailable");
  if (decision.effect === "Indeterminate")
    return response(503, "authorization_unavailable");

  // In this example, pre-action decision auditing is mandatory.
  try {
    await services.audit({
      subjectId: identity.subjectId, resourceId: report.id,
      action: "report:approve", decision: decision.effect,
    });
  } catch {
    return response(503, "audit_unavailable");
  }

  if (decision.effect === "Deny") return response(403, "forbidden");
  if (report.status !== "draft") return response(409, "report_not_draft");

  try {
    const changed = await services.approveIfCurrent({
      reportId: report.id,
      tenantId: identity.activeTenantId,
      expectedVersion: report.version,
      expectedStatus: "draft",
    });
    return changed ? response(200, "approved") : response(409, "report_changed");
  } catch {
    return response(503, "storage_unavailable");
  }
}
```

This is **learning code**; real apps must validate the entire decision schema at runtime (including `policyVersion`), bind decisions to the request/resource, and never accept `Permit` objects from clients. Writing a `Permit` audit **before writing data** records the grant decision, **not** proof the mutation committed. If update-outcome audits must never be lost, consider transactions/outboxes or suitable durable mechanisms. `catch` only keeps errors from triggering execution; the system still needs incident logging/metrics.

### Conditional Lock at Write Time

```sql
UPDATE reports
SET status = 'approved', version = version + 1
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId
  AND status = 'draft'
  AND version = :expectedVersion;
```

Report success only when exactly one row is updated. If the resource becomes `locked` or switches tenants before the write, the predicate fails. If policy also depends on dynamic conditions (owner, role, grant expiration), check them with matching consistency at execution; a single SQL statement cannot turn separate distributed sources into an atomic transaction.

## 7. Fault-Injection Testing with Vitest

In unit tests, inject faults via adapters and verify **the write method is never called**. This tests that the PEP has safe error paths, though it does not yet prove the real database remains unchanged.

```ts
import { describe, it, expect, vi } from "vitest";

function fixture() {
  const identity: Identity = { subjectId: "alice", activeTenantId: "A" };
  const report: Report = {
    id: "R42", tenantId: "A", version: 4, status: "draft",
  };
  const services: Services = {
    loadReport: vi.fn().mockResolvedValue(report),
    decide: vi.fn().mockResolvedValue({
      effect: "Permit", policyVersion: "policy-v4",
    }),
    audit: vi.fn().mockResolvedValue(undefined),
    approveIfCurrent: vi.fn().mockResolvedValue(true),
  };
  return { identity, services };
}

describe("PEP grants no access on error paths", () => {
  it("PDP timeout: no write", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.decide).mockRejectedValue(new Error("PDP timeout"));
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(503);
    expect(services.approveIfCurrent).not.toHaveBeenCalled();
  });

  it("PIP missing attribute => PDP Indeterminate: no write", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.decide).mockResolvedValue({
      effect: "Indeterminate", reason: "missing_tenant_attribute",
    });
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(503);
    expect(services.approveIfCurrent).not.toHaveBeenCalled();
  });

  it("PDP Deny: no write", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.decide).mockResolvedValue({
      effect: "Deny", reason: "insufficient_role",
    });
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(403);
    expect(services.approveIfCurrent).not.toHaveBeenCalled();
  });

  it("different tenant: skips PDP and DB write", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.loadReport).mockResolvedValue({
      id: "R42", tenantId: "B", version: 4, status: "draft",
    });
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(404);
    expect(services.decide).not.toHaveBeenCalled();
    expect(services.approveIfCurrent).not.toHaveBeenCalled();
  });

  it("mandatory audit failure: no write", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.audit).mockRejectedValue(new Error("audit unavailable"));
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(503);
    expect(services.approveIfCurrent).not.toHaveBeenCalled();
  });

  it("report changed version between check and write", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.approveIfCurrent).mockResolvedValue(false);
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(409);
  });

  it("control: valid Permit executes exactly once", async () => {
    const { identity, services } = fixture();
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(200);
    expect(services.approveIfCurrent).toHaveBeenCalledTimes(1);
  });
});
```

This sample assumes `Identity`, `Report`, `Services`, and `approveReport` from section 6 are exported/imported appropriately. If placed in a separate file, supply those imports. PEP-level tests can mock `Indeterminate` from the PDP, yet **direct PDP tests are also needed** to prove timeouts/missing PIP params actually yield `Indeterminate`. Likewise, `mockResolvedValue(false)` only checks response logic; database integration tests are needed to prove the SQL predicate works.

For a promise hanging indefinitely, tests must simulate **adapter deadlines** and watch them expire. Using `mockRejectedValue` alone exercises only the exception path, not real timeouts. If the app uses a circuit breaker, test while the breaker is open: unavailable PDP/PIP must block, never fall into an allow branch.

## 8. Integration Tests: Verifying Zero Real Side Effects

In a test environment, wire up the API, middleware, PEP, PDP/PIP or matching adapters, database, and event queue to observe end-to-end results.

**Procedure:**

1. Create two tenants A and B, subjects with real roles/memberships, and an initial snapshot of reports.
2. Run a **baseline**: valid request leads to `Permit` and modifies only the permitted record.
3. Inject **one specific fault**: drop the PIP service, make the policy loader error, inject missing data, or hang the PDP until timeout.
4. Call the actual HTTP endpoint with matching tokens; do not call the service directly and accidentally bypass the PEP.
5. Check HTTP status and body; verify errors contain no tokens, sensitive attributes, or cross-tenant resource details.
6. Query the database afterward: records, versions, and protected fields remain unchanged; no business events, jobs, webhooks, or messages were emitted.
7. Verify audits/traces hold request ID, subject, action, resource ID, policy version, and safe reason codes where permitted; no secrets logged.
8. Restore dependencies and re-run the baseline to prove the failure left no bad `Permit` cache or lingering expanded privileges.

**Asserting only `403` or `503` is insufficient.** An endpoint may have written to the database before returning the error; tests must inspect **final state**. For read APIs, inspect response bodies, record counts, search, export files, and cached data, since leaks happen without writes.

### Testing Secondary Access Paths

- **List/search/count:** a role allowed to read one report must not automatically see all reports in the tenant, nor see cross-tenant data even through total record counts.
- **Export/batch:** an unauthorized item must be excluded or fail the entire batch per chosen policy; never export unauthorized records on PIP failure.
- **Background jobs:** execution time may differ from enqueue time. Test revoked rights, changed resource states, and how workers verify delegation scope.
- **Retries:** timeouts may cause clients to resend requests; test idempotency/conditional updates and ensure retries never bypass authorization decisions.

When batches permit **partial success**, every processed item needs an independent `Permit` basis; `Indeterminate` items must never join the success group. Under **all-or-nothing**, a single unauthorized item must abort the entire transaction per contract.

## 9. Testing Caches, Revocations, and TOCTOU

### Stale Caches After Permission Changes

A non-expired JWT may still carry an old `editor` role after permissions were revoked. Tests must match **effectiveness SLAs**: must revocation take effect immediately, within seconds, or within a defined bound? If near-immediate effect is required, test invalidation events or authoritative lookups; never rely on unbounded `Permit` caches.

Key cases:

- Revoke role or tenant membership then replay old action: permission ceases within SLA window.
- Switch `activeTenantId` while keeping identical subject/resource ID: never reuse decisions from the prior tenant.
- Change `classification` from `public` to `restricted`: caches must obey freshness policy.
- Disable account or revoke session: never treat issued `Permit` as indefinite proof.
- Bump policy version: nodes must recognize versions and handle desynchronization safely.

### TOCTOU: Valid at T1, Invalid at T3

```text
T1: PDP sees report.status = draft, returns Permit.
T2: Another transaction moves report to locked.
T3: API attempts to UPDATE report using T1's decision.
```

Tests can pause execution after T1 using a test barrier, run T2 from another request, then let T3 resume. Expect zero updates and zero success events. Enforcement typically uses transactions, optimistic version checks, or conditional writes including state and tenant boundaries in `WHERE`. When permissions span multiple independent services, document consistency guarantees and re-checking behavior; never assume single-table SQL guards roles in another service.

## 10. Testing Misconfigurations and Policy Changes

Outages do not stem solely from infrastructure going down; **code or policy changes** also create failure paths needing tests.

| Deployment scenario | Expected |
|---|---|
| Added route `POST /reports/:id/publish` without declaring action | Route coverage check catches it; runtime denies via default deny |
| Policy has syntax error | Broken policy never treated as grant |
| PIP schema renames `tenantId` to `tenant_id` | Missing mandatory field → no permission granted |
| RBAC `Allow` yet ABAC `Deny` | Combining algorithm yields denial as designed |
| Legacy `admin` role meets new resource type | Never auto-opens without matching policy |
| One node uses stale policy after rollout | Decisions satisfy consistency/version SLAs; never bypass revocations |
| Policy not yet loaded after deploy | PEP never serves protected requests with default-open rights |

Run negative tests for every new action and resource type in addition to standard role tests. Even a complete policy registry cannot protect an endpoint if the endpoint **skips calling the PEP**; therefore test route/service coverage, including internal routes, webhooks, GraphQL resolvers, and background jobs.

## 11. Production Observability and Measuring Test Quality

The success metric is **proven security boundaries**, not raw test count.

| Coverage dimension | Must prove |
|---|---|
| **Dependency faults** | Timeouts/errors in identity, PIP, PDP, policy store, DB, and audit all block safely |
| **Authorization branches** | Tests cover `Permit`, `Deny`, `NotApplicable`, `Indeterminate`, and combining conflicts |
| **Resource/tenant** | Roles cannot touch cross-owner or cross-tenant objects |
| **Data paths** | Detail, list, search, count, export, and worker paths never bypass boundaries |
| **Concurrency** | Versions, state locks, and revoked permissions behave per requirements |
| **Observability** | Request ID, reason code, latency, and policy version logged; no secrets leaked |

In production, track `Indeterminate` rates, PIP/PDP timeouts, policy version drift, stale caches, cross-tenant block counts, and version-conflict update failures. Spikes in `authorization_unavailable` demand investigation; never "fix" them by returning `Permit` when the PDP is down.

**Availability tradeoff:** fail closed can render an API temporarily unavailable during PIP/PDP outages. To limit impact, use sensible timeouts, circuit breakers, scope/freshness-verified caches, service redundancy, and operational SLOs. If designing a special fallback for a scenario, pre-approve explicit permission rules and test them separately; fallbacks must never turn failures into broader rights.

## 12. Case Study Exercise

A multi-tenant system exposes `POST /reports/R42/approve`. Mai is `approver` in tenant A; `R42` also belongs to tenant A. The PDP queries the PIP for membership, role, and report status. Role caches live up to 10 minutes.

During the day, the following happen sequentially:

1. PIP times out while Mai approves.
2. One PDP node still holds `approver` after Mai's rights are revoked.
3. PDP returns `Permit` while report is `draft`, yet report locks before write.
4. An export job contains 20 tenant A reports and one tenant B report.
5. Mandatory audit fails after PDP `Permit` yet before the write operation.

**Task:** For each scenario, identify the fault-injection point, invariant to preserve, authorization/HTTP outcome, and what to check across database, responses, event queues, and audits to prove no unauthorized action occurred.

**Hints:** PIP timeout leads to `Indeterminate` and PEP blocks. Revoked roles must expire within SLA bounds; cache keys/invalidations must include tenant and permission-affecting attributes. TOCTOU requires conditional updates/transactions. Batches must evaluate item-by-item or abort completely. Mandatory audit failure halts writes; for post-commit result audits, use transactions/outboxes or durable equivalents when evidence must never be lost.

## 13. Key Takeaways

**Error-path testing** proves authorization holds its limits when any component or attribute becomes untrustworthy. A test has real value when it simultaneously asserts: **no valid `Permit`, no access**, **no unauthorized side effects**, **no data leaks via APIs/batches/exports**, and **sufficient trail for investigation**. Verification must exercise the real PEP, PDP, PIP, and data layer across exact subject, action, resource, tenant, context, and execution-time conditions. When error paths are systematically tested, fail-safe becomes a provable property rather than merely a rule written in documentation.
