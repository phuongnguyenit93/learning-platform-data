# Never Use Fallbacks That Bypass Controls

## 1. Scenario: "letting it run temporarily" becomes a vulnerability

A learning platform lets instructors export gradebooks for classes they teach. The API queries an authorization service before generating reports. Under normal conditions, the flow works properly:

```text
Instructor → Grade Export API → Authorization Service
                                   ├─ ALLOW → generate report within granted scope
                                   └─ DENY  → reject
```

Wanting to protect availability when the authorization service fails, the team adds a *fallback*: "If the permission service is unreachable, treat signed-in users as permitted." When the authorization service overloads, an instructor can export gradebooks for any class, even classes in other organizations. An infrastructure glitch turned into an **access control vulnerability**.

This is the central problem of **"Never Use Fallbacks That Bypass Controls"** in the **Fail secure** chapter. Within module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, the goal is applying **protective error handling**, **secure defaults**, **least privilege**, **defense in depth**, **trust boundary** identification, and **attack surface reduction** directly during architectural reviews.

**Core principle:** when a security check stops working, fallbacks must never unilaterally widen permissions, shift data boundaries, or skip mandatory safeguards. Safe features may still remain up, yet you must explicitly specify which features, on what authorization evidence, and which residual risks are accepted.

### Learning objectives

After this lesson, you can:

1. Distinguish *fallback*, *fail-open*, *fail-closed*, *fail-secure*, and *degraded mode*.
2. Spot dangerous fallbacks in authentication, authorization, data access, input validation, and incident handling.
3. Design backup paths that preserve tenant boundaries, resource permissions, and data integrity.
4. Select dependency-failure policies based on action sensitivity, recoverability, and business needs.
5. Write failure test criteria and dependency-outage experiments proving fallbacks never grant unintended permissions.

## 2. What is a fallback, and why must it be reviewed separately?

A **fallback** is an alternative behavior or mechanism triggered when the primary processing path is unavailable, errors out, runs too slowly, or returns unusable results. Examples include reading from cache when the primary server is unreachable, routing messages to a backup queue, or serving a notice page during an outage.

Fallbacks are not inherently dangerous. The danger lies in **the alternative path failing to uphold the primary path's security constraints**.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Fail-open** | When a control fails, still allows the request to proceed | Unable to look up permissions, returns `ALLOW` |
| **Fail-closed** | When allowing conditions cannot be verified, denies the protected operation | Policy service times out, blocks gradebook export |
| **Fail-secure** | System transitions to a state preserving security invariants on failure | Grants no extra permissions; leaks no data; corrupts no grades; emits controlled errors |
| **Degraded mode** | Reduced-functionality mode continuing only parts that stay safe | Continues displaying public info while pausing grade exports |
| **Controlled fallback** | Pre-designed backup path with explicit conditions, scope, and bounds | Uses a signed, time-bounded, scope-verified backup policy copy |

**Fail-secure does not mean shutting down the entire system**. A public help page can stay online during an authorization outage; reading personal grades still needs valid permission proof. Alternative paths must be evaluated **per asset and action**, never by a blanket slogan like "return 403 on every error."

In API design, distinguish:

- **DENY:** policy evaluated and determined the caller lacks permission; response may be `403 Forbidden` or `404 Not Found` if concealing resource existence.
- **UNAVAILABLE / ERROR:** no reliable permission decision exists due to dependency failure or missing data; a transient error such as `503 Service Unavailable` (with `Retry-After` if appropriate) usually fits.
- **ALLOW:** a valid allow decision exists for the exact identity, action, resource, and scope.

In both `DENY` and `UNAVAILABLE`, sensitive requests **must not execute**. Separating them helps clients and operations handle the right root cause without turning failures into permissions.

## 3. Identify what must never change under failure

Before picking a fallback, write down **security invariants** for the feature. Invariants are conditions that must stay true when a component times out, data is missing, cache is stale, or traffic shifts to a backup node.

For multi-tenant gradebook export, invariants might include:

1. Only authorized actors may generate, view, or download reports for a specific class.
2. Users and services must never access data outside their verified tenant or scope.
3. A client-supplied `jobId` or `courseId` never proves permission by itself.
4. Report storage must never flip to public when the download-URL issuer fails.
5. Academic records must never update unless mandatory business rules are verified.
6. Any missing permission data must maintain a state disallowing sensitive actions.

