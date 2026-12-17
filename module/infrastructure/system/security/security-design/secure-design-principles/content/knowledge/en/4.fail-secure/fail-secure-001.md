# What is fail secure?

A system that works properly when every service, connection, and piece of data is valid is not necessarily securely designed. In practice, an authorization check can time out, a key management server can go down temporarily, a database can lose connectivity, a configuration record can be missing, or a request can be interrupted mid-flight. The critical design question is: **when a protection step cannot complete, what state does the system transition into, and which security conditions can it still preserve?**

**Fail secure** (failing in a protective manner, sometimes called *fail securely*) is a design principle requiring a system to **maintain essential security constraints even when a component, control, or workflow encounters an error**. If permission to perform a sensitive operation has not been verified, the system must not automatically grant access; if data cannot be safely decrypted, the system must not disable authenticity checks; if an error occurs mid-write, the system must protect data from entering an inconsistent state and provide a reliable recovery path.

Fail secure is a foundational principle of **secure design**, directly connected to **secure defaults, least privilege, defense in depth, trust boundaries, attack surface reduction, and pre-deployment architecture review**. The goal is not to make the system halt on every error, but to define **what behavior remains permissible when the system state is uncertain**.

## 1. The core meaning of fail secure

A fail secure design answers three questions:

1. **What must always hold true?** For example: user A must not view user B's data; only authorized transactions may alter a balance; encryption keys must not be disclosed.
2. **Which failures could prevent verifying that condition?** For example: the authorization service stops responding; the connection to the key store drops; signature verification returns an indeterminate result; a transaction is interrupted.
3. **When a failure occurs, what does the system do so it does not create a security violation itself?** For example: pause the operation, return a controlled error, leave committed data intact, revoke temporary files, or serve public read functionality that does not depend on the failed check.

The focal point is **preserving a security invariant** — a security condition that must remain true before, during, and after an operation. For instance, in a multi-tenant SaaS application:

> Every request to read a sensitive report must be authenticated, authorized per resource, and filtered to the correct tenant on the server side.

If the authentication or authorization step yields no trustworthy result, the system **cannot treat this condition as satisfied**. Therefore, the request to read the report must be denied or suspended. The UI can display "Service is temporarily unavailable" so the user can retry safely.

This principle protects all three CIA properties, depending on the scenario:

| Objective | Possible failure | Fail secure behavior |
|---|---|---|
| **Confidentiality** | Authorization service does not respond; tenant filter is missing | Do not output sensitive data until permissions and allowed scope are confirmed. |
| **Integrity** | A write step in a transaction fails; signature check result is indeterminate | Do not accept unverified data; roll back or use a consistent recovery mechanism. |
| **Availability** | A security dependency is unavailable | Keep operations that remain safe running; prioritize dependency recovery, return clear error messages, and avoid creating retry loops that cause congestion. |

Availability is an important security objective, but it does not mean **every** function must be executed at **any** cost. A task may be paused to avoid leaking or unauthorizedly modifying data; redundancy and recovery should be prepared ahead of time to minimize disruption.

## 2. How does fail secure differ from fail open, fail closed, and fail safe?

These terms are related, but they are not synonymous in every context.

| Concept | When a control or component fails | Example | Key takeaway |
|---|---|---|---|
| **Fail open** | Allows the request to proceed or bypasses a control. | When the authorization service cannot be reached, the API still allows data export. | May keep functionality running, but dangerous if that control is required to prove authorization. |
| **Fail closed** | Denies or blocks the operation at the failing boundary. | When no authorization result is received, the API blocks report export. | A common way to implement fail secure for access control, though not the entirety of fail secure. |
| **Fail secure** | Preserves defined security conditions through failure-appropriate behavior. | Pauses sensitive data export, rolls back a half-completed transaction, and allows viewing public content isolated from the failed dependency. | Requires defining security conditions, failure states, operation ordering, and recovery behavior. |
| **Fail safe** | Prioritizes transitioning a device or process into a state safe for human life or operations. | Emergency exit doors may need to unlock during a fire alarm or power outage under life-safety regulations. | What "safe" means depends on the hazard type. For physical doors, fail safe (unlock) and fail secure (stay locked) are sometimes used with lock-system-specific meanings. |

