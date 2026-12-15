# Authorization Exception: Handling Authorization Exceptions Safely and Consistently

## 1. What Is an Authorization Exception?

In the **Error handling** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an *authorization exception* is an error or exceptional state raised when an application **cannot permit an action under the authorization policy** or **cannot reliably determine an authorization decision**. This concern spans the entire request lifecycle: from identity authentication, role checks (RBAC), attributes (ABAC), and object- and tenant-level permissions to data queries, microservice calls, and audit logging.

Example: employee Alice logs in successfully, yet requests an invoice belonging to tenant B when Alice belongs only to tenant A. The backend must deny per policy, return a safe response, and record the necessary event. Another case: the policy evaluation service fails or cannot load ACLs; the backend must still refuse to permit the request merely because permissions could not be computed.

This term can be confusing because it has two related meanings:

1. **Authorization exception in error handling:** an exception or Deny/Indeterminate outcome that the application translates into a safe, auditable response. This is the focus of the lesson.
2. **Policy exception / business exception:** a **controlled exception grant** approved under governance, such as temporary access for incident response. That is a separate authorization requirement, not ignoring a runtime error.

**Never treat catching an exception as a reason to grant access.** An indeterminate decision caused by a system error must still halt the protected operation.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish **authentication** errors, **authorization** errors, **policy evaluation** errors, and business errors.
- Model Permit, Deny, NotApplicable, and Indeterminate and map them safely to server behavior.
- Return 401, 403, 404, or 503 appropriately to context, minimizing disclosure of resource existence and metadata.
- Write typed exceptions, a central error handler, and enforcement layers following the **fail closed** principle.
- Design logs, audits, correlation IDs, and error messages that are helpful without leaking secrets.
- Test IDOR/BOLA, cross-tenant access, policy-infrastructure failures, and scenarios with multiple access paths to the same resource.

## 2. Classifying Errors Within a Request

Consider the API **GET /api/invoices/inv-42**. Each error category must be handled according to its nature:

| Scenario | Nature | Typical Response | Security Behavior |
| --- | --- | --- | --- |
| No session or invalid authentication credentials | Incomplete authentication | **401 Unauthorized** | Do not execute the protected action |
| Valid identity, lacks **invoice:read** permission | Authorization Deny | **403 Forbidden** | Do not return invoice contents |
| Invoice belongs to another tenant and existence must not be revealed | Object/tenant access Deny | **404 Not Found** per concealment policy | Do not confirm existence of out-of-scope resources |
| User has view permission, but lacks assurance level for export | Step-up obligation unmet | **403** with appropriate business code | Allow only the additional verification flow; do not export yet |
| Policy engine/ACL store unresponsive | Cannot reliably determine permissions | **503 Service Unavailable** or appropriate server error | Fail closed, return no data |
| Malformed input, invalid ID format | Validation | **400 Bad Request** | Do not pass invalid input into authorization decisions |
| Resource changed between check and write | Conflict/TOCTOU | **409 Conflict** when appropriate | Do not write using stale permissions/version |
| Application bug or unexpected error | Internal failure | **500 Internal Server Error** | Do not show stack traces, do not permit by default |

The codes in the table are **suggestions based on HTTP semantics**. An API may apply 403 or 404 differently depending on its security contract and resource type; what is mandatory is consistent server-side enforcement of denials.

**Key distinction:** In HTTP, 401's official name is *Unauthorized*, yet in practice it indicates **missing or invalid authentication credentials**. 403 indicates the server understood the request but refuses to fulfill it; having the user log in again will not necessarily resolve a 403. Separating authentication from authorization avoids sending users into login loops when the real issue is permission scope.

## 3. Explicit Decision Modeling Before Throwing Exceptions

A solid authorization system separates **policy decisions** from **external error representation**.

| Internal Decision | Meaning | Enforcement Rule |
| --- | --- | --- |
| **PERMIT** | Policy applies and allows the action | Proceed with accompanying data constraints/obligations |
| **DENY** | Policy determined the action is not allowed | Block, write audit per required level |
| **NOT_APPLICABLE** | No rule applies to the request | Deny by default, unless an explicit overarching allow rule is defined |
| **INDETERMINATE** | Cannot evaluate due to missing attributes, PDP error, timeout, or untrusted data | Fail closed; classify as infrastructure or input error by root cause |