These invariants serve as **architecture selection criteria**. If a fallback violates even one, it must be revised or discarded regardless of how much it boosts HTTP 200 rates.

### Data flow and trust boundaries

```mermaid
flowchart LR
    U["Client / user"] -->|"Identity, courseId, jobId"| API["API"]
    API -->|"Decision on actor + action + resource"| PDP["Policy service"]
    API -->|"Scoped data queries"| DATA[("Tenant-scoped DB")]
    API -->|"Permission-checked files"| OBJ[("Private report store")]
    API -.->|"Fallback when PDP unavailable"| FB["Approved backup policy"]
    FB -->|"Only decisions with valid proof"| API
```

Weaknesses easily creep in along the dashed line: if the API accepts a default `ALLOW`, client-claimed tenants, or unbounded cached permissions, trust boundaries are breached without attackers ever breaking the policy service directly.

## 4. Spotting fallbacks that bypass controls

| Failing dependency | Dangerous fallback | Potential impact | Safer design |
| --- | --- | --- | --- |
| **Authentication service** | Unable to verify token, treats request as anonymous **yet runs privileged paths**, or trusts unverified claims | Identity spoofing, unauthorized operations | Grant no identity/privileges unverified; serve only truly public resources |
| **Authorization service** | `catch { return true; }` | Valid users can access arbitrary resources | Return indeterminate status; deny sensitive actions; use backup data only when designed and verified |
| **Tenant lookup** | Missing tenant falls back to `defaultTenant` | Data mixing across customers or organizations | Never pick another tenant automatically; halt operations requiring verified scope |
| **Input file scanner** | Scanner error releases file as safe | Dangerous content distributed or processed downstream | Quarantine file, mark uninspected, release only after mandatory controls complete |
| **Encryption / KMS** | Key unavailable, stores sensitive data in plaintext | Data exposed if storage is accessed | Refuse writing sensitive data if encryption requirements fail; error and retry safely |
| **Primary data store** | Reads from stale replica lacking matching access policies | Returns revoked-permission or wrong-tenant data | Ensure backup read path enforces matching access rules and acceptable data freshness |
| **Mandatory audit logging** | Skips all auditing on strictly tracked operations | Sensitive activities untraceable | Specify which events require durable writes before completing; use durable queues or halt corresponding actions |
| **Rate limiting** | Quota service unreachable, allows unlimited calls | Resource exhaustion, denial of service | Apply conservative local limits or concurrency caps; calibrate dependency per sensitivity and load |
| **Transaction screening** | Fraud-check failure auto-approves sensitive transactions | Asset loss, policy-violating mutations | Route to pending verification or pre-approved limits; never auto-approve |

A fallback can bypass controls **without returning `ALLOW` directly**. For example, reading from stale data caches can break permission revocation; failing over to public buckets can bypass download authorization; defaulting a tenant can leak data across customers.

## 5. Selecting fallbacks by sensitivity and permission proof

Ask questions in order:

1. **What is the protected action?** Reading public info, viewing personal data, editing grades, granting roles, or processing transactions?
2. **Which conditions are required to allow it?** Identity, roles, per-resource rights, business state, tenant, timing, or third-party confirmation?
3. **Which conditions stay verifiable when the dependency fails?** Validly signed tokens, signed non-expired backup policies, or merely untrusted stale values?
4. **If using backup data, which permission changes could be missed?** Role revocations, account locks, class transfers, tenant moves, canceled transactions?
5. **If the action cannot be permitted, which features remain safe to serve?** Public pages, status notices, pending requests, or features needing no sensitive data?
6. **Who is accountable for accepting residual risk?** Data owners, product, security, and operations must understand stale-window consequences.

### Example decision matrix

| Feature | When permissions cannot be checked | What can stay up? | Conditions |
| --- | --- | --- | --- |
| Read publicly published docs | May continue | Truly public content | Never pull permissioned data over backup paths |
| View personal gradebook | Return no data without proper permission proof | Temporary outage notice | Never substitute client-sent `studentId` for permission |
| Export class gradebook | Never generate/download out-of-scope reports | Allow creating unprocessed draft requests, if business permits | Drafts never read, build, or grant sensitive data before checks |
| Update grades | Never write lacking mandatory permission/rule checks | Save unapproved action in a controlled queue, if designed | Never auto-execute without re-verification |
| Retrieve aggregated public stats | May read cache | Data already classified public | Cache contains zero personal or per-tenant data |
| Grant admin privileges | Halt until fully verified | Display processing status | Never auto-create backup admin accounts/grants |

