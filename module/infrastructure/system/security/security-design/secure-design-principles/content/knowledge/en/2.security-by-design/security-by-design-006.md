# Designing to Minimize Impact When Failures Occur

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **preventing failures** from **limiting consequences once a failure has occurred**, and determine the *blast radius* of an incident.
2. Choose **fail securely** responses for security-critical operations without equating every case with halting the entire system.
3. Use least privilege, component and data isolation, defense in depth, resource limits, and redundancy to contain cascading failures.
4. Design degraded functional states, recovery, event logging, and failure testing across trust boundaries.
5. Evaluate trade-offs among confidentiality, integrity, and availability **before deployment**.

## 1. Why Design for Failure Scenarios?

In **Security by Design**, a secure system must assume failures will occur: software has bugs, configurations can be wrong, networks can slow down or drop connections, humans can make operational mistakes, access credentials can leak, and a component can be successfully compromised.

A realistic goal cannot be "never have failures." The goals are:

- **Prevention:** reduce the likelihood of a bug or attack succeeding.
- **Containment:** when one part fails, stop the failure from escalating into a system-wide security compromise.
- **Detection:** recognize the incident early enough and preserve evidence for investigation.
- **Recovery:** return the system to a safe, controlled state without introducing new vulnerabilities during remediation.

For example, a multi-tenant document storage system might encounter a bug in its file preview processor. A poor design might let that process use a full-privilege database account, access documents across all organizations, and store secrets alongside the main API. If the process is compromised, a flaw in a minor feature can turn into a platform-wide incident.

A good design grants the process only the permissions needed for the assigned file, limits resources and networking, keeps sensitive secrets separate, logs access trails, and allows stopping that process independently. When a failure occurs, the system may lose preview functionality temporarily while still protecting documents and other features.

> **Core mindset:** Do not only ask "how do we prevent this component from breaking?", also ask "if it breaks or is compromised, how far can the worst case spread, for how long, and through which paths?".

## 2. Understanding Blast Radius Correctly

*Blast radius* is the scope of users, data, services, and operations that can be affected by an incident. This scope is not a single number; at least four dimensions must be examined:

| Impact Dimension | Question to Answer | Example |
| --- | --- | --- |
| **Data** | How much data can the incident read, modify, delete, or expose? | One file of one customer, or the entire document store? |
| **Privileges** | What do the exposed permissions allow? | Only reading temporary files, or creating new admin accounts? |
| **Dependencies** | How many other systems depend on the failing component? | Only image previews, or login, payments, and reporting too? |
| **Duration** | How long can the incident persist and how long does it take to isolate and recover? | A task that self-terminates after 5 minutes, or a perpetual key? |

A service account with narrow permissions, short-lived tokens, and network access to only one service has a smaller blast radius than a shared admin account with long-lived keys. Similarly, partitioning data by organization or processing zone can help contain incidents if access control checkpoints are also properly enforced.

Never assess blast radius solely from a server diagram. Two separately running services can still share a database, secret keys, admin accounts, or deployment mechanisms. **Shared dependencies** can turn a localized fault into a cascading failure.

## 3. Three Things That Must Be Protected When Failures Occur

Failure responses must be decided based on assets and impact across the three security properties:

| Property | When a failure occurs, what must be avoided? | Appropriate Design Behavior |
| --- | --- | --- |
| **Confidentiality** | Returning data to unauthorized callers; leaking tokens or internal details in error messages | Deny unverified access, limit returned fields, protect logs |
| **Integrity** | Writing data when authorization or validity is uncertain; executing a transaction twice | Check permissions before writing, atomic transactions/conditions, idempotency keys |
| **Availability** | One service failing exhausts resources and halts the entire system | Resource isolation, load limiting, timeouts, redundancy, and approved degraded modes |

Properties can conflict. For example, the authorization service does not respond: continuing to allow document downloads preserves user experience but creates data exposure risk; denying access protects confidentiality but reduces availability. A good design **pre-defines how to handle failures by operation type**, rather than leaving each developer to decide while writing a `catch` block.

