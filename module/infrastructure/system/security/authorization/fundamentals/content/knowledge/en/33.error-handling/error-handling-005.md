# Central Error Handler in Authorization Systems

An API can reject a request in many places: token-authentication middleware, the resource-loading layer, RBAC/ABAC evaluators, business services, or external policy services. If each layer crafts its own error responses, the same situation can return different HTTP codes and messages; worse, one branch might inadvertently leak resource data or internal details. A **central error handler** provides a single point to translate errors into safe, consistent, and observable responses.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this technique supports authorization based on **subject – action – resource – context**. It accompanies authentication, RBAC/ABAC checks, object-level and tenant-level permissions, server-side enforcement, auditing, and access-vulnerability testing. **The error handler does not decide who has permission**: decisions must still be made at the operation's enforcement boundary (policy enforcement point) based on the appropriate policy. The handler is responsible for receiving errors, mapping codes, and preventing data leaks in responses.

## 1. Position in the Request Processing Flow

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate subject]
    B -->|Invalid| H[Central error handler]
    B -->|Valid| C[Load resource within tenant scope]
    C -->|Not found or not disclosable| H
    C -->|Found| D{Check policy permissions}
    D -->|Deny| E[Record denial decision]
    E --> H
    D -->|Allow| F[Execute business logic]
    F -->|Success| G[HTTP success response]
    F -->|Error raised| H
    H --> I[Map code, scrub info, attach requestId]
    I --> J[HTTP error response]
```

Each component has distinct responsibilities:

| Component | Primary Responsibility | Example |
| --- | --- | --- |
| Authentication | Verify identity or access session | Missing, expired, or invalid token → authentication error |
| Resource loader | Load the target object with tenant constraints | Query only documents belonging to the subject's tenant |
| Authorization / policy engine | Decide `allow` or `deny` for `subject + action + resource + context` | `viewer` role cannot delete documents |
| Audit / observability | Store information needed to trace decisions | `subjectId`, `action`, `resourceId`, `decision`, `policyVersion`, `requestId` |
| Central error handler | Normalize errors into safe HTTP codes and public messages | `ACCESS_DENIED` → HTTP 403, without exposing policy expressions |

The enforcement gate must sit **ahead of all side-effecting operations** such as mutating data, emitting events, generating reports, or invoking downstream services on the user's behalf. The handler can catch errors raised afterward, but it cannot undo side effects that already occurred due to missing permission checks.

## 2. Classifying Errors: Right HTTP Code, Right Information Level

| Scenario | HTTP | Suggested Application Code | Interpretation |
| --- | --- | --- | --- |
| Malformed request, invalid parameters | `400 Bad Request` | `INVALID_REQUEST` | Client needs to fix submitted data; do not expose internal content |
| Not logged in, expired/invalid token | `401 Unauthorized` | `UNAUTHENTICATED` | No authenticated identity to proceed; for Bearer APIs, return appropriate `WWW-Authenticate` |
| Authenticated, lacks permission for action | `403 Forbidden` | `ACCESS_DENIED` | Subject is not permitted to perform the action on this resource |
| Resource not found or intentionally concealing existence | `404 Not Found` | `NOT_FOUND` | Do not confirm whether a resource outside the subject's visibility exists |
| Valid business state conflict | `409 Conflict` | `CONFLICT` | E.g., resource version changed; do not use in place of authorization errors |
| Request limit exceeded | `429 Too Many Requests` | `RATE_LIMITED` | Return appropriate rate-limit policy, optionally with `Retry-After` |
| Programming bug or unclassified dependency error | `500 Internal Server Error` | `INTERNAL_ERROR` | Never return stack traces, SQL, tokens, or internal paths to clients |
| Dependent service temporarily unavailable | `503 Service Unavailable` | `SERVICE_UNAVAILABLE` | May be used when the policy decision service is disrupted; must deny execution while permissions are indeterminate |

**Distinguishing 401 and 403:** 401 is for authentication issues; 403 is for requests with a valid identity that are not permitted. Do not return `401` for every role-check failure, or clients may mistakenly think they only need to log in again.

**Distinguishing 403 and 404:** suppose document `doc-900` belongs to tenant B, while the user belongs to tenant A. If the API returns `403` only when the ID exists and `404` when it does not, an attacker can enumerate IDs in other tenants. A straightforward approach is querying with `id = ? AND tenant_id = ?`; if nothing is found within the tenant scope, return `404` just as for a nonexistent document. For documents in the same tenant blocked by role, `403` may be returned; if policy requires concealing existence as well, return `404` consistently. Apply this rule uniformly across read, update, delete, search, and export endpoints.

**Policy engine errors:** timeouts or inability to fetch policies represent an *indeterminate authorization* state, never `allow`. Never convert exceptions or `undefined` states into default access. You can return `503` when a transient dependency failure is identified, or `500` if unclassified; in either case, the protected operation must halt.

## 3. Designing an API Error Contract

A stable response contract helps the frontend render appropriate messages and helps operations investigate incidents. Example HTTP `403` response:

```json
{
  "error": {
    "code": "ACCESS_DENIED",
    "message": "You do not have permission to perform this action.",
    "requestId": "f3ee7af4-67eb-4f0a-a389-dc1ce557609a"
  }
}
```

- `code` is a machine-readable value chosen from an allowed set; never pull raw error messages directly from libraries or databases.
- `message` is controlled public text that can be localized; never include missing roles, ABAC expressions, other tenants' IDs, token details, SQL, or stack traces.
- `requestId` enables correlation with server-side logs and audits. The server generates it or trusts values only from controlled internal proxies; never blindly use a client-sent header as a log correlation key.
- Maintain the same error structure across routes. Never return `status: 200` for a rejected request merely because the body has `success: false`.

If additional fields are needed to help fix validation errors, expose only filtered information such as valid field names; never return secrets or authorization policy details.

## 4. TypeScript Example with Express 5

This example illustrates a document-reading API authorized by subject, action, resource, and tenant. The ports `authenticate`, `findDocumentInTenant`, `decide`, and `auditDenied` are injected from the business layer; in production, implement them using your identity system, repository, policy engine, and audit store. **Express 5** automatically forwards errors thrown in `async` routes to error middleware; with Express 4, wrap async routes to call `next(error)`.

```ts
import express, {
  type Express, type NextFunction, type Request, type Response
} from "express";
import { randomUUID } from "node:crypto";

