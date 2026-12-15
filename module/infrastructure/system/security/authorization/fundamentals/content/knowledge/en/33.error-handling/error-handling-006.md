# Do Not Let Stack Traces Leak Policy: Safe Authorization Error Handling

Suppose a user lacking permission to open report `R99` sends `GET /api/reports/R99`. The backend properly checks owner/ACL and denies the request. However, the API returns this error:

```json
{
  "status": 500,
  "message": "AccessDenied: report R99 belongs to user:bob in tenant:alpha",
  "stack": "PolicyDeniedError: rule confidential_reports_owner_or_admin\n  at canReadConfidentialReport (/srv/app/policies/reports.ts:87:17)\n  at ReportAuthorizationService.requireOwner (/srv/app/authz/report.ts:144:11)",
  "policy": {
    "name": "confidential_reports_owner_or_admin",
    "fallbackRole": "tenant_supervisor"
  }
}
```

**The read action was blocked, yet secrets were still leaked.** From the error response alone, an attacker learns that **R99 may exist**, who owns it, which tenant contains it, the rule name, source code structure, and a potential privileged fallback branch. An attacker can repeat this across many resource IDs to map identities, ACLs, permissions, organizational structure, or potential privilege-escalation paths. Worse errors even expose SQL, connection strings, access tokens, cookies, or report data.

The topic **"Do Not Let Stack Traces Leak Policy"** belongs to the **Error handling** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The module aims to master authorization by **subject – action – resource – context**, distinguish authentication from authorization, and practice RBAC, ABAC, object-level control, tenant isolation, server-side enforcement, policy management, auditing, and access-vulnerability testing. This lesson focuses on an often-overlooked boundary: **Deny/Indeterminate decisions must be expressed as safe errors without accidentally turning exceptions, logs, or debug screens into policy-disclosure APIs**.

Remember immediately: **hiding stack traces does not replace permission checks**. Users must still be denied when lacking authority, even if they know every policy name; hiding error details is a separate defense layer to reduce information leakage and avoid creating additional attack vectors.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **stack traces, exception messages, policy evaluation traces, and debug metadata** can leak sensitive information even when authorization denies the request.
2. Distinguish data **permitted in client responses**, data **permitted in internal logs/audits**, and data that **should never be stored or transmitted in ordinary form**.
3. Map `Unauthenticated`, `Deny`, `Indeterminate`, `StepUpRequired`, and system errors to consistent, **fail-closed** HTTP/gRPC/GraphQL responses.
4. Design a **public error contract** with stable error codes, generic descriptions, and server-issued request/correlation IDs; never returning `error.stack`, raw `cause`, or sensitive policy attributes.
5. Build TypeScript/Express middleware and service-boundary error mapping; separate **business denials**, **unexpected failures**, and **audit/policy-dependency outages**.
6. Control leaks across REST, GraphQL, gRPC, SSE/streaming, HTML, caches/CDNs, background jobs, DLQs, and observability tooling.
7. Write tests for BOLA/IDOR, tenant enumeration, logging, error serializers, debug flags, exception chains, and retry/fallback paths.

## 2. What Is a Stack Trace, and What Can Be Leaked?

A **stack trace** records the active call frames when an error occurs: function names, files, line numbers, packages, paths, and sometimes exception messages and associated data. For backend engineers, this is highly useful for debugging; for unauthorized clients, it is **out-of-contract information disclosure**.

Example of a seemingly harmless error message:

```text
AuthorizationError: policy tenant_admin_or_owner failed
    at canReadPayroll (/workspace/service/src/authz/payroll-policy.ts:66:18)
    at PayrollRepository.findWithTenantScope (/workspace/service/src/db/payroll.ts:103:11)
    at getPayrollById (/workspace/service/src/http/routes/payroll.ts:44:9)
```

It can disclose:

| Information Type | Leak Example | Risk |
|---|---|---|
| **Internal rules/policies** | `tenant_admin_or_owner`, `requiresFinanceMfa` | Reveals permission model, branches, and areas to probe |
| **Execution structure** | Service names, classes, files, line numbers, packages | Aids endpoint discovery or finding implementation discrepancies |
| **Resource metadata** | `ownerId=bob`, `classification=restricted` | Leaks existence/attributes of a denied object |
| **Tenant/organization** | `tenantId=alpha`, internal project IDs | Leaks organizational boundaries and data relationships |
| **Subject attributes** | Role lists, departments, clearance, assurance levels | Leaks org structure/permissions, potentially personal data |
| **Business data** | Amounts, invoice titles, addresses, emails, account numbers | Leaks content the user is unauthorized to view |
| **Credentials/secrets** | Bearer tokens, session cookies, database DSNs, API keys | Increases risk of account takeover or unauthorized access |
| **Infrastructure** | Internal hostnames, database schemas, service-to-service URLs | Aids system mapping |
| **Policy decision internals** | `missingPermission=payroll:export`, predicate lists | Creates an "oracle" to infer rules or objects |

Not every function name or role name is an absolute secret. However, **never broadcast information beyond what the caller needs**. Rely on the API contract and threat model to decide client-facing detail, rather than exposing whatever `stack` field a framework includes by default.

### A Subtler Leak: Exception Messages

Disabling `stack` alone is not enough:

```json
{
  "error": "Forbidden",
  "details": "Order O-77 belongs to tenant beta and you only have order:read@alpha"
}
```

This is still a **policy/tenant oracle**. Sometimes `error.message` is more dangerous than a stack trace because developers embedded resource facts, SQL, or denial reasons directly into the message. Never forward raw exception messages/causes to clients just because the `stack` field was stripped.

## 3. Distinguishing Decisions from Technical Errors

An authorization engine can return different effects or outcomes:

| State | Meaning | Are Side Effects or Protected Data Permitted? |
|---|---|---|
| **Permit** | Subject satisfies policy for action/resource/context | Permitted only **within exact scope and obligations** |
| **Deny** | Insufficient permissions or matching deny rule | **No** |
| **Indeterminate** | Missing facts, policy/PIP/PDP failure, cannot decide reliably | **No**; fail closed, may safely retry evaluation |
| **StepUpRequired** | Policy requires higher assurance/additional verification step | **No**, until step-up completes and policy is re-evaluated |
| **Unauthenticated** | No valid principal under authn contract | **No**; handle with appropriate 401/login flow |

A **valid Deny is not a crash**. Policy may deny because the actor lacks `report:read`, the tenant mismatches, the object is outside the ACL, or classification is too high. The user response may simply say "You do not have permission to perform this action" or a 404 designed not to confirm resource existence. There is no need to report predicate names.

Conversely, **Indeterminate does not mean Deny in terms of root cause**, yet **must equal Deny in preventing impact**: never run UPDATE/export/approve or return data to the client. Operationally, Indeterminate typically maps to unavailable/5xx status; distinguish it in audits to track system outages instead of falsely reporting "user lacks permission."

### Fail-Open Example Caused by Catching Exceptions

```ts
// WRONG: any PDP error becomes Permit.
async function canExportReport(userId: string, reportId: string) {
  try {
    return await policyClient.check(userId, "report:export", reportId);
  } catch (error) {
    console.error(error);
    return true; // EASILY CREATES A BYPASS when PDP is unavailable.
  }
}
```

Fix by principle: return `Indeterminate` or throw a classified internal error, ensuring **no side effects occur** at the PEP. Retry with backoff/deadline only if safe; never fall back to an out-of-scope or expired cached `Permit`.

## 4. Two Information Planes: Public Response and Internal Evidence

For every authorization failure, separate:

1. **Public response contract**: stable error code, generic message, optionally next-step guidance for the user (login, request access, step-up), and an opaque request ID.
2. **Protected operational evidence**: policy version, decision effect, internal reason code, resource type and controlled identifier, actor/tenant from trusted sources, correlation/trace ID, dependency status, and outcome. Accessible only in log/audit systems with appropriate permissions.