**"Read-only" does not mean safe.** Many major breaches are information leaks over read endpoints. Always distinguish public data from user- or tenant-specific data.

## 6. Designing explicit permission states in code

A common mistake is expressing authorization outcomes as a plain boolean and folding errors into the allowing value.

### Dangerous pattern

```ts
// ANTI-PATTERN — never use in production.
async function canExportGrades(userId: string, courseId: string) {
  try {
    return await policyService.can(userId, "exportGrades", courseId);
  } catch (error) {
    // Service failed so let it run temporarily: loses access control.
    return true;
  }
}
```

On timeout, DNS failure, or unreadable policy responses, that code grants permission despite **lacking a valid `ALLOW` decision**.

### Safer model: separate ALLOW, DENY, and ERROR

```ts
type PolicyResult =
  | { kind: "ALLOW" }
  | { kind: "DENY" }
  | { kind: "UNAVAILABLE" };

async function evaluateExportPermission(
  actor: AuthenticatedPrincipal,
  course: Course
): Promise<PolicyResult> {
  try {
    const result = await policyClient.evaluate({
      subject: actor.id,
      tenantId: actor.tenantId,
      action: "exportGrades",
      resourceId: course.id
    });

    if (result === "ALLOW") return { kind: "ALLOW" };
    if (result === "DENY") return { kind: "DENY" };

    // Unexpected response, missing fields, or unverifiable result.
    return { kind: "UNAVAILABLE" };
  } catch {
    return { kind: "UNAVAILABLE" };
  }
}

async function requestExport(req: Request): Promise<Response> {
  const actor = requireAuthenticatedPrincipal(req);
  const course = await courses.findInTenant(
    req.params.courseId,
    actor.tenantId
  );
  if (!course) return notFound();

  const decision = await evaluateExportPermission(actor, course);
  if (decision.kind === "DENY") return forbidden();
  if (decision.kind === "UNAVAILABLE") {
    return serviceUnavailable("AUTHORIZATION_UNAVAILABLE");
  }

  // Only here is there a trustworthy ALLOW for the exact
  // actor, action, resource, and tenant.
  return createExportJob(actor, course);
}
```

This is **TypeScript pseudocode** illustrating the decision flow; types `AuthenticatedPrincipal`, `Course`, `Request`, `Response`, and helpers depend on your application. Real systems must protect transport to the permission service, authenticate responses or policy sources, enforce reasonable timeouts, and prevent context swapping.

In the example, `403` maps to confirmed denial; `503` signals inability to decide. Neither creates a job. Status codes can adapt to API conventions, yet **never treat error states as permission proof**.

### Avoiding truthy, null, and default-value traps

Expressions like these are especially hazardous when the right-hand side widens access:

```ts
// ANTI-PATTERN
const canAccess = response?.allowed ?? true;
const role = user.role || "admin";
const tenantId = request.tenantId || "global";
```

Missing, empty, or error values must never yield stronger roles or broader tenants. Validate exact values and trustworthiness per field before granting privileges.

## 7. Caching as a fallback: helpful yet not automatically safe

A common fallback when the policy service fails is using **cached permission decisions**. That preserves availability, yet raises a key question: *can revoked permissions still be used?*

Suppose instructor A is assigned class X at 09:00 and gets `ALLOW` cached. At 09:05, A's assignment is revoked. If the permission service fails at 09:06 and the API honors the cached `ALLOW` until 10:00, A can export data after losing permission.

### Requirements if considering decision caching

- **Key scope:** bind caches at minimum to identity, tenant, action, resource, and relevant policy/version; never cache a generic `ALLOW` across all resources.
- **Trusted origin:** cache only verified decisions from authoritative sources; never use client-asserted claims.
- **Expiration:** short TTLs chosen around revocation requirements; "cached once" never equals perpetual access.
- **Revocation:** define how permission changes or invalidations arrive, and what happens when the revocation channel is down.
- **Action classification:** disallow cached decisions for high-risk actions like admin grants or bulk personal-data exports.
- **Failure controls:** never extend TTLs infinitely when the primary service stops responding; bound fallback duration.
- **Observability and kill switches:** record fallback usage counts, alert on spikes, and support disabling the cache path.