## 4. Architectural Principles for Containing Failures

### 4.1. Fail Securely: Failure Must Not Turn into Granted Access

When identity, signatures, access permissions, integrity, or state cannot be verified for a sensitive operation, the system must transition to a state that **does not grant access** for that operation.

- **Right:** the authorization service returns "indeterminate" or times out, so the data export request is denied in a controlled manner.
- **Wrong:** code catches all exceptions and returns `true` for `isAllowed` so as "not to impact users."
- **Right:** decryption key is unavailable, so return a temporary error and record an appropriate event.
- **Wrong:** when decryption fails, fall back to reading an unencrypted copy sitting in a public folder.

This concept is often related to *fail closed*, yet it does not mean every error must shut down the entire application. A public help page can continue serving when the document authorization service fails, because it does not require private data access decisions. Functions must be classified and given distinct responses per category.

### 4.2. Least Privilege: Lock Down the Scope of Exposed Permissions

Each service, job, operator, and token should hold narrow permissions by **resource, action, organization scope, and time**.

A document conversion job does not need permissions to read every file, alter sharing policies, or access the admin key store. If the job only receives permission to read one input file and write one output result, a failing or compromised job has a far more limited impact.

Least privilege must be enforced where data is used, not merely based on UI or role names. Internal identities, background jobs, and webhooks also need authentication and authorization.

### 4.3. Secure by Default: Missing Config Must Not Expand Access

Newly created resources should start in a private state. Policies with missing fields, missing roles, or failed loads must never be interpreted as "allow all." Newly deployed services should not open admin ports or enable debug modes containing secrets by default.

Secure by default also applies to **recovery paths**: standby environments, recovery tools, and emergency procedures must be protected by auditable access controls.

### 4.4. Defense in Depth: Do Not Rely on a Single Gate

For a document view request, multiple independent layers can include: user authentication, document-level authorization checks, organization-scoped queries, least-privilege DB accounts, data encryption, and audit logging.

If the gateway accidentally skips a check, the service's authorization layer still works. If a service is compromised, restricted DB accounts and data partitioning limit damage. However, layers sharing an absolute admin key or sharing the same flawed validation logic do not create genuine independent defense.

### 4.5. Fault Isolation: Do Not Let a Weak Component Break Everything

Isolation can happen at many levels: accounts and permissions, networking, processes, containers, data zones, CPU/RAM resources, queues, quotas, and deployment paths. The **bulkhead** pattern partitions resources so when one group of tasks exhausts its allocation, remaining groups can still operate.

For example: CPU-intensive document processing should have its own worker pool and quotas, rather than sharing full processing capacity with authentication APIs or lookup APIs. One customer submitting massive file volumes must not consume all concurrent task slots across all customers.

### 4.6. Reduce Attack Surface and Exposure Window

Unnecessary access paths are opportunities for failures to spread. Remove legacy endpoints, public admin ports, shared accounts, unneeded data copies, overly long-lived tokens, and broad network access. Once an incident occurs, these limits reduce an attacker's ability to move laterally to other components.

## 5. Designing Trust Boundaries So Failures Do Not Propagate

Suppose a SaaS platform receives files, stores documents per organization (*tenant*), and processes previews asynchronously:

```mermaid
flowchart LR
    U["User / browser"]
    G["API Gateway"]
    A["Document API<br/>auth and authorization"]
    Q[("Job queue")]
    W["Preview Worker<br/>restricted permissions and resources"]
    D[("Document store<br/>isolated by tenant")]
    R[("Preview result store")]
    DLQ[("Dead-letter queue<br/>restricted access")]
    O["Monitoring and alerting"]

    U -->|"HTTPS: untrusted data"| G
    G -->|"Verified identity context"| A
    A -->|"Read/write with permission checks"| D
    A -->|"Job specifies tenant, document, required scopes"| Q
    Q -->|"Pull bounded job"| W
    W -->|"Read only granted document"| D
    W -->|"Write result in proper scope"| R
    W -.->|"Failures past retry threshold"| DLQ
    A -.-> O
    W -.-> O
```