Example **public response**:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7dd59

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "You do not have permission to perform this action.",
  "requestId": "req-7dd59"
}
```

The address in `type` here is a **public error-type identifier** owned by the API, **not** a policy source URL, PDP endpoint, or stack location. This follows the spirit of **Problem Details for HTTP APIs (RFC 9457)**; `requestId` is a system-defined extension, not a mandatory field of the standard. APIs may use another error schema as long as the contract is consistent and safe.

Example **controlled internal audit** for the same request:

```json
{
  "eventType": "authorization.decision",
  "requestId": "req-7dd59",
  "actorId": "user:alice",
  "tenantId": "alpha",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R99",
  "policyVersion": "reports-v6",
  "effect": "Deny",
  "reasonCode": "object_acl_not_granted",
  "outcome": "no_data_returned"
}
```

Do not automatically log **all** policy inputs/PIP facts, raw requests/responses, stacks, or tokens. The example audit stores only **necessary metadata for a defined purpose**, and audit-log access control must block other tenants and unauthorized personnel. In high-privacy systems, even resource IDs and reason codes may require classification, pseudonymization, or narrow retention.

## 5. HTTP 401, 403, 404, 5xx, and Step-Up: Choosing the Right Semantics

| Scenario | Typically Appropriate HTTP Status | Suggested Public Message |
|---|---:|---|
| Missing or invalid credentials for protected resource | **401** | Login or re-authentication required |
| Authenticated, lacks permission on feature | **403** | Not permitted to perform this action |
| Resource outside tenant/ACL and existence should be concealed | **404** or 403 per policy | Resource not found |
| Resource genuinely does not exist | **404** | Resource not found |
| PDP/PIP unavailable, timeout, required attributes missing | **503** or safe 5xx | Feature temporarily unavailable |
| Insufficient step-up/MFA per policy | Dedicated flow or 401/403 per contract | Additional verification required |
| Data changed between check and commit | **409** or 412 per concurrency contract | Data has changed, please reload |
| Payload violates schema | **400**/422 per API contract | Invalid request |

These are **design guidelines**, not a mandatory mapping for every framework. In HTTP, 401 typically involves an authentication challenge; for protected resources using that mechanism, `WWW-Authenticate` must be handled per protocol without leaking token contents or internal policies. `403` does not require announcing "you are missing role ABC." `404` can reduce existence leaks, yet **status codes alone cannot guarantee complete protection against enumeration**.

### Nonexistent Resource or Denied?

Suppose Alice asks `GET /reports/R99` where Bob is the owner. Returning:

```json
{ "error": "Report exists but owner=user:bob, contact Bob to request ACL" }
```

confirms information Alice is not authorized to know. A safe contract can return the **same 404 message** for "does not exist" and "outside read scope" after checking tenant/object. Never return owner, classification, project name, or counts in a denial response.

However, internal users may have permission to **view metadata to request access** even when they cannot read contents. That requires a **separate action and policy**, such as `report:discover`, rather than inadvertently granting metadata through error messages.

### Do Not Turn Every Error into 404

If the PIP breaks and owner/tenant cannot be determined, returning 404 can mislead operations into thinking "the resource was deleted." The system should **fail closed on permissions** while recording Indeterminate/unavailable in logs, and the public response can be a generic 503. If a deadline/retry hint is included, avoid leaking internals through the hint; do not set `Retry-After` arbitrarily without basis.

## 6. Policy Leak Paths Beyond the `stack` Field

Errors can surface across many layers:

| Channel | Dangerous Example | Mitigation |
|---|---|---|
| REST JSON `message/details` | Raw `error.message` containing ACL/owner | Allowlisted response DTO, never serialize exceptions |
| HTML error pages / dev overlays | Stack traces and source snippets | Disable developer overlays in public/prod environments |
| GraphQL `errors[].extensions` | `exception.stacktrace`/`originalError` | Formatter/error masking at the GraphQL boundary |
| gRPC status/details/metadata | Serialized exceptions, internal enums/rules | Map to safe gRPC codes/messages |
| SSE/WebSocket events | `{"error": "...policy stack..."}` | Finite protocol error codes, never send raw errors |
| Queues/DLQs/job statuses | Raw worker exceptions, internal retry payloads | Store minimal status/codes; restrict DLQ access |
| Background emails/notifications | "Denied because admin role X" | Send messages appropriate only to recipient/policy |
| Caches/CDNs/proxies | Caching a 403 with user metadata for others | No-store/private, properly partitioned cache keys |
| Tracing/APM/monitoring | Full exceptions, headers, policy inputs, PII | Redaction prior to export, access/retention controls |
| Reverse proxy/WAF logs | URL queries containing tokens or secret resources | Never put secrets in queries, log minimization |
| Webhooks / callbacks | Raw exceptions from internal services | Dedicated error contract, never leak internals externally |
| Test/debug endpoints | Returning policy decision traces to any caller | Separately authorized admin debug, never public |

**No single `showStack=false` toggle protects the whole system.** A framework may mask REST yet expose stacks via GraphQL; an API may be clean while a Sentry/OTel exporter automatically captures `exception.stacktrace`, `http.request.header.authorization`, or message broker headers. Define an **error data-handling policy** across all entry points and sinks.

## 7. Threat Model: A Denial Can Become an Oracle

An **oracle** is a response that lets a caller infer a fact they are not allowed to know. In authorization, differences in error status, message, payload, count, headers, retries, or timing can create an oracle.

Example requests:

```http
GET /api/tenants/alpha/reports/R99
GET /api/tenants/alpha/reports/R100
GET /api/tenants/beta/reports/B17
```

If responses return `403: report exists, belongs to Bob`, `404: absent`, and `400: tenant beta disabled` respectively, the caller can map resources/tenants from responses even without reading data. A uniform denial layer reduces public leakage, yet you must also examine search, pagination/counts, response sizes, cache behavior, redirects, and processing time.

### Avoiding False Claims About "Constant Time"

Not every business API can or should run in strictly constant time. Instead: standardize public responses per existence-concealment policy, return no unauthorized metadata, enforce rate limits, audit probing, and check for obvious discrepancies across unauthorized branches. For ultra-sensitive systems, apply additional side-channel mitigations suited to the threat model. **Never claim that status 404 + identical JSON completely eliminates inference.**

### Prioritize Real Authorization First

If an endpoint lets Alice read R99 because object ACLs are missing, masking the stack trace does not fix the BOLA vulnerability. The proper order is: **service PEP/Deny-by-default + query/data scoping**, followed by **minimal error responses + safe observability**. Both layers need testing; neither substitutes for the other.

## 8. Error Handling Architecture: Internal Decisions Never Flow Straight to the Network

A clean architecture defines four boundaries:

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser / API client
    participant H as HTTP adapter / Error boundary
    participant S as Report service / PEP
    participant P as PDP / PIP
    participant A as Protected audit / Monitoring
    U->>H: GET /reports/R99
    H->>H: Authenticate, generate trusted requestId
    H->>S: getReport(verifiedActor, R99)
    S->>P: Decide(report:read, canonical R99, tenant)
    P-->>S: Deny (internal reason=object_acl_not_granted)
    S->>A: Decision audit, requestId, outcome=no_data
    S-->>H: Typed failure NOT_FOUND_OR_DENIED
    H-->>U: 404 + public detail + opaque requestId
```

**PDP/PIP** does not construct HTTP responses. **Service PEP** understands that `Deny`/`Indeterminate` forbids reads/writes. **HTTP adapter/error boundary** maps the outcome to a **public-safe code** and status, while the **audit sink** receives only internally classified data and never feeds back into the response.

### Common Mistake: Serializing Exception Objects

```ts
// WRONG: may send raw message, stack, cause, policy metadata.
app.use((err, req, res, next) => {
  res.status(err.statusCode || 500).json({
    error: err,
    message: err.message,
    stack: err.stack,
    cause: err.cause,
    details: err.policyDecision,
  });
});
```

Even though `JSON.stringify(new Error(...))` often omits `message/stack` due to property descriptors, that is **not a security guarantee**. Custom error subclasses with enumerable fields, framework serializers, middleware, or loggers can expose the entire cause chain. Use a **public allowlist response builder**, not a blacklist of a few fields on raw objects.

### Do Not Derive HTTP Responses Directly from PDP `reasonCode`

`reasonCode=missing_clearance_for_payroll` may be needed for audits; it should not be used verbatim as `detail`. An API can map many internal reasons to a single public `ACCESS_DENIED` or `RESOURCE_NOT_FOUND` under an anti-enumeration policy. Any detailed user-facing reasons must be **independently designed and reviewed for information disclosure**, never via shortcuts like `res.send(decision.reason)`.

## 9. Designing Error Taxonomy and Public Contracts

A testable contract uses a **finite error kind**:

| Internal Kind at Boundary | HTTP | Public Code | Public Detail |
|---|---:|---|---|
| `AUTHENTICATION_REQUIRED` | 401 | `AUTHENTICATION_REQUIRED` | Authentication required |
| `ACCESS_DENIED` | 403 | `ACCESS_DENIED` | You do not have permission to perform this action |
| `RESOURCE_NOT_FOUND_OR_DENIED` | 404 | `RESOURCE_NOT_FOUND` | Resource not found |
| `STEP_UP_REQUIRED` | 403 or defined flow | `STEP_UP_REQUIRED` | Additional verification required |
| `POLICY_UNAVAILABLE` | 503 | `SERVICE_UNAVAILABLE` | Service temporarily unavailable |
| `VALIDATION_FAILED` | 400 | `INVALID_REQUEST` | Invalid request data |
| `STATE_CHANGED` | 409 | `CONFLICT` | Data has changed |
| `UNEXPECTED_FAILURE` | 500 | `INTERNAL_ERROR` | Unable to process request |

**Public codes are API contracts, not policy names or exception classes.** Never use `DenyException_ReportR99OwnerBob` or `NO_FINANCE_ROLE_POLICY_72` as public error codes; adding a new rule should not create a public channel to infer it by default.

### Public Request IDs Must Be Opaque

A request ID useful for users to provide to support for lookup:

```text
Request reference: req-7dd59
```

Request IDs must be generated or validated by the server or a trusted layer, with enforced format and length limits, containing no user IDs, tenant IDs, resource IDs, sensitive timestamps, or secrets. Never echo raw `X-Request-Id` from untrusted clients, as it may contain newlines, log-injection payloads, or strings crafted to mislead log reviewers. Internal trace IDs can correlate with request IDs without becoming bearer tokens.

### A Minimal 403 Response

```json
{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "You do not have permission to perform this action.",
  "requestId": "req-7dd59"
}
```

Never return `rolesRequired`, `ownerId`, `policyExpression`, `tenantAdminAllowed`, or `resourceExists`. If the UI needs to know whether to render a button, use an **authorized capability endpoint/DTO** scoped to the resource rather than crafting errors that reveal "which permissions are missing."

## 10. TypeScript: Typed Decision and Error Models

A clean pattern avoids exceptions for **expected business denials**. The service returns strongly typed results; unexpected exceptions are handled by the shared boundary.

```ts
type PolicyDecision =
  | { effect: "Permit"; obligations: readonly string[] }
  | { effect: "Deny"; reasonCode: string }
  | { effect: "Indeterminate"; reasonCode: string }
  | { effect: "StepUpRequired"; reasonCode: string };

type FailureKind =
  | "AUTHENTICATION_REQUIRED"
  | "ACCESS_DENIED"
  | "RESOURCE_NOT_FOUND_OR_DENIED"
  | "STEP_UP_REQUIRED"
  | "POLICY_UNAVAILABLE"
  | "VALIDATION_FAILED"
  | "STATE_CHANGED"
  | "UNEXPECTED_FAILURE";

type AppFailure = Readonly<{
  kind: FailureKind;
  // Internal diagnostic code; never passed directly to responses.
  diagnosticCode: string;
}>;

type Result<T> =
  | { ok: true; value: T }
  | { ok: false; failure: AppFailure };

const success = <T>(value: T): Result<T> =>
  ({ ok: true, value });

const failure = <T>(
  kind: FailureKind,
  diagnosticCode: string,
): Result<T> => ({
  ok: false,
  failure: { kind, diagnosticCode },
});

type VerifiedActor = Readonly<{
  subjectId: string;
  tenantId: string;
  sessionValid: boolean;
  requestId: string;
}>;

type Report = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  title: string;
  classification: "internal" | "restricted";
}>;

type ReportView = Readonly<{
  id: string;
  title: string;
}>;
```

Here `diagnosticCode` must be a **normalized** value containing no free-form messages or stacks. For example, `OBJECT_ACL_DENY` is useful for auditing; never store `"OBJECT_ACL_DENY owner=bob resource=R99"` in the same field. Other required metadata belongs in dedicated, classified, and protected fields.

### Existence-Concealment Policy Is an Intentional Choice