**Examples of contextual differences:**

- **Admin API:** if the authentication service goes down, disallow configuration changes by default.
- **Public news reader app:** if the login service goes down, it may still display public content, but must not grant access to personal profile pages.
- **Door lock hardware:** keeping a door locked may protect assets, yet pose a hazard if it blocks egress during a fire. The design must simultaneously satisfy life-safety requirements and access protection based on applicable mechanisms and regulations.

Therefore, **fail secure is not a slogan to "lock everything always."** You must accurately identify the protected assets, security conditions, system responsibilities, and domain-specific requirements.

## 3. Failure states that must be modeled

When designing, do not model only "success" and "failure" as two simple values. Different failures require different responses.

| Scenario | Example | Safe design reasoning |
|---|---|---|
| **Explicit denial** | Authorization engine returns **DENY**. | Do not execute the request; for an appropriate API, HTTP 403 may be returned. |
| **Indeterminate** | Authorization engine times out, returns invalid data, or signature cannot be verified. | Do not convert into **ALLOW**; return a transient error such as HTTP 503 if contextually appropriate and keep data state safe. |
| **No valid identity** | Token is missing, expired, or authentication failed. | Do not execute the protected operation; typically respond with HTTP 401 for APIs requiring authentication. |
| **Invalid input** | Payload is missing fields, has wrong types, or violates business rules. | Do not use default values that escalate privileges or skip validation conditions; return an appropriate request error. |
| **Partial failure** | Changes were written, but notification was not sent; background job processed partway. | Use transactions, outbox, idempotency, and recovery states; avoid treating an uncertain action as never having happened. |
| **Configuration error** | Missing verification key, missing authorization rule, storage bucket set to public. | Do not start in a higher-privilege mode; detect configuration errors early, disable affected functionality, and alert operations. |
| **Infrastructure failure or overload** | Database error, queue full, network partition. | Control retries, apply load shedding, and isolate components; do not take shortcuts that skip authentication or write inconsistent data. |

In particular, distinguish **not permitted** from **unable to determine whether permitted**. Neither case leads to executing the sensitive operation, yet the messages, error codes, alerts, operational metrics, and retry strategies may differ.

A policy can use three states — **ALLOW / DENY / INDETERMINATE** — where **only a fully verified ALLOW** opens the path for the operation.

## 4. Design principles that create fail secure behavior

### 4.1. Deny by default for protected operations

The system must never grant permissions from missing, erroneous, or unknown states. In an API, server-side authorization checks must produce a valid result before querying data, modifying records, or minting new tokens.

Anti-pattern example:

~~~text
try:
    decision = permission_service.check(user, resource)
except Timeout:
    decision = ALLOW  # Wrong: connection error turns into granting permission
if decision == ALLOW:
    return confidential_data
~~~

Fix direction: distinguish **DENY**, **ALLOW**, and **INDETERMINATE**; without a valid **ALLOW**, do not perform the protected action.

### 4.2. Least privilege

When a component fails, the blast radius depends on its privileges. A worker granted read access only to the target tenant's data and write access to a temporary directory has a far smaller blast radius than a worker running with a system-wide administrator account.

For recovery paths, emergency accounts, or support jobs, privileges must still be scoped by task, duration, activation conditions, and auditability.

### 4.3. Defense in depth

Hiding a button in the UI is not enough. A request can be sent directly to the API. Protections should be enforced across multiple layers with clear responsibilities: the gateway validates inputs and controls load; application services verify permissions and business rules; the DB restricts accounts, data constraints, and transactions; storage does not expose sensitive data publicly.