In this diagram, the following boundaries must be treated as **trust boundaries**:

1. **Browser → API:** clients can alter parameters, document IDs, or `tenantId`. The API uses only identity and organization scope taken from server-verified information.
2. **API → queue:** a message does not automatically become trustworthy just because it comes from an internal queue. The worker must verify validity, authorization context, and resource limits before executing.
3. **Worker → data store:** the worker uses its own identity and permissions. It must not have admin rights over the entire store unless there is a specifically evaluated and controlled justification.
4. **Error handling components → operational systems:** logs, dead-letter queues, and crash dumps may contain sensitive data; they must have appropriate access controls, retention limits, and handling procedures.

**Key takeaway:** "running inside a private network" is not proof that a request has been authenticated or authorized. Network boundaries are only one layer in the architecture.

## 6. Failing Dependencies: Safe Responses by Type

Before deployment, list critical dependencies and clearly decide **what the system does when a dependency is slow, returns errors, returns malformed data, or is no longer trustworthy**.

| Component or Incident | Design Response | Consequence to Avoid |
| --- | --- | --- |
| **Authentication service unavailable** | Reject new sessions that cannot be authenticated; keep existing sessions only if still valid per defined policy | Skipping authentication or trusting unverifiable tokens |
| **Authorization service times out** | Disallow sensitive operations without a valid decision; return an appropriate temporary error | Turning an error into `allow` |
| **Key store / encryption fails** | Halt operations requiring the key; protect data and report an error | Writing unencrypted data as a "temporary workaround" |
| **Database loses connection mid-transaction** | Never guess whether the transaction succeeded; verify state using an immutable identifier before retrying | Duplicate writes or false success notifications |
| **Worker fails repeatedly on a file** | Cap retries, isolate the job, send to a controlled dead-letter queue | Failing job exhausts all resources |
| **External service is slow or returns bad data** | Timeouts, concurrency limits, input validation, and circuit breakers where appropriate | Cascading failures across all internal services |
| **Audit system fails** | For actions requiring mandatory audit evidence: deny or buffer events in a pre-designed durable mechanism | Continuing sensitive operations while losing the audit trail |
| **Abnormal overload from one tenant** | Rate limits, quotas, and concurrency caps per tenant | One tenant disrupts all tenants |

Do not copy one pattern verbatim for every product. Payments, healthcare records, and public content pages have different confidentiality, integrity, and availability requirements. Each response must have a **policy, decision owner, and tests**.

### 6.1. Timeouts, Retries, Circuit Breakers, and Bulkheads

These techniques contain cascading failures in distributed systems:

- **Timeouts:** every critical network call needs a wait limit; one request must not hang indefinitely because a dependency stops responding.
- **Bounded retries:** retry only potentially transient errors; use backoff and jitter, cap total attempts or duration, and avoid overloading an already struggling system further.
- **Circuit breakers:** temporarily stop calling a heavily failing dependency, allowing the system to fail fast and recover under control. A circuit breaker is not an authorization mechanism.
- **Bulkheads/quotas:** separate connection pools, workers, queues, or concurrency caps by workload type/tenant.
- **Backpressure:** when receiving work faster than processing capacity, deliberately reject or defer to avoid memory exhaustion and starving other services.

An API with a 2-second timeout that automatically retries indefinitely across three service tiers can still trigger a cascading failure. You must design an **end-to-end retry budget** and observe real load. Limit values should be chosen based on dependency characteristics, operation criticality, and load testing.

### 6.2. Idempotency Prevents Harm During Recovery

After a timeout, the caller may not know whether the receiver finished processing. Resending a "create payment" or "grant permission" command can double the side effect if not designed properly.

An operation can use an **idempotency key** to associate multiple attempts with the same business request. The server stores the result/progress under the key and valid scope, ensures atomic handling where required, and returns the corresponding outcome when the request arrives again.