For sensitive report endpoints, the product may intentionally use `RESOURCE_NOT_FOUND_OR_DENIED` for out-of-scope object IDs, while general feature routes may return `ACCESS_DENIED`. Do not make "every Deny is 404" an absolute rule: users may need to know they lack permission for an action they are already allowed to discover, yet that disclosure must be **authorized by product policy**.

## 11. TypeScript: Service PEP Without Using Exceptions as Public Responses

The following example enforces this policy: the user must hold `report:read` in the tenant, the record must belong to that tenant, the actor must be the owner or have a read ACL, and clearance must be sufficient. The endpoint does not disclose whether a denied object exists. Interfaces represent contracts to be implemented using trusted data sources.

```ts
interface SubjectFacts {
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<
    Record<string, readonly string[]>
  >;
  clearance: "internal" | "restricted";
}

interface ReportFacts extends Report {
  readableBy: readonly string[];
}

interface SubjectPip {
  loadCurrent(subjectId: string): Promise<SubjectFacts | null>;
}

interface ReportRepository {
  // Must enforce tenant scoping before returning raw rows.
  findWithinTenant(
    id: string,
    tenantId: string,
  ): Promise<ReportFacts | null>;
}

interface PolicyAudit {
  record(input: {
    requestId: string;
    subjectId: string;
    tenantId: string;
    resourceType: "report";
    resourceId: string;
    action: "report:read";
    effect: "Permit" | "Deny" | "Indeterminate";
    diagnosticCode: string;
    outcome: "no_data" | "authorized_data";
  }): Promise<void>;
}

function decideReportRead(
  ctx: VerifiedActor,
  subject: SubjectFacts,
  report: ReportFacts,
): PolicyDecision {
  if (!ctx.subjectId || !ctx.tenantId ||
      !subject.id || !report.id ||
      !report.tenantId || !report.ownerId ||
      typeof report.title !== "string" ||
      (report.classification !== "internal" &&
       report.classification !== "restricted") ||
      (subject.clearance !== "internal" &&
       subject.clearance !== "restricted") ||
      !Array.isArray(subject.memberTenantIds) ||
      !Array.isArray(report.readableBy))
    return { effect: "Indeterminate", reasonCode: "MISSING_FACTS" };

  if (!ctx.sessionValid || !subject.active ||
      ctx.subjectId !== subject.id ||
      report.tenantId !== ctx.tenantId ||
      !subject.memberTenantIds.includes(ctx.tenantId))
    return { effect: "Deny", reasonCode: "IDENTITY_OR_TENANT_DENY" };

  const permissions = subject.permissionsByTenant[ctx.tenantId];
  if (!Array.isArray(permissions))
    return { effect: "Indeterminate", reasonCode: "MISSING_ENTITLEMENTS" };
  if (!permissions.includes("report:read"))
    return { effect: "Deny", reasonCode: "MISSING_ACTION_PERMISSION" };

  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return { effect: "Deny", reasonCode: "CLASSIFICATION_DENY" };

  if (report.ownerId !== subject.id &&
      !report.readableBy.includes(subject.id))
    return { effect: "Deny", reasonCode: "OBJECT_ACL_DENY" };

  return { effect: "Permit", obligations: ["allowlist_report_fields"] };
}

class ReportReadService {
  constructor(
    private readonly subjects: SubjectPip,
    private readonly reports: ReportRepository,
    private readonly audit: PolicyAudit,
  ) {}

  async getDetail(
    ctx: VerifiedActor,
    candidateReportId: unknown,
  ): Promise<Result<ReportView>> {
    const reportId =
      typeof candidateReportId === "string" &&
      /^R[0-9]{1,12}$/.test(candidateReportId)
        ? candidateReportId : null;
    if (!reportId || !ctx.subjectId || !ctx.tenantId)
      return failure("VALIDATION_FAILED", "INVALID_REPORT_REQUEST");
    if (!ctx.sessionValid)
      return failure("AUTHENTICATION_REQUIRED", "SESSION_INVALID");

    let subject: SubjectFacts | null;
    let report: ReportFacts | null;
    try {
      [subject, report] = await Promise.all([
        this.subjects.loadCurrent(ctx.subjectId),
        this.reports.findWithinTenant(reportId, ctx.tenantId),
      ]);
    } catch {
      // Never propagate raw DB/PDP exceptions into public results.
      return failure("POLICY_UNAVAILABLE", "PIP_OR_STORAGE_ERROR");
    }

    if (!subject || !report)
      return failure(
        "RESOURCE_NOT_FOUND_OR_DENIED",
        "REPORT_NOT_RESOLVED_WITHIN_SCOPE",
      );

    const decision = decideReportRead(ctx, subject, report);
    const effect =
      decision.effect === "Permit" ||
      decision.effect === "Deny" ||
      decision.effect === "Indeterminate"
        ? decision.effect
        : "Indeterminate";

    try {
      await this.audit.record({
        requestId: ctx.requestId,
        subjectId: ctx.subjectId,
        tenantId: ctx.tenantId,
        resourceType: "report",
        resourceId: report.id,
        action: "report:read",
        effect,
        diagnosticCode: decision.effect === "Permit"
          ? "PERMIT_REPORT_READ" : decision.reasonCode,
        outcome: decision.effect === "Permit"
          ? "authorized_data" : "no_data",
      });
    } catch {
      // Example requires durable audit; if writing fails, return no data.
      return failure("POLICY_UNAVAILABLE", "AUDIT_WRITE_FAILED");
    }

    if (decision.effect === "Indeterminate")
      return failure("POLICY_UNAVAILABLE", decision.reasonCode);
    if (decision.effect === "StepUpRequired")
      return failure("STEP_UP_REQUIRED", decision.reasonCode);
    if (decision.effect !== "Permit")
      return failure(
        "RESOURCE_NOT_FOUND_OR_DENIED",
        decision.reasonCode,
      );

    // Allowlist: never return raw report/owner/ACL.
    return success({ id: report.id, title: report.title });
  }
}
```

**Illustrative code is not a production implementation.** Adapters must validate types at runtime; `VerifiedActor` must be constructed solely by trusted authn middleware, never cast from request body/headers. Production policies also need field-level handling, obligations, versioning, policy errors, PIP TTLs, and audit transactions. Logging `authorized_data` in the audit example represents **intent to return the DTO**; to know actual bytes sent, emit separate outcome telemetry at the HTTP boundary rather than claiming success if the client disconnects.

### Why Not Put `decision.reasonCode` in HTTP?

Reason codes can reveal ACLs/clearances or how a policy failed. The service returns `AppFailure.kind` made public at the boundary; `diagnosticCode` serves auditing/troubleshooting in authorized channels. This **type separation** reduces the risk of a developer writing `res.json(decision)` or `res.status(403).send(error.message)`.

## 12. TypeScript: Mapping Failures to Public Problem Details

An error mapper can be decoupled from services and frameworks. The pattern below never reads `stack` or `message` from an exception:

```ts
type PublicProblem = Readonly<{
  type: string;
  title: string;
  status: number;
  detail: string;
  requestId: string;
}>;

type PublicFailureKind = FailureKind;

const PUBLIC_FAILURES: Readonly<
  Record<PublicFailureKind, {
    status: number; slug: string; title: string; detail: string;
  }>
> = {
  AUTHENTICATION_REQUIRED: {
    status: 401, slug: "authentication-required",
    title: "Authentication required",
    detail: "Please authenticate to continue.",
  },
  ACCESS_DENIED: {
    status: 403, slug: "access-denied",
    title: "Access denied",
    detail: "You do not have permission to perform this action.",
  },
  RESOURCE_NOT_FOUND_OR_DENIED: {
    status: 404, slug: "not-found",
    title: "Not found",
    detail: "Resource not found.",
  },
  STEP_UP_REQUIRED: {
    status: 403, slug: "additional-verification-required",
    title: "Additional verification required",
    detail: "Additional verification is required to continue.",
  },
  POLICY_UNAVAILABLE: {
    status: 503, slug: "service-unavailable",
    title: "Service unavailable",
    detail: "Unable to process request right now.",
  },
  VALIDATION_FAILED: {
    status: 400, slug: "invalid-request",
    title: "Invalid request",
    detail: "Invalid request data.",
  },
  STATE_CHANGED: {
    status: 409, slug: "conflict",
    title: "Conflict",
    detail: "Data has changed. Please reload.",
  },
  UNEXPECTED_FAILURE: {
    status: 500, slug: "internal-error",
    title: "Internal error",
    detail: "Unable to process request.",
  },
};

function publicProblem(
  kind: FailureKind,
  trustedRequestId: string,
): PublicProblem {
  const info = PUBLIC_FAILURES[kind];
  return {
    type: "https://api.example.test/problems/" + info.slug,
    title: info.title,
    status: info.status,
    detail: info.detail,
    requestId: trustedRequestId,
  };
}
```

**Invariant:** public responses must be built strictly from a **constant allowlist** and a trusted request ID. Raw exception objects, resource owners, tenants, rule sources, SQL, `decision.reasonCode`, and environment information **never** enter `PublicProblem`. When adding a new error kind, publicly review the slug/title/detail/status; never let a code received from the PDP automatically become a slug.

## 13. Express Error Boundary and Unexpected Exceptions

The Express/TypeScript snippet below sketches error serialization:

```ts
import { randomUUID } from "node:crypto";
import type {
  Request, Response, NextFunction, RequestHandler,
  ErrorRequestHandler,
} from "express";

type RequestWithContext = Request & {
  trustedActor?: VerifiedActor;
  trustedRequestId?: string;
};

const assignRequestId: RequestHandler = (req, res, next) => {
  const r = req as RequestWithContext;
  r.trustedRequestId = "req-" + randomUUID();
  res.setHeader("X-Request-Id", r.trustedRequestId);
  next();
};

const asyncRoute = (
  handler: (
    req: Request, res: Response,
  ) => Promise<void>,
): RequestHandler => (req, res, next) => {
  Promise.resolve(handler(req, res)).catch(next);
};

// Logger accepts allowlisted fields only; NEVER serialize err.
function logUnexpectedFailure(input: {
  requestId: string;
  errorClass: string;
  errorBucket: string;
}): void {
  securityLogger.error("api_failure", input);
}

const safeErrorBoundary: ErrorRequestHandler =
  (err: unknown, req: Request, res: Response, next: NextFunction) => {
    const r = req as RequestWithContext;
    const requestId = r.trustedRequestId ?? "req-unavailable";

    // Do not extract err.message, err.stack, err.cause, or custom fields.
    logUnexpectedFailure({
      requestId,
      errorClass: "unexpected_server_exception",
      errorBucket: "UNEXPECTED_FAILURE",
    });

    if (res.headersSent) {
      // Cannot replace already streamed bytes. Delegate to framework
      // to close connection/resolve per reviewed configuration.
      return next(err);
    }

    const problem = publicProblem("UNEXPECTED_FAILURE", requestId);
    res.status(problem.status)
      .set("Cache-Control", "no-store")
      .type("application/problem+json")
      .json(problem);
  };

// In actual Express initialization:
// app.disable("x-powered-by");
// app.use(assignRequestId);
// app.use(trustedAuthnMiddleware);
// app.get("/reports/:id", asyncRoute(async (req, res) => {
//   const ctx = (req as RequestWithContext).trustedActor;
//   if (!ctx) {
//     const p = publicProblem("AUTHENTICATION_REQUIRED",
//       (req as RequestWithContext).trustedRequestId!);
//     res.status(p.status).json(p);
//     return;
//   }
//   const result = await reportReadService.getDetail(ctx, req.params.id);
//   if (!result.ok) {
//     const p = publicProblem(
//       result.failure.kind,
//       (req as RequestWithContext).trustedRequestId!,
//     );
//     res.status(p.status).set("Cache-Control", "no-store")
//       .type("application/problem+json").json(p);
//     return;
//   }
//   res.set("Cache-Control", "private, no-store").json(result.value);
// }));
// app.use(safeErrorBoundary); // AFTER all routes.
```

This is a **reference snippet with hypothetical adapters** (`securityLogger`, `trustedAuthnMiddleware`, `reportReadService`), not a standalone runnable app entrypoint. Framework versions may differ in how they handle rejected promises and error handlers; verify during integration. The error boundary intentionally **does not know how to make authorization decisions**: the PEP already handled that. For unexpected errors, the boundary maps generically to 500 and logs minimal metadata.

### A Trap in `headersSent`

Once SSR/SSE/streaming has started sending data, middleware cannot replace already sent bytes with a JSON 500. Therefore, **never stream sensitive fragments before authorization completes**. If an error occurs mid-stream, the application can close the connection and write secure audit/tracing records; never attempt to "inject a raw error" into the response to explain it. Verify actual runtime/proxy behavior in your deployment.

### Production Flags Are Not the Only Control

Many frameworks hide stacks by default in production, yet a developer can explicitly return `err.stack`, a custom serializer can record `cause`, a proxy can add HTML debug pages, a GraphQL plugin can expose `exception`, or a client may know how to trigger `?debug=true`. **Safety must be proven via contracts/tests across every deployment environment**, not merely by `NODE_ENV=production`.

## 14. Structured Logging: Enough to Investigate Without Becoming a Leak Store

A developer might disable stack traces over HTTP yet still log:

```ts
// WRONG: err/request may contain body, headers, raw PDP input,
// sensitive policy attributes, or secrets in the cause chain.
logger.error({ err, req, authorizationContext }, "Denied report access");
```

The output may be shipped to dashboards, SIEMs, APMs, error-tracking SaaS, object storage, or support environments with different access lists. **Logs are not safe by default merely because end users do not see them.** Control permissions, retention, and collection scope for every sink.

### Three Information Tiers to Classify

| Tier | Example | Controls |
|---|---|---|
| **Public** | `ACCESS_DENIED`, generic message, request ID | Can be returned to caller per API contract |
| **Protected operational** | Action, verified subject/tenant, resource ID when needed, effect, policy version, normalized reason code, latency | Authorized investigators only, retention/tenant scoping |
| **Highly sensitive/internal diagnostics** | Stack/source paths, raw exception causes, PIP responses, policy expressions, accounts, tokens | Not collected by default; if genuinely needed, require special access/scrubbing/short TTL controls |

A good rule is **event-structure allowlisting**, rather than relying on a post-hoc regex redactor after raw payloads have traversed multiple services. If stacks are needed for debugging, handle them in a trusted environment with explicit filtering/access procedures; never place them in standard audit events.

### Example Normalized Event

```json
{
  "event": "authorization.decision",
  "requestId": "req-7dd59",
  "actorId": "user:alice",
  "tenantId": "alpha",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R99",
  "effect": "Deny",
  "reasonCode": "OBJECT_ACL_DENY",
  "policyVersion": "reports-v6",
  "decisionSource": "report-service",
  "outcome": "no_data"
}
```

In high-privacy environments, even `resourceId` and `actorId` may require pseudonymization or exclusion from aggregate metrics. **No single audit schema fits every sensitivity level**; this illustrates preserving investigability without placing policy expressions/stacks or business data into logs.

### Log Injection and Client-Controlled Data

If a logger writes raw `req.headers["x-request-id"]`, `req.query`, `userAgent`, or unvalidated parser errors, a caller can inject newlines, JSON-like fragments, escape sequences, or `Permit`-like strings to corrupt audits. Use encoders/structured loggers with proper escaping, length limits, and format validation, and never treat user input as trusted labels/fields. Critical authorization fields must originate from **trusted context**.

### Separating Decision Audits from Diagnostic Logs

Audits are evidence of "who did what and what was decided," protected for integrity, retention, and access; debug logs are tools for diagnosing implementation bugs. Never treat `console.error(err)` as a tamper-resistant audit system. When pre-side-effect auditing is a mandatory obligation and audit writing fails, handle it per designed fail-closed/outbox policy rather than writing data while claiming no audit was needed.

## 15. GraphQL: `errors[]` Is Not the Place to Return Raw Exceptions

GraphQL has its own error contract: responses can contain both `data` and `errors[]` simultaneously. A faulty implementation:

```json
{
  "data": { "report": null },
  "errors": [{
    "message": "R99 is owned by bob and requires tenant_admin",
    "path": ["report", "financeEstimate"],
    "extensions": {
      "code": "FORBIDDEN",
      "exception": {
        "stacktrace": ["PolicyDeniedError ...", "at canViewFinance ..."],
        "pdpResponse": {
          "policy": "finance_owner_or_admin",
          "tenantId": "alpha"
        }
      }
    }
  }]
}
```

A GraphQL gateway might authenticate the actor once, yet **resolvers**, nested fields, and data loaders must still enforce authorization per object/field and tenant. `data.report=null` does not guarantee another path does not contain raw records. Inspect `errors[].message`, `errors[].extensions`, nested `data`, caching, and batching.

### Safe GraphQL Contract

```json
{
  "data": { "report": null },
  "errors": [{
    "message": "Resource not found.",
    "path": ["report"],
    "extensions": {
      "code": "NOT_FOUND",
      "requestId": "req-7dd59"
    }
  }]
}
```

In GraphQL, `path` is normally determined by field location in the query and may appear per GraphQL semantics; never inject resource IDs, owners, or policy identifiers into `path`/`locations`. Error formatters must **build a fresh public schema**, never passing through raw `originalError`, `extensions.exception`, or `stacktrace`. However, error masking does not replace resolver policy: unauthorized users must not receive `financeEstimate` even if the parent `report` is readable.

### Formatter Pseudocode

```ts
// Framework/version-independent pseudocode:
function formatGraphqlPublicError(
  error: GraphqlErrorLike,
  trustedRequestId: string,
) {
  const safeCode = mapKnownInternalFailureToPublicKind(
    error.internalFailureKind,
  ); // Unknown => UNEXPECTED_FAILURE

  const publicError = publicProblem(safeCode, trustedRequestId);
  return {
    message: publicError.detail,
    // path/location keeps only values the GraphQL framework evaluated safely.
    path: safeGraphqlPath(error),
    extensions: {
      code: publicError.status === 404 ? "NOT_FOUND" :
        publicError.status === 403 ? "FORBIDDEN" :
        publicError.status === 401 ? "UNAUTHENTICATED" :
        "INTERNAL_ERROR",
      requestId: trustedRequestId,
    },
  };
}
```

The hypothetical `mapKnownInternalFailureToPublicKind` accepts only **server-classified error kinds** rather than inferring from raw messages. `GraphqlErrorLike`/`safeGraphqlPath` are illustrative abstractions to be implemented and tested in your actual framework. If uncertain whether an extension is safe, **do not include that extension in the response**.

### Watching Partial Responses

A query:

```graphql
query {
  report(id: "R42") {
    title
    financeEstimateMinor
    attachments { id filename }
  }
}
```

may permit `title` while forbidding financial fields or attachments. Field resolvers must return safe nulls/errors per schema and guarantee no data appears in responses or cached loaders for forbidden fields. **Field-level authorization** is not solved solely by formatting `errors[]`.

## 16. gRPC, Internal RPC, and Status Details

gRPC has its own status codes. A rough mapping:

| Authorization Condition | Typical gRPC Status | Message |
|---|---|---|
| Unauthenticated | `UNAUTHENTICATED` | Authentication required |
| Insufficient permissions | `PERMISSION_DENIED` | Permission denied |
| Resource existence concealed | `NOT_FOUND` | Not found |
| PDP/PIP temporarily unavailable | `UNAVAILABLE` or `INTERNAL` per error | Service unavailable |
| State/version changed | `ABORTED`/`FAILED_PRECONDITION` per contract | Operation cannot be completed |

Do not pass `Error.message` containing role names, policies, SQL, or tokens into `grpc-status-details-bin`, trailing metadata, or exception stacks. Service-to-service callers **are not allowed by default to view internal policies** merely because they use mTLS; a caller could be a compromised workload or outside the resource's business scope.

### gRPC Pseudocode Example

```ts
// Pseudocode: map from AppFailure, never serialize raw exceptions.
function toGrpcSafeError(
  f: AppFailure,
  trustedRequestId: string,
) {
  switch (f.kind) {
    case "AUTHENTICATION_REQUIRED":
      return grpcError("UNAUTHENTICATED", "Authentication required",
        trustedRequestId);
    case "ACCESS_DENIED":
      return grpcError("PERMISSION_DENIED", "Permission denied",
        trustedRequestId);
    case "RESOURCE_NOT_FOUND_OR_DENIED":
      return grpcError("NOT_FOUND", "Not found", trustedRequestId);
    case "POLICY_UNAVAILABLE":
      return grpcError("UNAVAILABLE", "Service unavailable",
        trustedRequestId);
    default:
      return grpcError("INTERNAL", "Operation failed",
        trustedRequestId);
  }
}
```