type ErrorCode =
  | "INVALID_REQUEST"
  | "UNAUTHENTICATED"
  | "ACCESS_DENIED"
  | "NOT_FOUND"
  | "INTERNAL_ERROR";

const publicErrors: Record<ErrorCode, { status: number; message: string }> = {
  INVALID_REQUEST: { status: 400, message: "Invalid request." },
  UNAUTHENTICATED: { status: 401, message: "Authentication is required to continue." },
  ACCESS_DENIED: { status: 403, message: "You do not have permission to perform this action." },
  NOT_FOUND: { status: 404, message: "Resource not found." },
  INTERNAL_ERROR: { status: 500, message: "A system error occurred. Please try again." }
};

class ApiError extends Error {
  constructor(readonly code: Exclude<ErrorCode, "INTERNAL_ERROR">) {
    super(code);
  }
}

type Subject = { id: string; tenantId: string; roles: string[] };
type Document = { id: string; tenantId: string; ownerId: string; title: string };
type Decision = { allowed: boolean; reasonCode: string; policyVersion: string };

type Ports = {
  authenticate(authorization: string | undefined): Promise<Subject | null>;
  findDocumentInTenant(id: string, tenantId: string): Promise<Document | null>;
  decide(input: {
    subject: Subject;
    action: "document:read";
    resource: Document;
    context: { requestId: string };
  }): Promise<Decision>;
  auditDenied(event: {
    subjectId: string; tenantId: string; resourceId: string;
    action: string; reasonCode: string; policyVersion: string;
    requestId: string;
  }): Promise<void>;
  logUnexpected(event: { requestId: string; errorName: string }): void;
};