An idempotency key does not replace authorization, does not prevent race conditions on its own, and requires proper expiration and identifier scoping. It is part of safe recovery design, especially for critical write operations.

### 6.3. Graceful Degradation Must Not Break Security Boundaries

*Graceful degradation* means maintaining capabilities that remain safe when part of the system is unavailable. Examples:

- File preview service fails: still allow downloading the original **if the user passes valid authorization checks**, temporarily hiding previews.
- Content recommendation service fails: disable recommendations while keeping core features running.
- Document authorization fails: may continue serving verified public content, but never grant new permissions or allow reading unverified private documents.

Never use expired cached permission data as an "emergency rescue exception" if policy requires current permissions. Caching can be part of an availability architecture, but freshness, revocation conditions, signatures, and scope must be defined upfront.

## 7. Implementation Pattern: Grant Access Only on an Explicit Decision

Suppose an API allows exporting documents belonging to an organization. The authorization service can return one of three states: `ALLOW`, `DENY`, or `INDETERMINATE` (insufficient info / unable to decide).

The following TypeScript is **pseudocode illustrating an architectural decision point**, not a library ready for production:

```ts
type Decision = "ALLOW" | "DENY" | "INDETERMINATE";

type VerifiedPrincipal = {
  userId: string;
  tenantId: string; // Derived from server-verified identity
};

async function exportDocument(
  principal: VerifiedPrincipal,
  documentId: string
): Promise<ExportResult> {
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  // Lookups always bind the organization directly at the data layer.
  const document = await documentRepository.findByIdAndTenant(
    documentId,
    principal.tenantId
  );
  if (!document) {
    throw new NotFoundError();
  }

  let decision: Decision;
  try {
    decision = await authorizationService.check({
      subject: principal.userId,
      action: "document:export",
      resource: document.id,
      tenantId: principal.tenantId
    }); // Client must configure proper timeouts and retry budgets.
  } catch (error) {
    // Dependency failure must never turn into access permission.
    recordAuthorizationDependencyFailure(error);
    throw new ServiceUnavailableError();
  }

  if (decision === "DENY") {
    throw new ForbiddenError();
  }
  if (decision !== "ALLOW") {
    // Includes INDETERMINATE or any unexpected protocol outcome.
    throw new ServiceUnavailableError();
  }

  return exportService.exportAuthorizedDocument(document, principal);
}
```

In this example, authorization is enforced via an **explicit `ALLOW` value**. When the dependency fails, the system does not accidentally open access. Still, a real implementation must also ensure:

- `VerifiedPrincipal` context is created after verifying the token/session, never from client-submitted data.
- Data stores and export services continue enforcing scope and cannot be bypassed via another endpoint.
- If permissions can be revoked during a long-running job, the design specifies when to re-check and how long decisions remain valid.
- Denial/error events are logged under control; tokens, keys, or document contents are never logged.
- Prevent failed calls from leaving resources, temporary files, or memory unreleased.

**Dangerous anti-pattern:**

```ts
// Wrong: fail-open when the authorization service fails.
async function unsafeCanExport(input: CheckInput): Promise<boolean> {
  try {
    return await authorizationService.canExport(input);
  } catch {
    return true;
  }
}
```

In this design, an attacker can exploit an overload period or dependency outage to access unauthorized resources. Error handling must be treated as part of **security policy**, not merely exception-catching mechanics.

## 8. End-to-End Scenario: Compromised File-Processing Worker

### Context

A multi-organization document storage platform generates PDF previews. The API pushes jobs onto a queue, and a worker reads the source file, renders preview images, and stores the results.

Suppose a malicious input file exploits a bug in the PDF processing library, giving an attacker control of the worker. Compare two architectures:

| Decision | Failure-Spreading Design | Impact-Containing Design |
| --- | --- | --- |
| Worker identity | Shares admin account with API | Dedicated identity with task-restricted permissions |
| Data permissions | Reads all files and modifies all metadata | Reads only the assigned file, writes results to proper scope |
| Network | Unrestricted access to database and internal services | Network policy allows only required destinations |
| Resources | Worker shares CPU/memory with main API | Dedicated processing pool, quotas, and execution time limits |
| Secrets | System-wide keys in worker environment variables | No unnecessary secrets provisioned; secrets scoped with clear lifecycles |
| Repeated failures | Infinite retries on the same file | Bounded retries, job isolation, and investigation via dead-letter queue |
| Detection | Logs only "job failed" | Monitors anomalous errors, out-of-scope access, quotas, and security events |

### Progression When the Design Isolates Failures

1. The compromised worker can affect the specific resources it is authorized to handle, yet its access to other documents is restricted.
2. Network and identity limits reduce the ability to reach admin services, key stores, or unrelated tenants.
3. Quotas and timeouts prevent the process from consuming all CPU/memory. Main APIs retain spare capacity.
4. Alerts from anomalous behavior let operations stop just that worker group, revoke credentials, and block the affected job class.
5. Legitimate jobs can be reprocessed once the environment is patched and verified, relying on job state and proper anti-duplication rules.

This design does not claim a compromised worker "can do no harm." It reduces **reach, propagation speed, and exposure duration**, while clarifying how to detect and recover.

### Critical Question

If the worker is allowed to directly call an API holding a system-wide admin key, is running it in a separate container enough isolation? **No**: process boundaries exist, yet application-layer access permissions remain overly broad. Network, identity, data, secret, and privilege boundaries must all be checked together.

## 9. Safe Recovery: Do Not Turn Rescue Measures into Vulnerabilities

A fault-tolerant architecture must have prepared recovery paths:

1. **Detection:** alert on anomalous behavior, authorization error counts, timeout rates, queue backlogs, resource usage, and out-of-scope access attempts.
2. **Containment:** pause the affected feature, throttle the tenant/job, revoke exposed tokens or sessions, tighten network permissions; have clear authority and runbooks.
3. **Evidence preservation:** capture needed events and protect logs, without over-collecting secrets or personal data.
4. **Remediation:** patch the component, rotate keys or credentials, fix configurations, eliminate the root cause.
5. **Recovery:** replay tasks under control, verify integrity and access permissions before reopening the service, and monitor for recurrence.
6. **Lessons learned:** update threat models, tests, and architectural decisions if prior assumptions no longer hold.

Distinguish **RTO** (target time to restore service) from **RPO** (maximum acceptable data loss measured in time). Achieving a fast RTO is insufficient if recovery restores from a tampered backup, drops critical events, or widens permissions just to get back online.

Backups are also sensitive assets. They require authorization, protection against unauthorized modification/deletion, and verified restorability. Any "emergency access" procedure must be controlled, time-bound, logged, and revoked after the incident.

## 10. Evaluating Architectural Decisions Before Deployment

To verify whether a design reduces blast radius well enough, construct concrete **failure scenarios**. Each scenario includes: failure source, threatened asset, crossed boundary, expected response, remaining impact, and test evidence.

| Test Scenario | Expected Behavior | Evidence |
| --- | --- | --- |
| Authorization service times out during document export | Do not export document without an allow decision | Integration tests forcing timeouts |
| Document worker attempts to read another tenant | Cannot read outside granted permission scope | Permission tests and account config checks |
| One tenant floods failing jobs | Does not paralyze APIs/workers for other tenants | Load tests, quotas, and concurrency caps |
| Resending a write request after timeout | Does not create unintended duplicate business actions | Retry and idempotency tests |
| Unauthorized access to logs or dead-letter queue | Does not leak secrets or full sensitive contents | Log format review, access permissions, and retention |
| Preview worker is stopped | Core functions keep operating within safe bounds | Fault-isolation and recovery drills |
| Using backups to restore | Post-restore data and permissions are verified | Restore drills and integrity checks |

Steps to take before deployment:

1. **Draw data flows and trust boundaries:** specify exactly who calls whom, under which identity, with what data and permissions.
2. **Build threat models and failure assumptions:** consider accidental bugs, disconnected dependencies, misconfigurations, and compromised components.
3. **Estimate blast radius:** across data, privileges, tenants, services, and duration.
4. **Choose containment measures:** secure defaults, authorization, isolation, quotas, network limits, layered defenses.
5. **Define failure behavior and recovery paths:** specify which operations are denied, which continue safely, and who holds recovery authority.
6. **Document and verify:** record decisions in ADRs or design docs; add integration tests, fault injection, and operational testing.

### Sample Architecture Decision Record (ADR)

```text
ADR-012: Isolate the document preview generation service

Context:
- Workers process user-uploaded files, risking malicious content.
- Worker failures must not expose other tenants' data or halt the main API.

Decision:
- Use a dedicated identity and least-privilege access for workers.
- Grant permissions only for the specific document/job; avoid shared admin keys.
- Separate resource pools, enforce timeouts and per-tenant quotas.
- Cap retries; route failing jobs to a controlled dead-letter queue.
- When permissions cannot be verified, do not read/write data.

Trade-offs:
- Increases the number of policies and operational components.
- Users may wait longer when quotas are constrained.

Verification:
- Attempt cross-tenant access and calls to unpermitted services.
- Generate continuous failing jobs, measuring impact on main APIs.
- Drill stopping, revoking permissions, and recovering workers.

Residual risk:
- Data within the specific job assigned to the worker can still be affected;
  complement with monitoring, lifecycle limits, and incident response procedures.
```

### Design Review Checklist

- [ ] Critical assets, actors, and trust boundaries are listed.
- [ ] Scenarios for component failures, overloads, and compromise are described.
- [ ] Every sensitive operation has a defined *fail securely* response.
- [ ] Permissions for every user, service, job, and data account are scoped down.
- [ ] Failures of one tenant/worker/dependency do not exhaust system-wide resources by default.
- [ ] Timeouts, retries, circuit breakers, and quotas are used purposefully with bounds.
- [ ] Caches, fallback paths, and backups do not bypass authorization checks.
- [ ] Anti-duplication mechanisms exist for write operations that may be retried.
- [ ] Logs, temporary data, dead-letter queues, and backups all have access controls.
- [ ] Isolation, permission revocation, and recovery procedures have been drilled.
- [ ] Trade-offs among availability, integrity, confidentiality, and residual risks are documented.

## 11. Scenario Exercise

An online scheduling system has three components: scheduling API, per-organization authorization service, and notification worker. To avoid delays, the development team proposes:

- If the authorization service does not respond, the API still allows creating schedules.
- The notification worker uses an account with permission to modify all schedules.
- When notification delivery fails, the worker retries indefinitely.
- Every organization shares one worker pool with no concurrency limit.

**Tasks:**

1. Identify at least three ways failures can cascade or lead to security compromise.
2. Propose a safe response when the authorization service fails. Specify which operations must be denied and which features may continue.
3. Redesign the notification worker's permissions, retries, and quotas so one organization cannot disrupt others.
4. Write two failure test scenarios with inputs, expected responses, and pass criteria.

**Reference hints:** do not grant schedule creation if policy requires checking and no valid decision is returned; the worker only needs to read minimal info to send notifications and update delivery status, without permission to edit schedules; cap retries and use a dead-letter queue; quotas and separate processing pools prevent cascading failures.

## 12. Self-Check Questions

1. How does *blast radius* differ from probability of failure?
2. Why does a service inside an internal network still need its own identity and permissions?
3. When the authorization service fails, under what circumstances can an application still serve part of its features without violating security?
4. How can infinite retries affect both availability and integrity?
5. How do circuit breakers and bulkheads solve two different problems?
6. Why is a backup not automatically a safe recovery option?
7. How do you verify that a compromised worker cannot arbitrarily read another tenant's data?

**Takeaway:** Designing to minimize impact when failures occur is **security by design** in practice: identify boundaries, narrow privileges, preserve secure defaults, arrange independent defense layers, manage dependency failures, and prepare recovery. By testing each decision against concrete failure scenarios, a team can demonstrate that **a local fault will not easily become a system-wide security incident**.