A real adapter must use the gRPC library's enum codes and API. Never transmit `f.diagnosticCode` or raw `cause`; correlation IDs in metadata must be validated and bounded in length. gRPC interceptors, proto error types, and service mesh proxies must also be reviewed so they do not append internal stacks to responses.

### Service Identity Differs from Business Authorization

A service account allowed to call `DocumentService.GetReport` is not automatically permitted to read every tenant's reports. Downstream services must still verify actor/delegation/grants, action, resource owner/ACL, and tenant. When proof is lacking, return a safe `PERMISSION_DENIED`/`UNAVAILABLE`; **never return "service A needs scope secret_x"** to a caller unauthorized to inspect configuration.

## 17. SSR, HTML, Streaming, Caches, and Error Pages

Web systems have many error surfaces beyond JSON:

1. **SSR HTML**: template errors can render `error.stack` or raw resources loaded before Deny.
2. **Framework developer overlays**: display function names, source code, environment, request bodies, and stacks when running in dev mode.
3. **Hydration payloads**: an error object/loader state serialized into `<script>` even when a component does not render it.
4. **Streaming/SSE**: once sensitive fragments are sent, bytes cannot be recalled with a trailing 403 at the end of the stream.
5. **Caches/CDNs/proxies**: error pages containing private data or debug HTML cached and served to another actor.
6. **Redirect URLs**: queries like `error=missing_finance_role&owner=bob` or `returnTo` containing sensitive tokens/IDs.

### Server Rendering Must Authorize Before Sensitive Data

```html
<!-- WRONG: UI hides it, yet HTML response already carries the data. -->
<script id="page-state" type="application/json">
{"error":{"policy":"tenant_admin_or_owner","resourceOwner":"bob"}}
</script>
```

Never render raw exceptions, policy evaluation facts, or secrets in hidden inputs, inline JSON, HTML comments, data attributes, or debug pages. With SSR streaming, stream only **non-sensitive shells** prior to Permit; fragments containing data must pass service PEP, projection, and obligation checks before transmission.

### Headers/Caching in Their Proper Role

For user/session-dependent error responses, `Cache-Control: no-store` instructs compliant caches not to store responses; for private data generally, apply appropriate cache policies, yet **never treat a single header as the complete solution if a CDN/proxy is configured to ignore it**. `Vary: Cookie` does not automatically guarantee user/tenant isolation, and one user's 404 must never be shared-cached so another user sees stale results or infers permissions.

### XSS and Log/Error Encoding

Even with stack traces stripped, an error message remains dangerous if it renders raw user input:

```html
<!-- WRONG: unescaped string concatenation into HTML. -->
<div>Report not found: USER_SUPPLIED_NAME</div>
```

When displaying input, encode/escape it for the context and avoid placing unnecessary values in errors. **HTML encoding does not replace authorization**; an unauthorized owner string, even escaped, remains unauthorized disclosure.

## 18. Errors in Background Jobs, Queues, DLQs, and Webhooks

Asynchronous tasks rarely return errors immediately over HTTP. An export worker might fail because `report:export` was revoked, the target file is outside the tenant, or the PDP timed out. If the job status API returns raw exceptions, any user knowing the job ID reads policy internals:

```json
{
  "jobId": "J-88",
  "status": "failed",
  "lastError": "PolicyDeniedError: export_admin_override for tenant beta",
  "stack": "at ExportAclPip.loadOwner (/srv/export/acl.ts:191)"
}
```

A safer public contract:

```json
{
  "jobId": "J-88",
  "status": "rejected",
  "code": "ACTION_NOT_AVAILABLE",
  "message": "Unable to fulfill this request.",
  "requestId": "jobtrace-117"
}
```

**`GET /jobs/J-88` itself must be object-authorized**: job owner, tenant, grants, and status-read action. Do not merely mask error text while allowing anyone to read job status, file paths, or dataset metadata.

### Dead-Letter Queues Are Not Free-for-All Diagnostics Zones

DLQs may hold original payloads, exceptions, retry headers, actor/tenant contexts, and secrets. Restrict view/replay permissions, TTLs, encryption, and payload minimization. When diagnostics are needed, record **error codes and request IDs** instead of full exception chains; when raw payloads are stored for incident recovery, apply data classification and privileged access rather than exposing them freely on dashboards.

### Retries Cannot Turn Indeterminate into Permit

If a worker encounters a PDP timeout, it can set `status=retryable_error` with backoff and a deadline, yet **must never execute side effects and then audit a failed permission check**. Job retries must re-evaluate permissions under the current-authority contract or scoped grants. Never change error mapping so `POLICY_UNAVAILABLE` becomes `200 OK` merely to reduce error rates.

### External Webhooks/Callbacks

Partners usually only need to know whether a payload was accepted, failed schema validation, or is temporarily unprocessable. Never return internal policy rules, service hostnames, database exceptions, or account numbers in webhook responses. Authenticate callback sources and bind provider references to the exact resource; **never use an error formatter in place of webhook verification steps**.

## 19. APM, Tracing, and Crash Reporting Can Be a Second Leak Channel

An application may return safe JSON while instrumentation captures:

```text
exception.type: AuthorizationError
exception.message: denied report R99 owned by user:bob in tenant:alpha
exception.stacktrace: at canReadSecretFinance(...)
http.request.header.authorization: Bearer eyJ...
db.statement: SELECT * FROM payroll WHERE owner_id = 'user:bob'
```

When telemetry is exported to external tools, vendors, support teams, or shared workspaces, that is a **data transfer** requiring policy governance. Never capture detailed stacks for every Deny by default.

### Minimum Standards for Telemetry

| Signal Type | Should Contain | Should Not Automatically Contain |
|---|---|---|
| HTTP metrics | Status category, endpoint template, latency, service name | Full paths with sensitive IDs, tokens/query strings |
| Authorization metrics | Aggregate effects, action category, policy revision, timeout counts | Any subject/resource ID in metric labels |
| Distributed tracing | Trace/span ID, service, approved operation name, sanitized error code | Raw PIP/ACL, stacks, headers, DB values |
| Error tracking | Classified exception type, fingerprint, impacted component | Raw `error.cause`, session cookies, JSON bodies |
| Security audits | Controlled actor, action, resource, tenant, effect, outcome | Raw tokens, full policy trees, or account numbers |

**Cardinality** is also a risk: placing resource IDs or emails into metric labels incurs huge costs and exposes resource lists to anyone with monitoring access. Use aggregate metrics and investigate via request IDs in an access-restricted audit store.

### Redaction Must Happen Before Data Export

Masking data **only in the dashboard UI** is insufficient if the agent already sent raw payloads to the vendor. Filter/redact at the SDK/agent/collector, sample appropriately, disable capturing sensitive payloads/headers, and test **end-to-end from source to sink**. Never assume `sanitizeException` in your logger automatically applies to your APM exporter.

### When Are Internal Stack Traces Acceptable?

For unexpected code bugs, stack traces may be needed for debugging. When so, ensure:

1. Do not embed actor/tenant/secret data in `Error.message`.
2. Scrub request parameters, SQL values, and tokens before storage.
3. Restrict storage locations, retention periods, read permissions, and access auditing.
4. Separate policy-sensitive stacks/source maps from broadly accessible dashboards.
5. Re-test redaction policies after upgrading SDKs, frameworks, or vendors.

For **valid Denies**, a structured decision event is typically far more useful than logging stack traces thousands of times. Instrument detailed crash diagnostics only within authorized bounds.

## 20. Debug Mode and Policy Evaluation Traces Are Privileged Functions

Policy engines may offer very helpful explain/trace modes:

```json
{
  "effect": "Deny",
  "evaluations": [
    "actor.userId != resource.ownerId",
    "actor.roles missing tenant_supervisor",
    "resource.classification = restricted"
  ],
  "input": {
    "ownerId": "user:bob",
    "tenantId": "alpha"
  }
}
```

This is **diagnostic data**, not a normal response for denied users. If a flag like `?explain=true`, `X-Debug-Policy: 1`, or `NODE_ENV=development` causes a public endpoint to return the object above, an attacker can actively flip the switch to harvest facts.

### Secure Policy Debugging Architecture

- **Separate API**: policy-explain endpoints serve operators holding dedicated permissions (e.g., `authorization:debug`), never regular business endpoints.
- **Strong authentication and scoped limits**: operators may debug only tenants/resources within their granted scope; prevent viewing other tenants' data.
- **Minimize detail**: provide reason codes/trace steps with masked identifiers, or analyze offline using synthetic data/controlled snapshots.
- **Never log secrets or raw PIP outputs** in explain responses merely because the debugger holds a high role.
- **Audit every debug call**: real actor, purpose/ticket, tenant, resource/action, timestamp, policy version, and data provided.
- **Rate limits/TTLs and disable public paths**: never allow clients to toggle debug features; support accounts do not automatically get access to every policy.

### Handling a Valid Support Request

A user reports "why can't I view this report?" Support staff can use the request ID to look up **authorized audits** and reply at the permitted level: "Your account has not yet been granted permission to view this report." There is no need to disclose **who the owner is, which role could bypass it, policy structure, or record contents**. If permissions need to be requested, provide a separate access-request workflow rather than injecting rule expressions into error responses.

## 21. Interaction Between Errors and Policies in Microservices

A request may traverse:

```text
Browser → API Gateway → Report API → Document Service
                                   ↘ PDP / ACL PIP
```

The gateway might return 401 for a bad token; Report API might Deny `report:read`; Document Service might detect a tenant mismatch; the PDP might time out. Standardize **internal vs. public error semantics**, never stuffing a downstream service's raw exception into `upstreamError` returned to the browser.

### Cross-Service Error Translation Table

| Upstream Error | What Downstream/Adapter Must Understand | Public Outcome |
|---|---|---|
| `PERMISSION_DENIED` with internal reason | Action/resource not permitted | Safe Deny/404/403 per policy |
| `UNAUTHENTICATED` | Invalid credentials | 401 or appropriate authn flow |
| `POLICY_TIMEOUT` | No reliable decision available | 503/Indeterminate, no side effects invoked |
| `RESOURCE_NOT_FOUND` | Resource not resolved in scope | Generic 404 |
| `DB_VERSION_CONFLICT` | Resource changed before commit | 409/412 after verifying no metadata leak |
| `DOWNSTREAM_UNAVAILABLE` | Technical dependency failure | Generic 5xx, correlation logged |
| `STEP_UP_REQUIRED` | Higher assurance needed | Defined step-up flow, re-evaluate afterward |