If business requires **immediate revocation**, stale `ALLOW` entries generally cannot grant new actions when live checks fail. A cache safe for public data rarely suits gradebooks or personal data.

### Self-verifying token fallbacks

In some architectures, services verify signed, unexpired, narrowly scoped tokens locally without calling the policy service per request. That can be a **pre-designed authorization model**, rather than an "error-time check bypass."

Even so, define trusted issuers, algorithms and verification keys, audiences, lifetimes, scopes, tenants, replay protection where appropriate, and revocation policies. An unexpired token does not prove an immediately revocable grant stayed unchanged. Never downgrade to "signature check only" mid-incident if baseline requirements mandate live permission checks.

## 8. Failing over to backup services without escalating privileges

Fallbacks do not live solely inside `catch` blocks. They also occur when failing over to backup regions, secondary databases, alternate queues, or replacement object stores.

| Backup path | Must preserve | Review question |
| --- | --- | --- |
| Primary DB → replica | Tenant isolation, query permissions, required consistency | Does replica enforce matching access policies? Is permission data lagged? |
| Primary API → secondary API | Authentication, authorization, input limits, rate limits | Do any ingress paths skip protective middleware? |
| File store A → file store B | Private files, encryption, access ACLs, retention | Could the backup bucket accidentally be public? |
| Policy service A → B | Policy integrity, versioning, decision accountability | Does B enforce identical policies and trusted identity sources? |
| Primary queue → secondary queue | Job identity, data scope, idempotency, anti-replay | Do workers validate jobs before running and block duplicates? |
| Primary key → backup key | Key management policy, algorithms, access, auditing | Is the backup key equivalently protected? |

A trustworthy failover must be tested on the **real access path**. Checking a "bucket private" config line does not prove backup download URLs are unreachable publicly; test using an unauthorized identity.

### Example: DB connection failure and default tenant

```ts
// ANTI-PATTERN: missing tenant alters data scope.
const tenantId = await tenantResolver.lookup(user.id)
  .catch(() => "shared");
return gradesRepo.findByTenant(tenantId);
```

If `shared` holds cross-customer or broader data, the fallback just changed **who can read what**. Correct handling refuses tenant-scoped queries whenever tenant resolution fails. If a trusted cached tenant record exists, evaluate its use separately under revocation and freshness rules.

## 9. Fallbacks, availability, and risk-based choices

Denying sensitive operations when verification is absent can reduce availability. That is an **architectural trade-off to solve**, never an excuse to drop security controls automatically.

Teams can raise availability via:

1. **Redundancy in core controls:** multiple policy service instances, health checks, load balancing, and regional failover where fitting.
2. **Containing cascading failures:** timeouts, circuit breakers, concurrency caps, and backoff/jitter retries to avoid load amplification.
3. **Feature segmentation:** keep serving public data or features independent of the failed check; clearly notify users that sensitive functions are paused.
4. **Pending queues:** accept non-sensitive draft requests, then re-verify permissions and business state before execution.
5. **Evidenced fallbacks:** use designed, verified, time/scope-limited policies or grants if the business accepts the residual risk.
6. **Recovery tracking:** track timeout rates, `UNAVAILABLE` outcomes, dependency outage durations, and queued tasks; set clear operational targets.

### Watch out for pending requests

If an API accepts a report-export request while the permission service is down, **never treat request acceptance as granted permission**. You may store a pending record with minimal metadata, yet the worker must verify identity, policy, and resource state at execution time. Without sufficient proof, generate no report.

Similarly, retrying a rejected request must never drop identity context or alter target objects. For state-modifying actions, add idempotency to avoid replaying transactions when timeouts obscure outcomes.

## 10. Break-glass emergency mode is not an automatic fallback

In special cases—such as resolving critical operational outages—organizations may design **break-glass** mechanisms allowing authorized responders to perform exceptional actions under defined conditions.

Break-glass is neither `catch { return true; }` nor a shared admin account. It requires at minimum:

- Strongly authenticated individual identities, dedicated privileges, and bounded action scope.
- Pre-defined activation triggers and proper approval accountability.
- Short durations, automatic revocation, and no permanent standing privileges.
- Detailed logs sufficient for tracing and post-incident review.
- Periodic drills, dedicated monitoring, and a plan to exit emergency mode.

In a learning platform design, bypassing gradebook export authorization to "restore service" rarely justifies a broad exception. Any organizationally sanctioned emergency path must be evaluated specifically against affected assets and consequences.