The **PDP** (*Policy Decision Point*) makes the decision; the **PEP** (*Policy Enforcement Point*) blocks or permits the action. When the PDP fails, the PEP must continue protecting the resource. Returning 503 to the client communicates the outage; **fail closed** is the enforcement behavior, independent of the HTTP code.

Some systems use only Allow/Deny/Challenge; others use finer-grained policy decision models. Regardless of naming, explicitly enforce that **any non-valid outcome never turns into Permit**.

~~~mermaid
flowchart TD
    A[Request reaches resource] --> B{Valid principal?}
    B -- No --> U[AuthenticationRequired]
    B -- Yes --> C[Load resource within tenant/scope]
    C --> D{Resource found in scope?}
    D -- No --> N[ResourceNotFound or AccessDenied]
    D -- Yes --> E[Evaluate policy by subject/action/resource/context]
    E --> F{Decision}
    F -- PERMIT --> G[Apply data constraints and execute]
    F -- DENY --> H[AuthorizationDenied]
    F -- NOT_APPLICABLE --> H
    F -- INDETERMINATE --> I[AuthorizationUnavailable]
    G --> J[Return permitted data]
    U --> K[Error mapper + audit]
    N --> K
    H --> K
    I --> K
~~~

These steps must execute on the backend. The frontend may hide buttons or show notices to improve UX, but it is never the final authorization decision point.

## 4. Distinguishing Insufficient Permissions from Inability to Evaluate Permissions

Suppose the authorization service calls a policy engine:

~~~text
principal:  alice
tenant:     tenant-a
action:     invoice:download
resource:   inv-42
context:    exportFormat=pdf
~~~

Three distinct outcomes must be recognized:

1. **Intentional DENY:** the system knows Alice cannot download inv-42 because role/ACL/data scope is not satisfied. External response may be 403 or 404; audit records the appropriate internal reason code.
2. **INDETERMINATE due to outage:** PDP connection times out or permission list cannot be loaded. The backend does not know whether Alice is permitted, so it **does not load data**; the client receives a temporary error code such as 503 if allowed by contract.
3. **NOT_APPLICABLE:** policy finds no matching rule. Under a default-deny model, the backend denies; operations teams should detect missing-rule configurations if unexpected.

Avoid the following pattern:

~~~typescript
// DANGEROUS: an infrastructure failure turns into access permission.
async function canReadInvoice(actorId: string, invoiceId: string) {
  try {
    return await policyService.isAllowed(actorId, invoiceId);
  } catch {
    return true;
  }
}
~~~

Also never swallow errors and continue using data from an unscoped query. Data may already be leaked before a final exception is raised.

A safer pattern:

~~~typescript
type Decision =
  | { kind: "PERMIT"; visibleFields: string[] }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function evaluateInvoiceRead(
  actor: Principal,
  invoice: Invoice
): Promise<Decision> {
  try {
    return await policyService.evaluate({
      subject: actor,
      action: "invoice:read",
      resource: invoice,
      context: { tenantId: actor.tenantId }
    });
  } catch (error) {
    // Timeouts, connection errors, invalid responses must all
    // halt access. Record detailed cause in secure telemetry.
    logger.error("PDP_EVALUATION_FAILED", {
      correlationId: requestContext.correlationId,
      error: sanitizeOperationalError(error)
    });
    return {
      kind: "INDETERMINATE",
      reasonCode: "POLICY_EVALUATION_UNAVAILABLE"
    };
  }
}
~~~

**Note:** This example only illustrates typed decisions. If the policy engine returns an unexpected or malformed structure, the system must also deny. Never coerce an unverified response into Permit.

## 5. Standardizing Internal Exception Types

In source code, distinguish expected errors by **fixed types or error codes**. Do not classify errors by arbitrarily matching message strings, as messages can change or contain sensitive data.

| Internal Exception | When Raised | What Information Is Public? |
| --- | --- | --- |
| **AuthenticationRequired** | Missing or invalid credentials | Only state that login/re-authentication is required |
| **AuthorizationDenied** | Valid subject lacks permission on action/resource | Generic error code; do not reveal missing policy/role if sensitive |
| **ResourceNotVisible** | Object outside tenant/scope or existence must be concealed | Generic 404 |
| **StepUpRequired** | Holds base permission but requires additional verification | Business code and valid next steps, leaking no secrets |
| **AuthorizationUnavailable** | PDP/ACL/attribute provider failed | Retry message; telemetry stores cause |
| **AuthorizationContextInvalid** | Missing tenant, principal, or required attributes | Deny; distinguish client error from server error |