**Catching exceptions at the gateway must never turn them into `200 OK`** to "preserve UX" when the service lacks Permit. Similarly, a REST adapter must never return `res.json({success:false, details:error.stack})` with status 200 just because clients expect an envelope.

### A Downstream Permission Denial Must Never Be "Fixed" with Stronger Credentials

If Document Service denies Alice, Report API must never retry using a `system_admin` account and return the data, unless there is an **independently scoped/policied/approved system-initiated action**. Retrying with elevated credentials upon a "permission error" is a **confused deputy** flaw and violates least privilege.

### PIP/PDP Unavailable: Distinguish Causes in Audits

Do not lump:

```text
Deny: object_acl_not_granted
Indeterminate: acl_pip_timeout
Indeterminate: policy_bundle_invalid
Indeterminate: tenant_context_missing
```

into a single "user lacks permission" event. Public responses may equally withhold details; internally, however, you must know **permission denial** vs. **policy infrastructure outage** to remediate properly without relaxing permissions to silence 403s.

## 22. Auditing, Monitoring, and Incident Response for Policy Leaks

A system should monitor:

| Signal | Meaning |
|---|---|
| Abnormal spike in `Deny` across many resource IDs | Potential probing/BOLA enumeration |
| Spike in `Indeterminate`/PDP timeouts | Policy dependency experiencing an outage |
| Responses containing `stack`, `at ... (file.ts:line)`, `Traceback` | Debug serializer may be enabled |
| Responses containing `policyExpression`/`ownerId` on Deny | Rules/metadata may be leaking |
| GraphQL `extensions.exception.stacktrace` appearing in production | Error formatter/masking missed |
| Worker status showing raw exceptions | Job status API leaking logs/stacks |
| APM exports containing bearer tokens/PII | Observability redaction misconfigured |
| 401/403/404/503 responses shared-cached across tenants | Cache partitioning/policy misconfigured |
| An RPC path returning more detailed Deny reasons than REST | Inconsistent contracts across service boundaries |

### When an Actual Leak Is Detected

1. **Close the leak channel**: fix mappers/serializers, disable debug routes, prevent raw exceptions from reaching users; never disable authorization.
2. **Assess scope**: identify affected APIs, tenants, data types (policy only, metadata, PII, tokens), timeframe, and who could access it.
3. **Preserve evidence under control**: keep logs and request IDs in secure sinks without pasting full secrets into general tickets/chats.
4. **Revoke credentials if needed**: if tokens/passwords/API keys leaked, rotate/revoke them and sessions per procedure; if only rule names leaked, assess risk separately.
5. **Check parallel paths**: GraphQL, gRPC, SSR, job statuses, APM, CDNs, error trackers, logs, and DLQs may still hold data.
6. **Remediate and verify**: check responses, caches, SDK sanitization, source maps, debug flags, and regression tests including unauthorized users.
7. **Review underlying permissions**: if a stack trace revealed an admin bypass, verify the policy/PEP cannot be exploited via another path; hiding the rule is not enough.

An error response exposing only a filename differs in risk from one exposing access tokens or health data. Classify severity and legal/notification obligations according to organizational policy and applicable regulations; never assume every stack trace is the same incident tier.

### An Applicable Prevention Lifecycle

**Design:** typed errors, public allowlists, threat models.

**Implementation:** service PEPs, global error boundaries, logger/telemetry filtering.

**Testing:** API/GraphQL/RPC, deny/indeterminate, serializers, staging response/log scanning.

**Operations:** monitors, access-controlled audits, retention, alerts, and incident response.

Repeat this lifecycle whenever adding endpoints, policies, resolvers, workers, serializers, or observability libraries; **it is never a one-time setup**.

## 23. Test Matrix: Denying Correctly Without Leaking Policy Through Errors

Fixture:

- Tenant `alpha` has `R42` (owner Alice, internal, Alice has `report:read`) and `R99` (owner Bob, restricted, Alice **has no ACL**). Tenant `beta` has `B17`. Alice has no read access to tenant beta.
- `Report API` uses `ReportReadService`/PDP; gateway authenticates tokens, while the service checks permissions by action/object/tenant.
- Includes REST, GraphQL, gRPC, SSR, queue export worker, job status API, reverse proxy/CDN, logs, and tracing.
- Public contract consists solely of permitted status, error code/type/title/detail/request ID; internal diagnostic reasons are stored in audits under access control.

| ID | Scenario | Result to Prove |
|---|---|---|
| E01 | Alice reads R42 with valid permission | Returns correct DTO; no error; no out-of-scope fields leaked |
| E02 | Alice reads Bob's R99 in same tenant | Safe Deny/404, no Bob/ACL/policy/stack leaked |
| E03 | Alice reads B17 in tenant beta | Does not confirm tenant beta resource/owner via error |
| E04 | Alice requests nonexistent report ID | Public response matches existence-concealment policy |
| E05 | Resource outside ACL and absent resource differ in message | Regression test catches oracle if contract requires uniformity |
| E06 | Unauthenticated actor calls protected API | Safe 401/challenge, no session/token dump |
| E07 | Token with invalid issuer/signature/audience | Authentication denies, no secret/verification stack exposed |
| E08 | Expired token | No token value or full claims returned in message |
| E09 | Valid role yet missing object ACL | BOLA denied at service, not just gateway |
| E10 | Actor with `report:read` calls `report:export` | BFLA denied, error does not disclose admin rules |
| E11 | PIP owner lookup times out | Indeterminate/503, **no** fallback Permit |
| E12 | PDP returns malformed decision/missing attributes | Fail closed, generic public 5xx, internal audit reason |
| E13 | PDP policy bundle fails to load | No policy file path or rule source code returned |
| E14 | Exception message contains `tenant_admin_or_owner` | API response does not contain that string |
| E15 | Exception stack contains source file and line numbers | API response contains no `stack`, filepath, or line |
| E16 | Exception `cause` contains SQL and database hostname | Cause/connection string not serialized |
| E17 | Custom error class has enumerable `policyDecision` | Serializer does not emit raw error/object |
| E18 | Error has nested `errors` array with multiple causes | Public response/telemetry do not leak nested causes |
| E19 | Developer writes `res.json({error: err})` in a secondary route | Test detects/blocks deploying unsafe serializer |
| E20 | Framework dev overlay enabled in public production | No source snippets/stacks displayed |
| E21 | Query `?debug=true`/header `X-Debug-Policy` | Does not enable policy explain for regular callers |
| E22 | Debug endpoint `/internal/policy/explain` called by user | Separate authz denies and returns no evaluation trace |
| E23 | Operator debugs out-of-scope tenant | Cannot inspect another tenant's PIP/policy facts |
| E24 | Request ID contains newlines or forged JSON from client header | Server generates/validates ID, no log injection |
| E25 | Error detail built from `req.body.role` | Never echoes client-controlled metadata as policy proof |
| E26 | Public HTTP `ACCESS_DENIED` includes `requiredRoles` | Schema allowlist test rejects this field |
| E27 | Error mapped to 404 yet `X-Owner-Id` leaks owner | Header allowlist must also be safe |
| E28 | Redirect URL contains owner/role/token in query | No secrets leaked in Location/referrer |
| E29 | 401 returns `WWW-Authenticate` with token/debug internals | Header adheres to authn contract, no secrets |
| E30 | PDP timeout caught and returns `true` | Test blocks fail-open; zero side effects |
| E31 | PIP timeout while cached Permit is expired | Stale cache not used to grant access |
| E32 | Client attempts to forge `Error.kind=Permit` | Kind comes only from trusted server mapping; cannot alter business decision |
| E33 | GraphQL resolver reads R99, formatter receives raw PolicyDenied | Generic `errors[].message`; no `extensions.exception.stacktrace` |
| E34 | GraphQL partial data has unauthorized `financeEstimateMinor` | Field omitted/null in data even when error is masked |
| E35 | GraphQL nested resolver reads attachment from different report | BOLA/relationship check and error masking both work |
| E36 | GraphQL batch data loader retains previous user's cache | No tenant/actor mixing or leaks through error/data |
| E37 | gRPC `PERMISSION_DENIED` from Document Service | Public metadata/status free of raw owner/policy |
| E38 | gRPC returns `grpc-status-details-bin` with internal exception | Serializer/interceptor strips sensitive data |
| E39 | Internal service mTLS valid but missing user grant | Business authorization still safely Denies |
| E40 | SSR HTML contains `<script>` with `error.stack`/owner | No unauthorized payload in HTML source |
| E41 | Framework template error renders raw `Error.message` | HTML error page uses generic message, safely encoded |
| E42 | Streaming sends sensitive fragment before Permit then errors | Design/test fails: no protected bytes before authorization |
| E43 | SSE/WS error event carries raw policy trace | Finite protocol error codes, no internals |
| E44 | CDN caches Alice's private 403/404 and serves to Bob | Appropriate no-store/partitioning, no message/data leak |
| E45 | Proxy generates 500 HTML printing upstream host/path | Proxy error pages reviewed, no internals leaked |
| E46 | Export worker Denied, job status returns `lastError.stack` | Job status contains only public code/message and object authz |
| E47 | User knows Bob's job ID, reads failed job status | Cannot see Bob's job, owner, dataset, or policy reason |
| E48 | Queue/DLQ stores exception containing access token | Data minimization, restricted roles, and pre-sink redaction |
| E49 | Admin replays Denied job with service admin token | Replay still checks action/resource/grant, no bypass |
| E50 | Webhook receives bad payload, system returns raw SQL error | External response follows safe contract only |
| E51 | APM auto-captures `exception.stacktrace` on every Deny | Configured to drop sensitive data/unnecessary deny traces |
| E52 | Tracing exporter records Authorization header/cookie | No raw credentials exported; sink scan confirms |
| E53 | Metrics labels include user email/report ID/policy input | Cardinality/privacy test blocks this |
| E54 | Audit logs raw PDP input containing clearance/PII | Protected log schema allowlist and appropriate permissions |
| E55 | Logger writes `req.query` containing newlines/control chars | Structured logging and input validation prevent injection |
| E56 | Mandatory audit fails before returning sensitive data | Follows fail-closed policy, reveals no data |
| E57 | Conditional DB update returns 0 after Permit | Returns safe conflict/denial, never claims committed |
| E58 | Mutation committed yet HTTP response times out | Uses idempotency/reconciliation, no blind retries |
| E59 | New policy's public code not yet mapped | Falls back to generic code, never serializes diagnosticCode |
| E60 | Downstream permission failure retried by Report API with elevated creds | Test forbids self-elevating service credentials |
| E61 | Error response contains raw stack on legacy API version route | Same boundary/contract enforced on route aliases |
| E62 | CDN/proxy/error pages tested in production-like staging | Verified in real deployment, not unit tests alone |
| E63 | Direct RPC bypassing gateway returns object facts in deny reason | Service PEP and safe gRPC boundary |
| E64 | New report missing owner/tenant attributes | Indeterminate/deny effect, no fallback to public metadata |
| E65 | Support agent authorized for alpha audits probes beta | Audit resource has its own tenant-scoped RBAC/ABAC |
| E66 | Feature flag enables `verboseAuthzError=true` for regular users | Debug not exposed; config/review tests catch it |
| E67 | 500 error includes `Error.message` with DB password | Public response leaks nothing; rotate credential if exposed |
| E68 | Denial occurs on late provider callback | Never return raw exceptions as webhook response; keep audit |
| E69 | Field-level error on `financeEstimate` when parent report is Permitted | No field value or policy expression leaked in `errors[]` |
| E70 | Same user queries many IDs to enumerate resources | Deny + response contract + appropriate probing rate/audit |