Fail secure must account for one layer being disabled or unresponsive so other layers still limit the damage.

### 4.4. Do not let error details become a leak source

Errors returned to users should carry helpful messages without disclosing system secrets: SQL queries, tokens, keys, stack traces, sensitive file paths, or internal permission structures. Operational logs may be more detailed, yet still must mask secrets and restrict read access.

### 4.5. Preserve integrity when failures happen mid-flight

Fail secure also concerns operation ordering. A transaction should not be recorded as successful before mandatory updates are committed, nor should a non-idempotent request be retried by default when the prior attempt's outcome is unknown.

Apply atomic transactions within a single database management system; for cross-service flows, transactional outbox, durable queues, idempotency, intermediate states, and reconciliation may be required. These help preserve integrity even when connections or services fail.

## 5. Practical example: multi-tenant report export API

Suppose a SaaS application provides an API to generate report files. Users in tenant A are permitted to export A's data, but must not view tenant B's data. The authorization service is occasionally slow or unreachable.

**Security constraint to uphold:** only an authenticated user with report export permission, belonging to the right tenant and right data scope, may generate or download the file.

Design flow:

~~~mermaid
flowchart TD
    Client["User sends export request"] --> Authn{"Valid authentication?"}
    Authn -- "No" --> Unauth["Deny: unauthenticated"]
    Authn -- "Yes" --> Authz["Check permission by tenant and resource"]
    Authz --> Decision{"Check result?"}
    Decision -- "DENY" --> Forbidden["Deny: unauthorized"]
    Decision -- "INDETERMINATE" --> Unavailable["Pause: dependency unavailable"]
    Decision -- "ALLOW" --> Scope["Enforce tenant-scoped query on server"]
    Scope --> Job["Create job and persist state"]
    Job --> Worker["Worker exports data within allowed scope"]
    Worker --> Temp["Non-public temporary file store"]
    Temp --> Download["Re-verify permission before granting download"]
~~~

One way to express the policy in TypeScript pseudocode:

~~~typescript
type Decision = "ALLOW" | "DENY" | "INDETERMINATE";

async function requestExport(ctx: RequestContext, req: ExportRequest) {
  // ctx represents an identity verified at the trust boundary.
  if (!ctx.authenticated) {
    return { status: 401, code: "AUTHENTICATION_REQUIRED" };
  }

  // Validate format and data bounds before creating a job.
  if (!isValidExportRequest(req)) {
    return { status: 400, code: "INVALID_REQUEST" };
  }

  let decision: Decision = "INDETERMINATE";
  try {
    decision = await policyService.check({
      actorId: ctx.userId,
      tenantId: ctx.tenantId,
      action: "reports.export",
      reportId: req.reportId
    });
  } catch {
    // Network error or authorization check yielded no trustworthy result.
    decision = "INDETERMINATE";
  }

  if (decision === "DENY") {
    return { status: 403, code: "NOT_AUTHORIZED" };
  }
  if (decision !== "ALLOW") {
    // No path from error to granted permission.
    return { status: 503, code: "AUTHORIZATION_UNAVAILABLE" };
  }

  // API/worker must still enforce server-side data scoping.
  const job = await createTenantScopedExportJob({
    actorId: ctx.userId,
    tenantId: ctx.tenantId,
    reportId: req.reportId
  });

  return { status: 202, jobId: job.id };
}
~~~

This is **illustrative code**, not a complete implementation. You must add resource-specific permission checks, policy verification in the worker when required, race-condition handling if permissions are revoked, duplicate-job prevention, quotas, file lifecycle management, secure downloads, and audit logs.

**Key takeaway:** if the authorization service returns **INDETERMINATE** or errors out, the API does not create the export job. The functional goal is temporarily impacted, but the security constraint holds. To improve user experience, the system should have policy service redundancy, reasonable timeouts, bounded retries, and the ability to retry once the dependency recovers.