TypeScript error class example:

~~~typescript
type ErrorCode =
  | "AUTHENTICATION_REQUIRED"
  | "ACCESS_DENIED"
  | "RESOURCE_NOT_VISIBLE"
  | "STEP_UP_REQUIRED"
  | "AUTHORIZATION_UNAVAILABLE";

class ApplicationError extends Error {
  constructor(
    public readonly code: ErrorCode,
    public readonly httpStatus: number,
    public readonly internalReason: string
  ) {
    super(code);
    this.name = "ApplicationError";
  }
}

class AuthenticationRequired extends ApplicationError {
  constructor() {
    super("AUTHENTICATION_REQUIRED", 401, "NO_VALID_PRINCIPAL");
  }
}

class AuthorizationDenied extends ApplicationError {
  constructor(reason = "POLICY_DENIED") {
    super("ACCESS_DENIED", 403, reason);
  }
}

class ResourceNotVisible extends ApplicationError {
  constructor() {
    super("RESOURCE_NOT_VISIBLE", 404, "RESOURCE_OUT_OF_SCOPE");
  }
}

class AuthorizationUnavailable extends ApplicationError {
  constructor(reason = "PDP_UNAVAILABLE") {
    super("AUTHORIZATION_UNAVAILABLE", 503, reason);
  }
}
~~~

**internalReason** is strictly for controlled logs/audits. It must never be serialized directly into responses. In production systems, another error library or result type may be used; the essential properties to preserve are **explicit types, centralized mapping, and deny by default**.

## 6. End-to-End Example: Checking Invoice Read Permissions

Assume a multi-tenant SaaS. Alice belongs to **tenant-a** and holds **invoice:read** on invoices shared with Alice's team. Bob belongs to **tenant-b**. The API receives the invoice ID from the URL, yet **must never trust a client-supplied tenant ID**.

~~~typescript
type Principal = {
  id: string;
  tenantId: string;
  roles: string[];
};

type Invoice = {
  id: string;
  tenantId: string;
  ownerId: string;
  teamId: string;
  number: string;
  amount: number;
  customerEmail: string;
};

async function getInvoice(
  principal: Principal | null,
  invoiceId: string
) {
  if (!principal) {
    throw new AuthenticationRequired();
  }

  // Tenant is taken from the principal verified in middleware.
  const invoice = await invoiceRepo.findByIdWithinTenant(
    invoiceId,
    principal.tenantId
  );

  // Do not disclose whether the invoice exists in another tenant.
  if (!invoice) {
    throw new ResourceNotVisible();
  }

  const decision = await evaluateInvoiceRead(principal, invoice);
  switch (decision.kind) {
    case "DENY":
    case "NOT_APPLICABLE":
      throw new AuthorizationDenied(
        decision.kind === "DENY"
          ? decision.reasonCode
          : "NO_APPLICABLE_POLICY"
      );
    case "INDETERMINATE":
      throw new AuthorizationUnavailable(decision.reasonCode);
    case "PERMIT":
      // Return only fields within the granted scope.
      return serializeInvoiceWithFieldPolicy(
        invoice,
        decision.visibleFields
      );
    default:
      // No default branch returning data.
      throw new AuthorizationUnavailable("UNRECOGNIZED_DECISION");
  }
}
~~~

**Two distinct check layers:**

- **Query layer** loads only resources within the trusted tenant and data scope. If the user is not allowed to see the invoice, a generic 404 can be returned.
- **Policy layer** computes permissions by action and object; if Permit restricts data fields, the serialization layer returns only allowed fields.

In production applications, list queries may also need ACL filtering directly in the query; fetching records first and filtering in application code easily creates vulnerabilities when a route—such as search, export, or download—is missed. If using row-level security, ensure tenant context is reliably set per transaction/connection.

### HTTP Response and Central Error Handler

A clean denial response:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-9f3c

{
  "error": {
    "code": "ACCESS_DENIED",
    "message": "You do not have permission to perform this action.",
    "requestId": "req-9f3c"
  }
}
~~~