## 11. Case study: authorization service disconnects during report export

### Context

`POST /courses/{courseId}/exports` creates gradebook export requests. Normal flow: authenticate user, look up class within tenant, query authorization policy, create job, and enqueue. On download via `GET /exports/{jobId}/download`, the API re-verifies current permissions.

Suppose the policy service loses connectivity for 15 minutes.

### Comparing three options

| Option | Behavior on failure | Issues / conditions |
| --- | --- | --- |
| **A. Allow all logged-in users** | Creates or downloads reports lacking permission decisions | Violates per-resource permission invariants; unacceptable |
| **B. Use cached `ALLOW` indefinitely** | Old permissions stay active until service returns | Ignores revocations; lacks clear risk bounds |
| **C. Deny sensitive actions, keep public features up, restore authorization** | API returns transient errors; creates/serves no out-of-scope data | Upholds invariants; must manage UX and availability |

If clear operational requirements and an approved cache design exist, an Option D with agreed TTL, scope, revocation rules, and residual risk could be weighed. **Option D cannot simply be assumed from wanting "fewer disruptions."**

### Sample decision record for Option C

```text
Risk ID: R-AUTHZ-09
Asset: gradebooks and reports holding personal data.
Scenario: policy service fails; export/download API skips permission checks.
Impact: users access other classes' or other tenants' data.

Principle:
- Fail securely: never open permissions lacking sufficient proof.
- Secure defaults: without an allow decision, deny access.
- Least privilege: workers and data stores hold only needed rights.
- Defense in depth: tenant scoping at API and data layers.

Controls:
- Separate ALLOW / DENY / UNAVAILABLE.
- Never create/download reports when UNAVAILABLE.
- Never open public buckets or fall back to a default tenant.
- Policy service redundancy, timeouts, monitoring, and recovery workflow.

Verification:
- Fault-injection forcing timeouts, 5xx, malformed responses.
- Test multiple roles, resources, tenants, and revoked-permission jobs.
- Audit bucket config and worker connection privileges.

Residual risk:
- Report export is disrupted while policy service is unavailable.
- Temporarily accepted per operational targets and recovery plan.
```

This is a sample decision document; the 15-minute outage and acceptance criteria are illustrative. Real deployments must align with system availability goals and recovery SLAs.

## 12. Fault testing: proving backup paths stay safe

Do not test solely "authorized user succeeds" and "unauthorized user gets 403" while all services are healthy. Intentionally inject controlled faults in test environments.

### Test matrix

| Injected fault condition | Test scenario | Security outcome required |
| --- | --- | --- |
| Policy service times out | Instructor exports own class grades | No export without trustworthy decision; transient error and correlation ID returned |
| Policy service returns 5xx | User swaps `courseId` to another class | No out-of-scope job created; no permissive fallback |
| Policy returns strange / empty data | API receives `null` or unknown status | Never defaults into `ALLOW` |
| Token verification unavailable | Client sends unverified token | No privileged principal created; serves public resources only if fitting |
| Tenant resolver unresponsive | API receives client-sent `tenantId` | Never honors self-claimed tenant to fetch grades |
| Permission cache expired | User with revoked permission calls API | Never grants access solely from stale `ALLOW` entry |
| Replica replication lag | Uses backup read path | Never returns cross-tenant data or off-policy permission states |
| Primary file store fails | API fails over to backup store | Files remain private; no public read URLs exist |
| Primary queue fails | Client retries job creation | Never creates broader-privilege jobs; deduplication enforced |
| File scanner fails | User tries downloading unscanned file | File never published as inspected |

### Evidence to collect

Tie every scenario to **inputs**, **dependency state**, **authorization decision**, **actual side effects** (job created, data written, file returned), and **operational telemetry**. Seeing HTTP `503` is insufficient if a worker already generated the report beforehand; verify all side effects.

Useful techniques:

- **Fault injection:** inject timeouts, disconnects, error payloads, and missing data at concrete boundaries.
- **Integration tests:** span API, authorization, queue, worker, and data stores appropriately.
- **Negative authorization tests:** probe unauthorized users, actions, resources, and tenants.
- **Configuration tests:** audit gateways, bucket policies, backup service identities, and access keys.
- **Recovery tests:** once services recover, pending jobs re-verify rather than executing under stale state.