Common mistakes:

- Returning **ALLOW** upon catching an exception so as "not to keep the customer waiting."
- Checking permissions only in the UI while the worker blindly trusts the tenant supplied by the client.
- Automatically falling back to a broader-privilege service account when a normal account is denied.
- Storing sensitive CSV files publicly and merely "hiding" the download URL in the UI.
- Including permission details, tokens, or entire payloads in error messages and unprotected logs.

## 6. Fail secure at other points in the system

| Functional area | Failure case | Recommended design behavior |
|---|---|---|
| **Authentication** | Unable to verify token signature; missing public key; expired token | Do not accept unverified tokens; refresh keys over a trusted channel and allow appropriate retry. |
| **Authorization** | Policy service error, corrupted policy cache, conflicting tenant info | Do not self-grant permission; use cached decisions only if validity, scope, expiration, and revocation policies are proven. |
| **Key management / encryption** | KMS unreachable or decryption / ciphertext authentication failure | Do not disable encryption or bypass authenticity verification; reject or defer tasks requiring keys. |
| **Database** | Connection failure or mid-flight write failure | Use transactions and recovery mechanisms; do not return success before commit is known; prevent partial writes violating business invariants. |
| **Configuration** | Missing permission config, bucket policy, or essential environment variable | Validate configuration at startup and deployment; never choose fallback defaults that widen privileges or expose data publicly. |
| **File upload and input handling** | Oversized file, wrong format, decompression error, scanner unavailable | Do not treat the file as clean; quarantine or pause processing/downloading based on risk level. |
| **Rate limiting** | Centralized quota service fails | For high-risk endpoints, retain protective limits or reject; for other endpoints, a pre-designed local quota may apply. |
| **Audit log** | Event logging pipeline loses connection | For events requiring durable logging, use a protected durable outbox/buffer or pause the operation; do not silently drop required evidence. |
| **Backup / restore** | Backup fails integrity check or decryption key is unavailable | Do not restore corrupted/invalid data without verification; report status and use a trusted recovery procedure. |

The fail secure principle still involves **trade-offs with availability**. For instance, blocking every command as soon as the quota service fails could trigger a widespread outage. Good design establishes fallback options beforehand that **still enforce mandatory limits**, such as per-account local quotas, cost-based throttling, and isolating high-risk endpoints. Do not improvise during an incident by disabling all controls.

### Special case: permission caching

A previously cached **ALLOW** decision is not inherently valid forever. You must determine:

- Exactly which identity, action, resource, tenant, and conditions is the decision bound to?
- How long is it valid, and under which policy?
- Does permission revocation require immediate effect?
- How is cache integrity verified, and how is cross-tenant data mixing prevented?
- If cache validity cannot be proven, how does the system handle it?

For highly sensitive permissions requiring immediate revocation, caching authorization grants may not be suitable as a decision source during disconnects. For public data or low-risk functions, a dedicated degradation plan may be built provided relevant constraints are preserved.

## 7. Designing error responses and recoverability

Fail secure does not mean returning a generic message for every error. Situations must be distinguishable so users and operations can act appropriately.

| State | Illustrative HTTP code | User-facing response | System meaning |
|---|---|---|---|
| Unauthenticated | 401 | "Sign-in is required to perform this action." | No valid identity. |
| Authenticated but denied permission | 403 | "You do not have permission to perform this action." | Policy returned a trustworthy denial. |
| Invalid input | 400 | "The request data is invalid." | Do not proceed with malformed input; do not expose internal details. |
| Authorization verification service unavailable | 503 | "Unable to process right now, please try again." | Do not infer ALLOW or DENY; emit an operational alert. |
| System is rate-limiting load | 429 | "Request limit exceeded; please try again later." | Rate limiting may trigger for legitimate traffic or abuse. |
| Write outcome unknown due to network error | Depends on API and contract | "Verifying transaction status." | Do not blindly repeat the write operation; look up by idempotency key or transaction ID. |