### What Every Test Must Assert

**Do not assert only HTTP codes.** On Deny, verify **body, headers, redirect URLs, cached results, HTML source, GraphQL `data/errors`, gRPC metadata, and log/trace sinks** along that path. On mutations, confirm **DB/outbox/jobs/files experienced no unauthorized changes**. On `Indeterminate`, prove no side effects occurred and operational evidence was properly classified.

Test **valid Permit** (e.g., E01) alongside **Deny**: an app that always returns 404 proves nothing about correct business authorization. When testing BOLA, include one permitted resource and one forbidden resource **within the same tenant**, not merely cross-tenant cases.

### Patterns Useful for Response Scanning

A test can check for indicators such as:

```text
stack, stacktrace, traceback, originalError, exception, cause,
PolicyDeniedError, policyExpression, policyInput,
ownerId, requiredRole, tenantAdmin, databasePassword,
Authorization: Bearer, /src/authz/, .ts:line, .java:line
```

**These are only suggestive inspection keywords.** Do not treat them as the primary control or forbid the word `stack` in legitimate content. The root defense is a **public error schema allowlist**, field/action authorization, and concrete contract testing.

## 24. TypeScript Unit Tests: Public Errors Contain No Internal Data

The tests below use `PolicyDecision`, `ReportReadService`, and `publicProblem` from Sections 10–13 in Jest/Vitest syntax. They verify pure policy and serialization logic, yet **do not replace HTTP/GraphQL/telemetry integration tests**.

### 24.1. Fixtures for User, Tenant, and Reports

```ts
const ctx: VerifiedActor = {
  subjectId: "user:alice",
  tenantId: "alpha",
  sessionValid: true,
  requestId: "req-test-42",
};

const alice: SubjectFacts = {
  id: "user:alice",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["report:read"],
  },
  clearance: "internal",
};

const r42: ReportFacts = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "user:alice",
  readableBy: [],
  title: "Internal Public Report",
  classification: "internal",
};

const r99: ReportFacts = {
  id: "R99",
  tenantId: "alpha",
  ownerId: "user:bob",
  readableBy: [],
  title: "Confidential Financial Plan",
  classification: "restricted",
};
```

### 24.2. Correct Policy Before Testing Error Serialization

```ts
// Valid read of R42.
expect(decideReportRead(ctx, alice, r42).effect).toBe("Permit");

// Object in same tenant, but not in ACL.
expect(decideReportRead(ctx, alice, r99).effect).toBe("Deny");

// Object in tenant beta cannot accidentally inherit alpha role.
expect(decideReportRead(
  ctx, alice, { ...r42, tenantId: "beta" },
).effect).toBe("Deny");

// Action read permission does not unlock restricted resources.
expect(decideReportRead(
  ctx, alice,
  { ...r42, classification: "restricted" },
).effect).toBe("Deny");

// Without permission, never Permit automatically.
expect(decideReportRead(
  ctx,
  { ...alice, permissionsByTenant: { alpha: [] } },
  r42,
).effect).toBe("Deny");

// Missing entitlement source is Indeterminate, no fallback.
expect(decideReportRead(
  ctx, { ...alice, permissionsByTenant: {} }, r42,
).effect).toBe("Indeterminate");

// Invalid classification schema must not default to "internal".
expect(decideReportRead(
  ctx, alice,
  { ...r42, classification: "unknown" as "internal" },
).effect).toBe("Indeterminate");
```

### 24.3. Testing Public Mapper Does Not Serialize Reason, Owner, or Stack

```ts
const safe = publicProblem(
  "RESOURCE_NOT_FOUND_OR_DENIED",
  "req-test-42",
);

expect(safe).toEqual({
  type: "https://api.example.test/problems/not-found",
  title: "Not found",
  status: 404,
  detail: "Resource not found.",
  requestId: "req-test-42",
});

expect(Object.keys(safe).sort()).toEqual([
  "detail", "requestId", "status", "title", "type",
].sort());

const body = JSON.stringify(safe);
const forbidden = [
  "PolicyDeniedError",
  "tenant_admin_or_owner",
  "user:bob",
  "Confidential Financial Plan",
  "authorizationContext",
  "policyDecision",
  "stacktrace",
  "originalError",
  "/srv/app/policies",
  "databasePassword",
];
for (const secret of forbidden)
  expect(body).not.toContain(secret);

const unavailable = publicProblem(
  "POLICY_UNAVAILABLE", "req-test-43",
);
expect(unavailable.status).toBe(503);
expect(unavailable.detail).toBe(
  "Unable to process request right now.",
);
expect(JSON.stringify(unavailable)).not.toContain("PIP_TIMEOUT");
```

Notice: the test code above **does not pass a raw exception into the mapper**. That is the design: the mapper **accepts only a finite kind**, leaving no official API path to emit `error.stack` or `decision.reasonCode` in responses. Integration tests must ensure route handlers/frameworks do not introduce an alternate serialization path.

### 24.4. Service Denies While Still Auditing Within Scope

```ts
const auditEvents: Array<{
  requestId: string;
  subjectId: string;
  tenantId: string;
  resourceType: "report";
  resourceId: string;
  action: "report:read";
  effect: "Permit" | "Deny" | "Indeterminate";
  diagnosticCode: string;
  outcome: "no_data" | "authorized_data";
}> = [];

const testPip: SubjectPip = {
  loadCurrent: async id => id === "user:alice" ? alice : null,
};

const testReports: ReportRepository = {
  findWithinTenant: async (id, tenantId) =>
    tenantId !== "alpha" ? null :
    id === "R42" ? r42 : id === "R99" ? r99 : null,
};

const testAudit: PolicyAudit = {
  record: async event => { auditEvents.push(event); },
};

const service = new ReportReadService(
  testPip, testReports, testAudit,
);

const denied = await service.getDetail(ctx, "R99");
expect(denied.ok).toBe(false);
if (!denied.ok) {
  expect(denied.failure.kind)
    .toBe("RESOURCE_NOT_FOUND_OR_DENIED");
  expect(denied.failure.diagnosticCode)
    .toBe("CLASSIFICATION_DENY");
  const publicJson = JSON.stringify(
    publicProblem(denied.failure.kind, ctx.requestId),
  );
  expect(publicJson).not.toContain("CLASSIFICATION_DENY");
  expect(publicJson).not.toContain("user:bob");
}

expect(auditEvents).toHaveLength(1);
expect(auditEvents[0].effect).toBe("Deny");
expect(auditEvents[0].resourceId).toBe("R99");

const permitted = await service.getDetail(ctx, "R42");
expect(permitted).toEqual({
  ok: true,
  value: { id: "R42", title: "Internal Public Report" },
});
expect(auditEvents[1].effect).toBe("Permit");
```

**Note:** Because R99 is defined as `restricted` and Alice holds only `internal`, this example is Denied at **classification before ACL**; the diagnostic code is `CLASSIFICATION_DENY`. In a system requiring existence concealment, the client still sees only a public 404. To test ACL in isolation, set R99 to `classification=internal` while excluding Alice from owner/reader ACL. **Do not conclude missing ACL coverage from a fixture that already fails on classification.**

### 24.5. Unit Test for Dependency Failure

```ts
const unavailablePip: SubjectPip = {
  loadCurrent: async () => {
    throw new Error(
      "PIP_TIMEOUT in policy confidential_reports_reader"
    );
  },
};
const unavailableService = new ReportReadService(
  unavailablePip, testReports, testAudit,
);
const result = await unavailableService.getDetail(ctx, "R42");
expect(result.ok).toBe(false);
if (!result.ok) {
  expect(result.failure.kind).toBe("POLICY_UNAVAILABLE");
  const publicBody = JSON.stringify(
    publicProblem(result.failure.kind, ctx.requestId),
  );
  expect(publicBody).not.toContain("PIP_TIMEOUT");
  expect(publicBody).not.toContain("confidential_reports_reader");
}
```

In production, beyond the public response, emit **scrubbed internal alerts/traces** to detect `PIP_TIMEOUT`; never suppress all operational telemetry just to avoid returning exceptions to users. When auditing is mandatory, also test `audit.record` throwing: R42 must not be returned to the client, and no side effects may occur before the audit invariant passes.

### 24.6. Integration Tests Beyond Unit Scope

```text
Given:
  Alice is authenticated, has report:read in alpha.
  R42 is Alice's valid report.
  R99 belongs to Bob in alpha; Alice lacks object permission.

When:
  Alice calls GET /reports/R99 via REST, GraphQL, and gRPC.
  Trigger an exception whose message contains owner/policy/stack.

Then:
  Every path Denies per object policy.
  Bodies, headers, GraphQL extensions, gRPC details contain no raw stack,
  rules, unauthorized tenant/owner metadata, or tokens.
  Audits contain actor/tenant/action/resource/effect with restricted access.
  No unauthorized report/field/file is serialized, cached, or streamed.
  GET /reports/R42 still returns the valid DTO.
```