Clients can use **code** to drive UI behavior; **requestId** helps operations look up logs. The server should never return stack traces, SQL, ACL details, internal policy expressions, bearer tokens, or internal permission lists. Request IDs must be generated/controlled so they do not become a metadata-leak channel.

Central error handling pattern (Express-style illustration):

~~~typescript
function errorHandler(error: unknown, req: Request, res: Response) {
  const requestId = req.context.requestId;

  const known = error instanceof ApplicationError;
  const status = known ? error.httpStatus : 500;
  const publicCode = known ? error.code : "INTERNAL_ERROR";

  // Log detailed reason codes/exceptions to a controlled internal channel.
  logger.error("REQUEST_FAILED", {
    requestId,
    route: req.route?.path,
    method: req.method,
    principalId: req.auth?.principal?.id,
    tenantId: req.auth?.principal?.tenantId,
    publicCode,
    internalReason: known ? error.internalReason : "UNEXPECTED",
    cause: sanitizeOperationalError(error)
  });

  if (status === 401) {
    // Depends on the scheme in use; this is a Bearer example.
    res.setHeader("WWW-Authenticate", 'Bearer realm="api"');
  }

  res.setHeader("Cache-Control", "no-store");
  res.status(status).json({
    error: {
      code: publicCode,
      message: publicMessageFor(publicCode),
      requestId
    }
  });
}
~~~

**Limitations of the example:** the types, helpers, and authentication middleware are illustrative components that must be implemented concretely. For APIs using HTTP Bearer, follow the challenge/header rules of the chosen protocol rather than reusing a single header string for all authentication mechanisms. If 404 is used to conceal existence, you may need a uniform public response code **NOT_FOUND** instead of **RESOURCE_NOT_VISIBLE**; internal names appear only in audits.

## 7. Choosing 401, 403, or 404 to Avoid Resource Leaks

### 7.1. When to Use 401?

When the request lacks valid authentication credentials—for instance, a missing, expired, or unverifiable token. 401 typically includes **WWW-Authenticate** matching the HTTP authentication scheme. Do not return 401 for every authorization error: a validly logged-in user who cannot view an invoice should receive an authorization-based denial.

### 7.2. When to Use 403?

When the subject has been identified yet policy forbids the action—for example, a user has view access to an invoice but lacks **invoice:delete**. 403 clearly communicates denial. If new permissions can be granted after admin approval, the client can display the product-defined permission-request flow. Do not let messages accidentally leak "requires role SUPER_ADMIN_INTERNAL" if that information is sensitive.

### 7.3. When to Consider 404?

If out-of-scope resource IDs must not be confirmed to exist, the system can return **404 Not Found** for both nonexistent resources and resources the caller is not allowed to see. For example:

~~~text
GET /api/tenants/tenant-a/invoices/inv-100
GET /api/tenants/tenant-a/invoices/inv-of-tenant-b
GET /api/tenants/tenant-a/invoices/does-not-exist
~~~

If the caller lacks permissions on the target objects, the external response should share **the same content structure** per the concealment policy. The backend must still resolve and log the accurate reason code at the permitted audit level. Do not treat 404 as a substitute for tenant filtering: if search, export, or download APIs still expose data, masking the HTTP code on the detail API helps nothing.

There is no universal rule that every denied request must return 404. Choose 403 or 404 based on the API contract, existence-disclosure risk, and system-wide consistency.

### 7.4. Mitigating Side Channels

Even when both cases return 404, differences in body, headers, size, response time, or hint messages can still reveal a resource's existence. Eliminate unnecessary differences, unify messages, apply appropriate rate limiting, and avoid putting sensitive data into URLs or error messages.

You do not need to force constant response times on every API; what matters is evaluating realistic enumeration paths and ensuring responses do not allow unauthorized data inference easily.

## 8. Step-Up Authorization and Permission Challenges

For high-risk operations, a user may **hold baseline permissions**, yet policy requires recent re-authentication or independent approval. The system can return a business code **STEP_UP_REQUIRED** inside an enforcing denial response, such as 403, with minimal information for the frontend to continue the proper flow.

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "STEP_UP_REQUIRED",
    "message": "Additional verification is required to continue.",
    "requestId": "req-f80c"
  }
}
~~~