**HTTP codes are examples only**, depending on the API contract and error modeling. Avoid responses that reveal whether a sensitive resource or account exists; some APIs intentionally return the same error message for multiple cases to prevent enumeration.

To improve availability without abandoning security principles:

1. **Bounded timeouts and retries:** avoid infinite hangs; use backoff and jitter; retry only safe or idempotent operations.
2. **Tested redundancy:** multiple instances for critical authentication/authorization components; test failover paths and policy-change conditions.
3. **Circuit breakers and bulkheads:** isolate dependency failures so other parts of the system continue serving.
4. **Intentional degraded mode:** allow pre-evaluated public features or non-sensitive status reads; pause tasks requiring unavailable controls.
5. **Observability and incident handling:** track **INDETERMINATE** rates, authorization timeouts, KMS errors, rollbacks, and audit events; maintain recovery runbooks rather than fixing issues by removing checks.

### Fail secure when a request times out after committing

An important failure lies not in authorization checks, but in **result determinability**. For example, the server committed a transaction successfully, yet the network dropped before the response was returned. If the client retries and the API executes a second transaction, data is duplicated.

For monetary or ordering operations, use an idempotency key bound to the actor and request payload; store state in a reliable transaction; have retries look up the previous result rather than creating a new action. When unsure whether a commit occurred, the system should surface a "verifying" state or query the authoritative source instead of declaring failure and automatically repeating the write.

## 8. Common implementation mistakes

### 8.1. "Catch all exceptions and let it pass"

~~~python
try:
    allowed = authorize(user, resource)
except Exception:
    allowed = True  # Wrong: any error becomes allowed
~~~

This is a dangerous **fail open** at the authorization boundary. The right approach is not executing the operation without a trustworthy authorization result, while classifying the error for operations to handle.

### 8.2. Using admin privileges to "fix errors"

When an application account loses DB access, switching to an admin account for all requests expands privileges and the blast radius of bugs or compromises. Fix the underlying permission configuration, follow a governed credential rotation process, and restrict recovery account privileges.

### 8.3. Returning full exception details

Error messages containing SQL statements, tokens, host details, or personal data can turn an incident into a data breach. Use stable error codes and a correlation ID in responses; log entries must also mask secrets, restrict viewers, and enforce appropriate retention periods.

### 8.4. Checking permissions at a stale point in time

A job is created when the user holds permission, yet runs hours later or issues a download URL after permissions have been revoked. Fail secure must define when and under what conditions permissions are re-verified, as well as how data in temporary storage is protected.

### 8.5. Recovering with unverified data

Lagged replicas, tampered backups, or stale cache states can cause a system to return wrong data even after a service "comes back up." Safe recovery requires verifying integrity, business consistency, and permission validity before resuming normal operation.

## 9. Process for applying fail secure in architecture reviews

Before deploying a feature, you can follow this process:

**Step 1 — Identify assets, functions, and security invariants.** List sensitive data, state-changing operations, and permitted actors; express mandatory conditions as testable statements.

**Step 2 — Map data flows and trust boundaries.** Identify the client, gateway, policy service, workers, DB, KMS, caches, and storage systems. Every boundary requires authentication and validation matching the appropriate trust level.

**Step 3 — Analyze failure states.** Examine timeouts, unreachability, malformed responses, stale results, partial failures, post-commit crashes, missing configuration, and overload. Never assume dependencies simply return ALLOW or DENY normally.

**Step 4 — Specify safe behavior for each failure.** State whether an operation will be rejected, paused, rolled back, placed into an intermediate state, or continued under a pre-evaluated degraded mode. Distinguish public data from sensitive data.

**Step 5 — Increase fault tolerance without increasing privilege.** Component redundancy, query optimization, quotas, bounded caching, safe retry mechanisms, outbox, and idempotency. If emergency access exists, design its permissions, conditions, monitoring, and auditing upfront.