Another test must run **in a production-like staging deployment** with real APM/collectors/proxies enabled, intentionally throwing an `Error` containing a fake secret `TEST_SECRET_NEVER_EXPORT_123` (never use a real secret), and then inspecting **HTTP responses, traces, logs, job statuses, and telemetry sinks** against policy. This catches new exporters/serializers silently capturing data missed by unit tests. Never inject real production tokens or real PII to test redaction.

## 25. Case Study Exercise: Denial Succeeds Yet Policy Leaks Across Three Channels

A SaaS platform has two tenants `north` and `south`. User **Mai** holds role `report_viewer` in north and has no membership in south. Reports:

| Report | Tenant | Owner | Mai's Permission |
|---|---|---|---|
| `N-101` | north | Mai | Read permitted |
| `N-102` | north | Binh | No read ACL |
| `N-103` | north | Mai | Insufficient restricted clearance |
| `S-201` | south | Nam | No membership and no ACL |

API Gateway has authenticated Mai. Report Service and Export Worker call the PDP to check role, ACL, tenant, and classification. However, the development team just added this handler:

```ts
// INTENTIONALLY FLAWED CODE: identify bugs and redesign.
app.get("/api/reports/:id", async (req, res) => {
  try {
    const report = await reports.findById(req.params.id);
    await policyClient.require(
      req.user, "report:read", report,
    );
    res.json(report); // returns raw DB entity
  } catch (err: any) {
    res.status(err.status || 500).json({
      error: err.name,
      message: err.message,
      stack: err.stack,
      policy: err.decision?.trace,
      ownerId: err.resource?.ownerId,
    });
    logger.error({ err, req }, "report access failed");
  }
});
```

The PDP returns Deny for `N-102` with exception message:

```text
PermissionDenied:
policy report_owner_or_tenant_supervisor denied report N-102
tenant=north, owner=user:binh, classification=internal
```

A GraphQL resolver also returns `error.originalError` in `extensions.exception`. Export Worker has job `J-91` failing due to missing role, and `GET /exports/jobs/J-91` returns `lastException` containing the worker stack trace. Finally, the system uses an APM that automatically captures every `error.message` and Authorization header.

### Analysis and Redesign Requirements

1. **Error classification:** Among the four reports, which may return data to Mai, and which should return Deny/404 or another error? Why do `N-102` and `N-103` represent two distinct policy denial reasons yet can share the same public response?
2. **Identify leaks:** List at least **eight types of information** the HTTP handler may leak in responses or logs.
3. **Fix object authorization:** Why is `findById` insufficient in a multi-tenant system? Specify the `findWithinTenant` query/contract and object ACL/field policy.
4. **Fix error mapping:** Design public Problem Details with status/code/detail/requestId taking zero fields from raw `err`.
5. **Preserve authorized diagnostics:** Design a structured audit event for Deny containing actor/tenant/action/resource, effect, reasonCode, and policy version, without raw report data.
6. **403 vs. 404:** When should existence of `N-102` be concealed? If 404 is used, what other channels might still leak existence?
7. **PDP timeout:** If the PIP fails to return Mai's membership, what must the service do? Why must you never catch and return Permit or return `role required: supervisor`?
8. **GraphQL:** Write a public error contract without `originalError`/`stacktrace`, and explain how to protect nested fields when the parent report is Permitted.
9. **Export jobs:** Should a user who merely knows `J-91` be allowed to view job status? Which action/object/tenant policy is needed? What should replace `lastException`?
10. **APM:** Design filters and end-to-end tests so access tokens, cookies, exception stacks, and report metadata never reach external telemetry sinks.
11. **Debug feature:** If support staff want to know the Deny reason, should `?debug=true` be enabled for Mai? Propose an authorized/audited debugging workflow.
12. **Testing:** Propose at least 15 tests covering valid Permit, same-tenant BOLA, cross-tenant, PIP timeout, nested exception causes, GraphQL extensions, job status, APM header redaction, 404 caching, and SSR stacks.
13. **Incident response:** Suppose a raw API key appeared in an exception sent to APM; how should you investigate, revoke, and mitigate?
14. **Distinguishing Deny and crash:** Why should policy `403/404` not be recorded as `500 unhandled_exception`? Which metrics/alerts should stay separate?

### Reference Solution Guide

**N-101** can be Permitted if the user/session remains valid and returned data passes field-level projection. **N-102** is Denied by object ACL, **N-103** by classification/clearance, and **S-201** by tenant membership and object boundary. None should return raw `report` merely because the gateway authenticated the caller.

The handler should invoke use case `ReportReadService.getDetail(ctx, id)` once a trusted actor context exists; the service resolves the right tenant, checks policy, and returns an **allowlisted DTO**. On Deny, the adapter returns a generic contract error without building responses from exceptions. Internal audits record normalized reasons and resource identities under access control; policy debugging is restricted to authorized operators with separate scoping and logging.

The GraphQL formatter must emit only safe `extensions.code`/`requestId` and keep `data` free of forbidden fields. Job status is an independent resource requiring `export:status_read` by owner/tenant, never returning raw worker stacks. APM must strip raw headers, payloads, and policy details **prior to export**, not just hide them in the UI.

On **PDP timeout**, the effect is Indeterminate/fail-closed; the API can return a generic 503 and audit the outage rather than using an expired cached Permit just because the actor once held a role. If an API key leaked into telemetry, assess exposure scope, rotate/revoke the credential if feasible, scrub logs/sinks, and verify the fix. Leaks cannot be fixed merely by setting `err.stack` to an empty string if `err.message`, `cause`, and loggers/exporters still retain the data.

## 26. Implementation and Takeaway Checklist

Before releasing or changing error handling for an authorized system:

1. **Deny-by-default at the service:** without a trusted Permit, return no protected data and execute no side effects.
2. **Separate authentication, Deny, Indeterminate, and step-up:** each state gets its own error kind/outcome; PIP outages never become "missing role" or Permit.
3. **Public responses use an allowlist:** type, title, status, detail, and requestId; never serialize raw Error/PDP objects.
4. **Never return stack traces or free-form exception messages:** `stack`, `cause`, `originalError`, `policyDecision`, source paths, and SQL belong only in controlled channels when genuinely needed.
5. **Never use internal reasons as public codes:** rule names, bypass roles, owners, tenants, ACLs, and clearances must not surface automatically in error responses.
6. **Choose 401/403/404/503/409 intentionally:** matching authentication, permissions, existence hiding, policy unavailability, and concurrency contracts.
7. **Never claim 404 eliminates all oracles:** inspect differences in body/headers/redirects/counts/caches/timing and probing rates per threat model.
8. **Request IDs are opaque and trusted:** server-generated/validated, never accepting arbitrary client headers as audit evidence.
9. **Every entry point has an error boundary:** REST, route aliases, GraphQL, gRPC, SSR, SSE/WS, webhooks, workers, and job status.
10. **GraphQL data is authorized too:** masking `errors[].extensions` does not replace object/field checks in resolvers and loaders.
11. **Never stream data prior to Permit:** an error boundary cannot recall HTML/JSON bytes already flushed.
12. **Scope error caches:** private responses use proper caching directives; never shared-cache 403/404/HTML containing user metadata.
13. **Job status is a resource:** readers must be authorized on the job/file, not merely know its ID.
14. **DLQ/replay requires separate authorization:** payloads/exceptions are restricted, and operators must not bypass business permissions.
15. **Loggers have schemas and classifications:** Deny/audit events are separate from unexpected errors, using trusted fields and never dumping raw `req/err`.
16. **Filter telemetry at the source:** prevent bearer tokens, cookies, PIP responses, raw policy traces, or exceptions with sensitive data from reaching APM/tracing.
17. **Bound metrics cardinality:** never attach emails, resource IDs, account numbers, or tenant secrets to dashboard labels.
18. **Debug/explain is a privileged feature:** dedicated authn/authorization, tenant scope, purpose, auditing, and redaction; never enabled via query/headers for ordinary users.
19. **Error logs are not audit logs:** audits protect integrity, access, and retention; logs serve scoped operations.
20. **Never skip obligations:** masking, row limits, assurance, and auditing must run even when the PDP returns Permit.
21. **Never retry with higher credentials:** downstream Deny is not a reason to use admin/service overrides.
22. **DB/PIP errors are never hidden by fallback allow:** fail closed and alert separately on Indeterminate/unavailable.
23. **Do not lose outcome tracking:** Permit decisions differ from committing/sending data; separately audit DB/job/file outcomes where required.
24. **Never log free-form input as trusted fields:** prevent log injection, enforce length limits, escape, and validate headers/request IDs.
25. **Test actual content:** bodies, headers, redirects, HTML source, GraphQL `data/errors`, gRPC details, caches, worker statuses, and telemetry.
26. **Test BOLA and tenant isolation:** at least one permitted object, one Denied object in the same tenant, and one object in another tenant.
27. **Test production-like environments:** framework error pages, proxies/CDNs, APM exporters, debug flags, and source-map/stack sanitization.
28. **Monitor leaks and incidents:** scan for stacks/policies/credentials in outputs and sinks; define alerts, credential rotation, and investigation workflows.
29. **Review when adding policies/fields/SDKs:** new error mappers, resolvers, custom exceptions, and observability agents can introduce new leak paths.
30. **Prioritize real permission checks:** hiding policies does not fix missing PEPs/PDPs or ACLs; both authorization and error handling must be sound.

### Three Questions Before Letting an Error Response Leave

1. **Is the caller authorized to know this information?** If not, owner/tenant/role/rule/debug details must not appear in error details.
2. **If the policy engine or a service fails, could any protected action/row/field accidentally be returned or committed?**
3. **Where else can error info appear outside the HTTP body—headers, GraphQL/gRPC, SSR, jobs, logs, traces, APM, or caches—and who is allowed to view each place?**

Until you can answer these, an error handler should not be considered safe merely because UI debug stacks were turned off.

**Remember:** **Properly denying authorization while leaking policy in the error response is still an information-disclosure vulnerability.** Let the **service PEP/PDP** decide which subject may perform **which action on which resource in which tenant/context**, while the **error boundary** outputs only reviewed public error codes and messages. Keep reason codes/diagnostics in protected audits or operational channels, and never pass raw `stack`, `message`, `cause`, or policy traces to clients, worker statuses, or unauthorized telemetry. Combining **fail closed, public schema allowlists, log/trace minimization, auditing, cache isolation, and multi-entry-point testing** keeps stack traces from becoming a policy-leak channel.