Never issue a challenge before verifying **baseline permissions, tenant, and object**: passing MFA does not grant a user access to a resource they are not allowed to use. Never accept a client-supplied **mfaVerified: true** flag.

If the system issues a challenge ID, protect the ID and challenge state; bind it to the subject, session, action, resource, payload, expiration, and single-use status as required. Before committing, the backend **re-evaluates permissions** to defend against permissions or data changing between steps (TOCTOU). An expired, already used, or revoked challenge must be rejected; never ignore it and proceed with execution.

## 9. Handling Exceptions Across Application Layers

### 9.1. Service and Repository

At the repository layer, queries should constrain tenant and data scope. If no record is found within scope, return not found/not visible. Do not run an unrestricted SQL query and rely on the controller to block it after data has already passed through layers or caches.

~~~sql
SELECT id, tenant_id, customer_id, total_amount
FROM invoices
WHERE id = $1
  AND tenant_id = $2
  AND department_id = ANY($3::uuid[]);
~~~

Tenant and department parameters must be derived by the backend from the trusted principal/policy, never taken verbatim from the request. If the scope is empty, deny or return an empty result per contract rather than dropping the WHERE clause.

### 9.2. API and Middleware

Place authentication middleware ahead of endpoints; use a single consistent error-mapping mechanism and ensure all sensitive routes perform server-side permission checks. Separately audit APIs providing alternate paths to the same resource: list, detail, bulk, search, export, download, GraphQL resolvers, subscriptions, and admin endpoints.

A global handler **only translates errors into responses**. It cannot replace enforcement inside services. Never let a route forget to invoke policy and return valid data simply because "no exception was thrown."

### 9.3. Microservices

When service A calls service B, do not treat client-supplied authorization info as truth. Service B must verify service identity and the delegated user context, enforce audience/scopes, and apply policy on resources owned by B.

If B returns 403, A must preserve the denial semantics rather than retrying with a broader-privileged service account to "work around it." If B returns timeout/503 during permission evaluation, A must halt the sensitive action and classify it as an infrastructure failure.

There is no single HTTP mapping for every protocol. In gRPC, for example, you have **UNAUTHENTICATED**, **PERMISSION_DENIED**, **NOT_FOUND**, and **UNAVAILABLE**. In GraphQL, custom extension codes and null values for denied fields per schema may be used, while ensuring partial data on the same resource does not leak unauthorized information.

### 9.4. Background Jobs and Event Handlers

Lacking an original HTTP request **does not mean** authorization can be skipped. Report-generation or export jobs must preserve the requester's identity and tenant/scope in a trusted context, re-evaluating at execution time if policy requires. For event consumers, a denied action can be marked FAILED/DENIED without processing data and recorded in audit; never turn a "permission error" into infinite retries.

If a job uses a service account to access the database, the service account's operational privileges do not automatically confer business permissions to the user who initiated the job.

## 10. Logging, Auditing, and Privacy on Authorization Denial

Error logs and audit logs serve different goals:

- **Error/operational logs:** help detect bugs, timeouts, policy service outages, misconfigurations, or integration failures; may include sanitized stack traces and correlation IDs.
- **Authorization audits:** answer who requested what action on which resource, whether permitted or denied, under which policy, and when. Audits may also record high-risk Permit events, not only failures.

Example structured audit event:

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "requestId": "req-9f3c",
  "actorId": "alice",
  "tenantId": "tenant-a",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "inv-42",
  "decision": "DENY",
  "reasonCode": "ACL_NOT_GRANTED",
  "policyVersion": "p-17",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Store **stable reason codes** rather than dumping policy expressions, secrets, or raw exception text into audits. For sensitive resources, encrypting/reducing detail or restricting access to `resourceId` may be necessary. Do not log passwords, access tokens, OTPs, cookies, raw request bodies containing personal data, or unnecessary account numbers.

**Do not rely on audit logs to enforce permissions.** Auditing provides evidentiary records, whereas blocking must occur at the PEP before data is returned or state is written. If auditing is a mandatory condition for a sensitive action, an audit-storage failure may require halting the action per policy; define this explicitly to avoid "permitted without leaving a trace."

### Avoiding Information Leaks Through Error Logs Themselves