**Step 6 — Test and monitor.** Inject faults at each exact point; verify final state, actual granted permissions, error messages, logs, retry behavior, and recovery time.

A minimal decision table to include in design documentation:

| Failed component | Invariant to preserve | Behavior on failure | Recovery plan | Test evidence |
|---|---|---|---|---|
| Policy service timeout | Never grant permission without verification | Halt sensitive operation, return transient error | Failover, bounded retry | No job created when authorization check returns no result |
| KMS unresponsive | Never decrypt or store plaintext outside policy | Pause processing of data needing keys | KMS recovery, governed backup keys | No plaintext returned and no unencrypted copies written |
| Database loses connection mid-transaction | Never write partial or duplicate data | Roll back if uncommitted; check state if outcome unknown | Idempotent retry, reconciliation | Balances and transaction logs stay consistent |
| Export queue full | Never mix tenants, never congest core system | Reject new job creation or enqueue with quotas | Load shedding, worker scaling | Critical APIs continue meeting service objectives |

## 10. Testing fail secure with fault injection

A normal passing test does not prove fail secure. You must **actively inject failures** at dependencies and timing points that could break security constraints.

| Test scenario | Action performed | Passing criteria |
|---|---|---|
| Policy timeout | Block authorization service responses during export API call | No job or sensitive data created/disclosed; transient error and monitoring signal emitted. |
| Invalid token | Alter signature or use an expired token | Protected request is not executed, even when cache holds user data. |
| Missing configuration | Delete a mandatory rule in test environment | No broad-privilege default used; error detected and affected feature halted. |
| Failure after a write step | Drop connection at points before and after commit | Data does not end up in a corrupted state; retries do not duplicate transactions. |
| Permission revoked mid-job | Revoke permission after request acceptance but before file download | Revocation policy enforced; no unauthorized download granted. |
| KMS unavailable | Block access to key service | Ciphertext verification is not skipped; plaintext is not written as fallback. |
| Audit pipeline failure | Block mandatory audit log sink | Trace is durably persisted per policy or sensitive operation does not proceed. |
| Concurrent overload | Generate high load and fail the quota service | Protective limits remain active; system does not degrade into unrestricted access. |

During testing, **simultaneously** observe: whether data leaks, whether unauthorized tasks execute, whether state stays consistent, whether error messages leak info, whether monitoring detects accurately, and whether recovery paths cause side effects.

Useful metrics include authorization verification failure rate, count of sensitive actions occurring while the policy service is unavailable (target is 0 if policy mandates online checks), recovery time, count of transactions needing reconciliation, and count of errors containing sensitive data.

## 11. Self-check questions

1. When the authentication service is unresponsive, should an admin API allow configuration changes assuming the user "already logged in earlier"? Why?
2. A public page and a customer profile page both depend on the identity service. If this service fails, must both be shut down? Which boundaries need to be designed?
3. Does fail closed always mean fail secure? Consider a fire emergency exit door system.
4. Why can a timeout right after committing a transaction break integrity if you only retry normally?
5. How can availability be maintained when the authorization engine goes down temporarily without switching to default permission grants?
6. If an authorization rule is missing in a configuration file, should the application start with general admin permissions or disable the affected feature? Which conditions should be documented upfront?
7. An export job was accepted while the user still had permission, but permission was revoked before the file finished. What must the system verify before allowing the download?

**Conclusion:** **Fail secure** is a way of designing systems so that errors, timeouts, unavailable dependencies, or uncertain states **do not turn into security violations**. For access control, this commonly manifests as not granting access without a verified result; for data and transactions, it means preserving integrity, protecting confidentiality, and providing a reliable recovery path. Applying this principle across trust boundaries, default configurations, authorization, error flows, and tests helps systems remain protected even when full functionality cannot be completed.