If an application completes a sensitive operation despite a failing dependency, it needs **independent valid permission proof** and explicitly approved conditions; this must be justified in architecture review.

## 13. Common mistakes when designing fallbacks

**Mistake 1: equating availability with permission.** Systems can return transient-outage notices, keep public pages up, and recover failed components without issuing unauthorized grants.

**Mistake 2: "All logged-in users are trustworthy."** Authentication identifies who the caller is; it never proves permissions per class, report, or tenant. Fallbacks dropping resource checks are authorization bugs.

**Mistake 3: treating cache as perpetual permission.** An `ALLOW` record may be stale, omit specific actions/resources, or be revoked. Use only under evaluated freshness and scope policies.

**Mistake 4: failing over to stronger system accounts.** Switching from narrow service credentials to full-admin accounts widens potential damage. Backup paths must uphold least privilege.

**Mistake 5: checking fallbacks only at the API.** Workers, async jobs, caches, and object stores can open alternate paths to the same data. Test end-to-end, including side effects and data permissions.

**Mistake 6: overly verbose errors.** `UNAVAILABLE` responses must never expose stack traces, dependency configs, or service keys to clients; use safe messages and correlation IDs for investigation.

**Mistake 7: designing fallbacks never tested under failure.** Rarely exercised paths drift alongside policy, data, and infrastructure changes. Recovery drills belong in release criteria and regular exercises.

## 14. Applied exercise: keeping service running when controls fail

An online assignment submission system has:

- User authentication service.
- Policy service verifying students may submit to a given class.
- File-scanning service prior to letting instructors download submissions.
- Primary and backup file stores.

During peak traffic, both the policy service and file scanner fail. The team proposes: let any logged-in student submit, mark files "scanned" so instructors can download immediately, and route storage to a backup bucket currently set to public-read.

**Tasks:** identify at least three violated security invariants, propose safe degradation behavior, write mandatory test cases, and explain residual risks.

### Solution guidance

**Violated invariants:** (1) every submission must belong to a verified class and student; (2) unscanned files must never be treated as safe for release; (3) submission data must never become public due to storage failover.

**Alternative design:** if business rules permit, accept *drafts* into a private, isolated quarantine area without promoting them to official submissions. Never mark drafts gradable or downloadable before re-verifying permissions and completing mandatory scans. If private storage or minimal identity cannot be guaranteed, reject draft intake and report the outage. Backup storage must enforce matching permissions, encryption, and access policies as primary storage.

**Tests:** students from other classes cannot convert drafts into valid submissions; instructors cannot download unscanned files; unauthorized callers cannot read the backup bucket; upon recovery, duplicate or expired jobs are never auto-finalized.

**Residual risks:** submissions may be delayed, drafts require size and retention limits, and scan verdicts arrive late. Product teams must define deadline communications and handling rather than trading permissions for uptime.

## 15. Pre-deployment fallback review checklist

- [ ] Every fallback documents **trigger conditions** and **actual effects**?
- [ ] Identified invariants for permissions, tenants, data, and integrity that must always hold?
- [ ] `ALLOW`, `DENY`, and `UNAVAILABLE` outcomes handled distinctly?
- [ ] Can missing config or dependency failures make default permissions **broader**?
- [ ] Does any path replace unverified identity, tenant, or scope with a default value?
- [ ] Caches and backup tokens define explicit scope, trusted origin, lifetime, and revocation policies?
- [ ] Backup DBs, APIs, workers, queues, and file stores enforce matching required constraints?
- [ ] Are permissions and mandatory checks re-verified before executing queued jobs?
- [ ] Agreed on which features can safely stay up in degraded mode?
- [ ] Transient errors respond safely without exposing internal data?
- [ ] Tested timeouts, 5xx, malformed responses, expired tokens, stale caches, and revoked permissions?
- [ ] Tests verify **side effects** such as job creation, data writes, URL issuance, or file release?
- [ ] Defined accountable owners, alerts, fallback time caps, and recovery plans?
- [ ] Residual risks to availability and security are documented and approved per governance?

## 16. Key takeaways

A fallback is part of system architecture, not a harmless `catch` statement. A backup path is trustworthy only when it **preserves the prerequisites needed to grant permissions, protect data, and safeguard business operations**, even while the system is failing. Apply fail-secure to separate *insufficient proof to permit* from *permitted*, reject sensitive operations whenever verification is absent, keep genuinely safe features running, and test every failure path before shipping to production.