Error logs are frequently accessed by many operations teams, analytics tools, and alerting systems. Logging full HTTP Authorization headers, decoded tokens, or SQL containing user data can open another data-leak path. Scrub sensitive fields right at the logging layer, apply retention limits, restrict read permissions, and correlate requests via correlation IDs.

## 11. Preventing Fail-Open When Dependencies Fail

In distributed systems, failures can occur in policies or decision-supporting data: PDP timeouts, stale ACL caches, unresponsive user-group services, null tenant resolvers, dropped tenant context between requests, or unsupported policy response structures.

Principles:

1. **Deny by default:** missing rules, missing required attributes, or indeterminate outcomes never grant access.
2. **No fallback to broad roles:** if ACLs cannot be fetched, never grant access based on the broadest role.
3. **Do not use context-blind caches:** when caching Permit decisions, keys must distinguish subject, tenant, action, resource, policy version, and affecting attributes; permission revocations require appropriate invalidation/TTL strategies.
4. **Bounded timeouts:** prevent requests from hanging indefinitely; fail closed and provide helpful temporary errors.
5. **Controlled retries:** short, bounded retries of policy evaluation may occur before denying, yet business actions must never run before permissions are clearly confirmed.
6. **Do not relax policies under high load:** circuit breakers, bulkheads, and degraded modes must still preserve enforcement.

A system may continue using valid cached decisions under a **pre-designed policy**, provided lifetime, context, and risk levels are explicitly defined. Never treat a stale Permit as safe by default after permissions are revoked or when current policy cannot be verified.

## 12. Practical Scenario: Multi-Tenant Data Deletion Permissions

A project management system has two tenants:

| Subject/Resource | Attributes |
| --- | --- |
| **Alice** | Tenant A, Project Editor role, has read/edit permission on project P1 |
| **Bob** | Tenant B, Project Admin role in tenant B |
| **P1** | Project belonging to tenant A |
| **P2** | Project belonging to tenant B |
| **Operation** | DELETE /api/projects/:id |

Policy: only Project Owner or Project Admin **within the same tenant** may delete; deleting an active project also requires step-up and resource version verification. The backend calls the policy service for decisions and audits every deletion request.

**Determine the proper response and behavior for each case:**

1. Alice sends DELETE P1, but the Editor role lacks delete permission.
2. Bob sends DELETE P1 even though Bob is Admin of tenant B.
3. Alice sends DELETE P2 and the backend wants to conceal the existence of out-of-tenant projects.
4. A valid Admin of tenant A sends DELETE P1, but the policy service times out.
5. A valid Admin with permission to delete P1 has not completed strong authentication per policy.
6. The Admin completed step-up, and P1's version changed before commit.
7. Middleware detects an expired JWT before loading the project.
8. A bulk-delete route catches an exception and proceeds to delete each object using the service account's database privileges.

**Analytical answers:**

1. **DENY**, typically returns 403; must not delete P1.
2. **DENY** due to lacking permissions in tenant A; being Admin of tenant B is insufficient. Can return 404 if concealing the object.
3. **404** per concealment policy, body consistent with a nonexistent project.
4. **Fail closed**, do not delete; return a temporary error such as 503 and log the incident.
5. Allow starting **step-up** only after baseline permissions pass; do not delete yet.
6. Reject with conflict or require re-evaluation/re-confirmation because the resource version changed.
7. **401** per authentication mechanism; do not evaluate authorization with an unverified principal.
8. This is a **critical vulnerability**: the bulk route must check permissions per object and never proceed with deletion when permissions are indeterminate or denied.

### Proposed Test Matrix

| Test | Expected |
| --- | --- |
| Request without credentials | 401, business logic not executed |
| Valid principal lacking action | 403 or 404 per policy, no data returned |
| Request targeting another tenant's resource | Denied; existence not confirmed if concealment is enabled |
| Valid ID format that does not exist | 404; internal query not leaked |
| PDP returns DENY | Denied, appropriate audit code recorded |
| PDP returns NOT_APPLICABLE | Denied under default deny |
| PDP timeout or malformed response | Not permitted; appropriate 503/5xx |
| Missing tenant context | Out-of-scope resources not queried |
| 403 from service B | Service A does not retry with elevated privileges |
| Step-up unmet | Not executed; client receives valid next-step guidance |
| Logs/audits | Include requestId and reason code, no tokens or secrets |
| Lists/search/export/bulk | All access paths enforce policy |
| Permission revoked between check and commit | Re-check or version check; no unauthorized write |