export function installDocumentApi(app: Express, ports: Ports): void {
  // Register early so both authentication and business errors get a requestId.
  app.use((_req, res, next) => {
    res.locals.requestId = randomUUID();
    next();
  });

  app.get("/api/documents/:id", async (req, res) => {
    const requestId = res.locals.requestId as string;
    const subject = await ports.authenticate(req.headers.authorization);
    if (!subject) throw new ApiError("UNAUTHENTICATED");

    // Repository must genuinely enforce tenant scope in the data query.
    const doc = await ports.findDocumentInTenant(req.params.id, subject.tenantId);
    if (!doc) throw new ApiError("NOT_FOUND");

    const decision = await ports.decide({
      subject,
      action: "document:read",
      resource: doc,
      context: { requestId }
    });

    if (!decision.allowed) {
      // Record decision at the enforcement point, including internal reason.
      await ports.auditDenied({
        subjectId: subject.id,
        tenantId: subject.tenantId,
        resourceId: doc.id,
        action: "document:read",
        reasonCode: decision.reasonCode,
        policyVersion: decision.policyVersion,
        requestId
      });
      throw new ApiError("ACCESS_DENIED");
    }

    // Return data only after authorization succeeds.
    res.status(200).json({ id: doc.id, title: doc.title });
  });

  // Place after business routes; define additional routes before this handler.
  app.use((_req, _res, next) => next(new ApiError("NOT_FOUND")));

  // Error middleware must take all 4 parameters and sit at the end of the chain.
  app.use((err: unknown, _req: Request, res: Response, next: NextFunction) => {
    if (res.headersSent) return next(err);

    const code: ErrorCode = err instanceof ApiError ? err.code : "INTERNAL_ERROR";
    const requestId = res.locals.requestId as string;
    const { status, message } = publicErrors[code];

    if (code === "UNAUTHENTICATED") {
      res.setHeader("WWW-Authenticate", "Bearer");
    }
    if (code === "INTERNAL_ERROR") {
      ports.logUnexpected({
        requestId,
        errorName: err instanceof Error ? err.name : "UnknownError"
      });
    }

    res.status(status).json({ error: { code, message, requestId } });
  });
}
```

Key implementation notes:

1. `findDocumentInTenant` must filter by tenant at the **actual query layer**. Loading a document by ID first and checking tenant afterward risks logging, caching, or passing the data through unintended components.
2. `ports.decide` must evaluate subject, action, resource, and context per actual policy. `roles` is just one attribute of the subject; successfully logging in or holding a role alone does not prove all object-level permissions.
3. If `auditDenied` fails, `await` causes the example to return `500` and **not return data**. High-risk actions require durable auditing or an explicit audit-failure policy; never silently ignore audit-write errors and proceed with sensitive actions.
4. `logUnexpected` logs scrubbed error identifiers. To store stack traces for investigation, use an access-controlled internal logging system with scrubbing for tokens, cookies, passwords, and personal data; never expose stack traces over the API.
5. If additional routes exist, the central error handler must be registered **after all of them**. Once response headers are sent (`headersSent`), delegate to the framework's error handling rather than attempting a second JSON write.

## 5. Scenarios Requiring Consistent Handling

**Scenario A — Expired token.** Client calls `GET /api/documents/doc-101` with an expired Bearer token. Authentication middleware throws `UNAUTHENTICATED`; the central handler produces HTTP `401` and a generic message. Do not reveal which token claim failed, verification secrets, or signature-checking algorithm details.

**Scenario B — Cross-tenant access.** A subject in tenant A requests `doc-900` belonging to tenant B. The repository queries by both `id` and `tenantId`; since the document is not in the visible set, it returns `NOT_FOUND` with HTTP `404`. Security audits may record ID probing at the appropriate layer, while the response never confirms the ID belongs to another tenant.

**Scenario C — Missing action permission.** The subject is authenticated and can view a same-tenant document, yet policy forbids deletion. The policy engine returns `deny`, the enforcement point logs the audit and throws `ACCESS_DENIED`; the handler returns HTTP `403`. Never return details like "you are missing role `finance_admin`" if that exposes internal permission structure.

**Scenario D — Policy engine outage.** A bulk export request requires `report:export`, but the policy engine times out. The service must halt the export, route the error through the standard handler, and return `503` if the app classifies transient dependency failures separately (or `500` otherwise). Never proceed based on frontend-assumed permissions.

**Scenario E — Database error.** A query throws an exception containing table names, SQL statements, or connection strings. The handler returns only `INTERNAL_ERROR` and `requestId`; internal logs are scrubbed for tracing. The client never receives raw `err.message`.

## 6. Auditing and System Observability

A centralized handler helps standardize `requestId`, yet **does not replace auditing authorization decisions**. A denied request might be handled directly in middleware or blocked inside a background worker without an HTTP request. Recording `allow/deny` decisions, policy versions, and internal reasons should therefore reside at the enforcement point or a shared policy-engine audit hook.

A denial audit record might contain:

```json
{
  "eventType": "authorization.decision",
  "requestId": "f3ee7af4-67eb-4f0a-a389-dc1ce557609a",
  "subjectId": "user-42",
  "tenantId": "tenant-A",
  "action": "document:delete",
  "resourceType": "document",
  "resourceId": "doc-101",
  "decision": "deny",
  "reasonCode": "POLICY_NOT_SATISFIED",
  "policyVersion": "2026-11"
}
```

This is an **internal** event, not a response sent to clients. Enforce read permissions on logs, retention policies, masking/encryption of identifiers where needed, and avoid logging sensitive data. Aggregate rates of `401`, `403`, `404`, and `5xx` per endpoint/tenant can be tracked to spot misconfigurations or scanning; avoid high-cardinality metric labels such as tokens, emails, or IDs.

In microservices architectures, each HTTP boundary must normalize its own errors; timeouts, gRPC statuses, and message-consumer errors must be mapped intentionally. Event-processing workers need appropriate retry/dead-letter mechanisms, since an HTTP central handler will not catch errors occurring after the request finishes. Permissions must still be enforced at the resource-owning service, even when an API gateway has already authenticated or performed preliminary checks.

## 7. Mandatory Tests for the Error Handling Boundary

| Test Case | Expected Response and Data Behavior |
| --- | --- |
| Missing or expired token | HTTP `401`, code `UNAUTHENTICATED`; protected business logic not invoked |
| Valid token, permission denied | HTTP `403` or `404` per concealment policy; zero data-mutating side effects |
| Resource outside tenant | HTTP `404` indistinguishable from nonexistent ID; no metadata or record count leaked |
| Sufficient permissions, matching tenant | Succeeds with exact permitted data; unnecessary sensitive fields not exposed |
| Policy engine timeout / error | No default permission; operation not executed; normalized `500`/`503` response |
| Repository throws error containing SQL or secrets | HTTP `500`, response contains no SQL, stack trace, token, or connection string |
| Error branches in middleware/route/service | Identical `error.code`, `error.message`, `error.requestId` schema |
| Audit write failure on action requiring mandatory audit | Action halted; operation not treated as permitted without audit |

Also verify **data state and side effects** after errors—such as no deleted records, no generated export files, and no emitted job events. Checking `status === 403` alone is insufficient to confirm the system actually blocked access.

## 8. Common Mistakes

- Returning `200 OK` with `{ "error": "forbidden" }`: misleads SDKs, caches, monitoring, and clients about the outcome.
- Catching all exceptions and converting them to `403`: hides system failures, complicates recovery, and risks missed outages.
- Returning raw `error.message` or `error.stack` to clients: risks exposing SQL, configurations, personal data, and policy names.
- Returning `403` for existing IDs in another tenant and `404` for nonexistent IDs: creates a resource-enumeration oracle.
- Placing authorization middleware on only one route while skipping update, export, internal endpoints, or message consumers: creates bypass paths around permission checks.
- Writing audits only in the central handler: misses denials returned directly or processed outside HTTP.
- Catching policy-engine errors and returning `true` to keep the system running: violates the **fail closed** principle.

## 9. Implementation Checklist

Before shipping an authorized API, verify: all sensitive read/write paths enforce permissions on the server; all errors pass through a single public schema; `401`, `403`, and `404` have consistent semantics; cross-tenant resources are concealed per policy; indeterminate errors never grant default access; internal details go only to controlled logs/audits; and tests verify both responses and **zero unauthorized side effects**.

The central error handler is the output-protection layer of the authorization pipeline. Combined with server-side policy enforcement, tenant-scoped queries, decision auditing, and denial-path testing, it keeps APIs predictable for clients while preventing information leaks about permissions and resources.