Critical tests should run at the **API/integration level** with two tenants and clearly distinguishable objects. Tests checking only that a UI button is hidden will miss IDOR/BOLA or missing checks on backend routes.

## 13. Anti-Patterns to Avoid

**Anti-pattern 1 — Catch-all then proceed as successful.**

~~~typescript
try {
  await authorization.assertCanDelete(actor, project);
} catch (error) {
  logger.warn(error);
}
await projects.delete(project.id); // May delete even without permission!
~~~

Fix: never continue execution when a permission check throws an exception. Catch exceptions only where they can be **safely classified and blocked**, or let the central handler return the error.

**Anti-pattern 2 — All errors are 403.** Turning PDP timeouts into 403 prevents operations from spotting outages and misleads clients into thinking users lack permissions. Fix: distinguish **policy DENY** from **system UNAVAILABLE**, while ensuring neither grants access.

**Anti-pattern 3 — Exposing stack traces and policy rules.** A response like "Missing role global_super_admin on tenant …" reveals internal design. Fix: responses use stable public error codes; internal logs store reasons under access control.

**Anti-pattern 4 — Tenant errors treated as NotFound after the query already read all data.** Fix: enforce tenant/scope checks on the read path itself, not solely in the error mapper.

**Anti-pattern 5 — Switching to a broad service account after denial.** Fix: service identity only secures the call channel; business permissions of the end subject must still be evaluated on the target resource.

**Anti-pattern 6 — Mixing business exceptions with security exceptions.** Fix: attach clear types/reason codes so retries or UI messages never weaken protection.

**Anti-pattern 7 — Throwing errors when policy is missing while another route skips policy.** Fix: inventory all resource entry points, use a unified authorization service, and test per feature.

## 14. When Business Actually Requires Access Exceptions

Some organizations operate **break-glass** or temporary access-grant workflows for incident handling. This is an **approved policy exception** and must be designed as a high-risk authorized action:

- Specific recipient subject, approver, and business justification.
- Permitted resource, tenant, action, expiration timestamp, and revocation conditions.
- May require MFA/step-up or independent approval prior to granting.
- Every usage is still validated against the temporary grant and audited.
- Never produces permanent permissions or cross-tenant access merely from a runtime exception.

**Example:** An on-call responder is granted read access to logs for service X for 30 minutes, strictly in tenant A, through an audited workflow. If the policy evaluation service times out during that window, the system must still fail closed; an existing grant does not turn a PDP error into Permit.

This distinction is crucial: a **valid business exception is an authorized grant**, whereas a **technical exception during permission evaluation is an incident requiring safe handling**.

## 15. Production Readiness Checklist

- [ ] Clearly separate authentication, authorization, business errors, and policy-dependency failures.
- [ ] Every action yields an explicit Permit/Deny decision; absent a valid decision, fail closed.
- [ ] Default deny when no rule matches or required attributes are missing.
- [ ] All APIs (list, detail, bulk, export, GraphQL, jobs) verify permissions by subject, action, resource, and context.
- [ ] Tenant and data scope come from trusted sources and are enforced directly in queries.
- [ ] Internal exception types/reason codes exist alongside a single consistent response-mapping mechanism.
- [ ] 401, 403, 404, and 503 follow API semantics/contracts; resource-concealment cases are handled uniformly.
- [ ] Responses never expose ACLs, internal policies, stack traces, credentials, or unauthorized metadata.
- [ ] Separate step-up flow exists for users who **already hold** baseline permissions, with challenges bound to the specific action.
- [ ] Policy/ACL/tenant resolver failures never turn into Permit or unscoped queries.
- [ ] Correlation IDs, operational logs, and authorization audits support investigation with sensitive-data controls.
- [ ] Tests cover cross-tenant access, BOLA/IDOR, PDP timeouts, missing policies, permission changes, alternate access paths, and TOCTOU.

**Remember:** An authorization exception must cause the server to **halt unauthorized access, preserve data boundaries, and return a controlled error**. Policy denials and failures to evaluate permissions may differ in external messages/codes, yet neither may ever become implicit access. Secure outcomes come from coordinating policy, server-side enforcement, exception design, auditing, and testing.
