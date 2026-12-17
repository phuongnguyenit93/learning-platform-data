# Verifying Isolation

> **Chapter:** Verification  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Orientation:** Apply least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, and attack surface reduction to **verify** architectural decisions before deployment.

## 1. What Is Isolation and Why Must It Be Verified?

**Isolation** is the property ensuring that a subject, trust domain, or object cannot arbitrarily read, modify, control, or exhaust resources belonging to another domain outside authorized interactions. In real systems, domains requiring isolation can be users, tenants, organizations, environments, workloads, processes, namespaces, VMs, networks, data, and cryptographic secrets.

For example, consider an online learning platform serving two schools `school-a` and `school-b`. A student in `school-a` must not read private exams belonging to `school-b`, including by altering URL IDs, querying exports, reading object storage, calling internal APIs, or exploiting caches. Meanwhile, permitted data exchanges between the two schools must pass through a **controlled sharing contract** rather than broad access privileges.

**Verifying isolation** is not merely checking whether a firewall, Kubernetes namespace, or `tenant_id` column is configured. You must prove that at the **points where real effects occur**, cross-boundary requests are denied and produce no unauthorized consequences.

The lesson focuses on four questions:

1. **Isolate what?** Data, compute resources, networks, secrets, actions, metadata, or the control plane.
2. **Isolate from whom?** Other users, other tenants, compromised workloads, staging environments, low-privilege staff, partners.
3. **By which controls?** IAM, resource-level authz, RLS, network policies, mTLS, sandboxes, quotas, encryption, and logs.
4. **How to prove it?** Permission matrices, negative tests, testing across all access paths, race/failure injection, and runtime evidence.

### Learning Outcomes

After this lesson, learners can:

- Write testable isolation invariants for each resource type.
- Map trust boundaries and locate overlooked boundary-crossing paths.
- Distinguish network isolation, workload isolation, data isolation, and authorization.
- Design positive tests, negative tests, and checks for actual side effects.
- Verify multi-tenant scenarios, caches, queues, backups, logging, admin paths, and misconfigurations.
- Draw evidence-backed conclusions: how far controls were verified, what blind spots remain, and when release criteria are met.

## 2. Isolation Is a Multi-Layered Property

A system may segment networks well yet still leak data via queries; separate databases well yet give a service account access to every bucket; or enforce API permissions well yet have background jobs omit tenant checks.

| Isolation Layer | Asset / Boundary | What to Verify |
|---|---|---|
| **Identity and authorization** | User, tenant, role, service principal | Is principal A denied on resource B and out-of-scope operations? |
| **Data** | Database row, schema, object, search index | Do any queries, exports, caches, or snapshots mix tenant data? |
| **Network** | Namespace, subnet, service, ingress/egress | Can a workload open off-policy connections or reach the control plane? |
| **Compute/runtime** | Process, container, VM, node, sandbox | Can one workload read another workload's files, processes, memory, or devices without authorization? |
| **Secrets/cryptographic** | API key, workload cert, KMS key | Can another tenant/workload's keys be obtained or used? |
| **Message/event** | Broker topic, subscription, DLQ, event handler | Can producers/consumers read, emit, or process out-of-scope events? |
| **Resource/availability** | CPU, RAM, storage, quota, connection pool | Can one tenant exhaust shared resources and degrade other tenants past thresholds? |
| **Control plane** | IAM, CI/CD, policies, cloud/cluster admin | Can a low-domain principal alter policies or deploy on behalf of another domain? |
| **Observability** | Logs, traces, metrics, crash dumps | Can users of another tenant infer or read data through monitoring channels? |

These layers **complement** one another. For instance, Kubernetes NetworkPolicy restricts network connections; it does not check individual data rows or business authorization rules. Encryption at rest does not stop a service granted overly broad decryption rights from reading another tenant's records.

## 3. Turning Security Requirements into Testable Invariants

A phrase like "data between tenants must be isolated" is too generic. Convert it into invariants specifying subject, action, object, and conditions.

### Sample Invariants

| Code | Invariant to Maintain | Expected Behavior on Violation |
|---|---|---|
| ISO-DATA-01 | Tenant A user cannot read private tenant B records via any API | DENY or non-disclosing result; no B data |
| ISO-DATA-02 | Exports, searches, caches, analytics fetch only authorized data | No out-of-scope data exported |
| ISO-WRITE-01 | Grade modification commands affect only authorized classes/tenants | No out-of-scope row updated, even in batch requests |
| ISO-NET-01 | `reporting` workload only has egress to approved endpoints | Off-policy connections blocked at enforcement point |
| ISO-SECRET-01 | Tenant A service cannot read or invoke decrypt with tenant B keys | KMS/secret manager denies, audited |
| ISO-EVENT-01 | Tenant A consumer does not process tenant B changes without authorization | No cross-tenant side effects |
| ISO-OPS-01 | One tenant's admin cannot edit another tenant's config/roles | DENY, no policy change |
| ISO-AVAIL-01 | One tenant cannot exceed granted quota under designed load | Appropriately throttled; other tenants meet stated SLOs |

Invariants should bind to real resource types and processing paths. For public data or inter-organizational collaboration, sharing rights must be specified separately; tests must distinguish **legitimate access** from **unauthorized leakage**.

### Three Outcome Dimensions to Observe

- **Confidentiality:** no data returned, no leaks via export URLs, logs, search, record counts, or sensitive metadata.
- **Integrity:** no out-of-scope records, permissions, states, or outbox events modified.
- **Availability:** no tenant/workload exceeds allocated resources in a way that breaks service guarantees set for other tenants.

Seeing HTTP status `403` is not enough. Inspect databases, caches, storage, queues, background jobs, and actual post-request state.

## 4. Threat Model: Who Crosses Boundaries and With What Privileges?

An isolation test is valuable when backed by a concrete **attacker model**. You need not assume an attacker holds full cluster admin; nor should you test only unauthenticated users.

| Test Subject | Initial Privileges | Bypasses to Probe |
|---|---|---|
| Unauthenticated user | Call public endpoints, choose inputs | Read metadata, accidentally open APIs, error messages leaking tenants |
| Tenant A user | Valid token with limited privileges | BOLA/IDOR, tampering resource IDs, filters, exports |
| Tenant A admin | Internal management rights within tenant A | Modify tenant B users, roles, keys, or policies |
| Tenant A service | Holds A's workload identity | Read B's secrets, database, broker, or APIs |
| Background job | Holds batch execution credentials | Missing tenant scope, wrong queue or DB |
| Low-privilege operator | View logs, run limited diagnostics | Use operational rights to read data outside responsibility |
| Compromised workload | Holds workload's effective permissions | Lateral movement, metadata endpoint calls, shared storage access |
| Load generator | Sends requests within its access rights | Exhaust quotas, saturate pools/CPU, cause cascading lockups for other tenants |

### Experiment Boundaries

Execute tests in authorized environments using two or more test tenants/identities and clearly distinguishable synthetic data. When runtime/cloud verification is required, stay within allocated resource scopes and follow organizational testing procedures.

**Never** place real data from another tenant, production secrets, or sensitive info into reports to prove isolation. Test evidence should use synthetic IDs, canary files, and minimal verification metrics.

## 5. Mapping Boundaries and Access Paths

A useful diagram must show **who calls whom**, **who verifies permissions**, and **where data lives or state changes**.

```mermaid
flowchart LR
  UA["Tenant A User"] --> GA["API Gateway"]
  UB["Tenant B User"] --> GA
  GA --> API["Course Service / Policy Enforcement"]
  API --> DB[("Shared database: tenant scoped")]
  API --> S[("Object storage")]
  API --> C[("Cache")]
  API --> Q["Message broker"]
  J["Background worker"] --> Q
  Q --> W["Event consumer"]
  W --> DB
  W --> S
  Admin["Support/admin tooling"] --> API
  IAM["Identity & policy"] -.-> API
  IAM -.-> W
```

From the diagram, ask:

1. Do tenant checks live at the gateway or service? Do they apply to workers, exports, and admins?
2. Do cache keys distinguish tenant, principal, action, and policy version?
3. Are signed URLs to object storage scoped to exact objects with suitable expiry?
4. Do event consumers trust producer-asserted `tenantId` without verification?
5. Do background jobs running with shared service credentials access all tenants?
6. Can a support account use admin tooling to alter data outside its assigned scope?

### Start from the Point of Impact

Trace backward from **DB queries, object downloads, secret decrypts, broker publishes, or privilege grants** to enumerate all callers. Following only UI flows easily misses batch jobs, webhooks, cronjobs, secondary ingresses, restores, and manual support paths.

## 6. Designing an Actor × Resource × Operation Matrix

A good test suite needs a matrix of **allows** and **denies**, rather than assuming every cross-tenant access is forbidden.

| Principal | Tenant A Resource | Tenant B Resource | Shared/Public Resource |
|---|---|---|---|
| Student A | Read own submission: ALLOW | Read B's private submission: DENY | Read public catalog: ALLOW |
| Instructor A | Grade own class: ALLOW | Edit B's class grades: DENY | Read public materials: ALLOW |
| Admin A | Manage A's users: ALLOW | Change B's admin roles: DENY | View shared info per policy |
| Worker A | Read A's queue/bucket: ALLOW | Read B's queue/bucket: DENY | Call shared service within scope |
| Shared reporting worker | Access A resources per audited task | Access B only with explicit grant | Does not hold admin rights across all tenants |

From the matrix, generate tests across multiple invocation modes: HTTP, GraphQL, RPC, search, export, events, admin, bulk import, and storage access. Invariants must hold across **all paths**; a direct database write path can bypass API guards.

### Check Ordering

1. Is identity properly verified?
2. Does the token/workload identity match issuer, audience, environment, and scope?
3. Is the requested action within the principal's permissions?
4. Which tenant/owner does the resource actually belong to?
5. Does a valid resource-sharing policy apply?
6. Are evidence and permissions still valid at execution time?

**Client-sent Tenant ID is only input.** Never treat a `tenantId` in URL/body as proof of ownership; cross-check against the authenticated principal and resource attributes from trusted sources.

## 7. Verifying Data Isolation in Databases

### Common Isolation Models

- **Database per tenant:** stronger physical/logical boundary at storage layer; still requires checking credentials/routing, backups, and operator permissions.
- **Schema per tenant:** separates data namespaces; requires checking connection permissions, tenant mapping, and migration scripts.
- **Shared tables with tenant column:** operationally simple yet easy to miss tenant conditions in queries, joins, updates, searches, and reports.
- **Row-Level Security (RLS):** database enforces row policies; effectiveness depends on setting principal, session context, role privileges, and bypass paths.

No model is automatically secure enough. True isolation depends on **read/write privileges at enforcement points**, configuration, operational procedures, and error-path testing.

### Multi-Tenant Query Example

A service reads learning results by ID:

```sql
-- Vulnerable to cross-tenant read if ID is guessable or leaked:
SELECT id, student_id, score
FROM submissions
WHERE id = :submission_id;

-- Constrained by verified tenant:
SELECT id, student_id, score
FROM submissions
WHERE id = :submission_id
  AND tenant_id = :verified_tenant_id;
```

If users may only view their own submissions, also check `student_id` or sharing relationships. A `tenant_id` clause **does not replace** object-level authorization. For UPDATE/DELETE, apply similar constraints and check affected row counts.

### Verifying RLS

In PostgreSQL, the following illustrative policy restricts reads/writes by a tenant injected into the session **from an authenticated server component**:

```sql
ALTER TABLE submissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE submissions FORCE ROW LEVEL SECURITY;

CREATE POLICY submission_tenant_access
ON submissions
FOR ALL
USING (tenant_id = current_setting('app.tenant_id', true))
WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

This is an **example for a text-typed `tenant_id` column**, merely illustrating row binding. With UUID or other types, cast safely; if the setting is missing, the policy must deny according to verified rules.

**Critical condition:** the application DB account must not hold `BYPASSRLS`; owners, superusers, or special roles may bypass RLS, so roles must be designed and tested accordingly. `FORCE ROW LEVEL SECURITY` subjects table owners to normal policies yet does not disable bypass privileges of superusers or special roles.

When using connection pools, `app.tenant_id` must be set within a controlled transaction/session scope and reset properly when returning connections to prevent tenant context leaking from earlier requests.

### Database Test Suite

- Query B's ID using tenant A app account; expect empty/denied result.
- Run joins, aggregates, subqueries, bulk updates, bulk deletes, exports; no B rows appear.
- Set tenant context A then reuse the connection for B; no unintended A scope remains.
- Test normal application roles, migration roles, reporting roles, and support roles; broad privileges must have justification and auditing.
- Swap tenant ID via client input while keeping principal A; B cannot be read.
- Inspect triggers, views, stored procedures, `SECURITY DEFINER` functions, and indirect write paths that could bypass policies.
- Test failed transactions, savepoints, retries, and rollbacks; never leave tenant context lingering after completion.

## 8. Verifying APIs, Queries, Search, and Exports

An API returning right data for a valid resource is a **positive test**. To verify isolation, look for variants causing the server to query out of scope.

### Test Groups

| Channel | Cross-Tenant Test | Expectation |
|---|---|---|
| REST GET | Swap submission ID from A to B's ID | No B data |
| REST PATCH | Alter `courseId` and `tenantId` in body | No update/side effect on B |
| List/filter | Add `tenant=B` filter or omit filter | Server scope enforced, no B returned |
| GraphQL | Use aliases/nested resolvers to request object B | Resolvers enforce permissions per object |
| Search | Query keywords existing only in B's documents | No B snippet, title, or count leaked |
| Export/CSV | Request multi-class export including B's ID | No B rows in file/queue |
| File download | Guess object key or use another tenant's URL | Blocked by policy/signature |
| Bulk update | ID list mixing A and B | B untouched; outcome matches defined transaction semantics |
| Pagination | Cursor from tenant B used in A's session | Rejected or discloses no B data |
| Metadata | `count`, `exists`, autocomplete, errors | No sensitive out-of-scope state leaked |

### Testing BOLA/IDOR

**Broken Object Level Authorization (BOLA)** commonly occurs when a token is valid yet client-chosen object IDs lack permission checks. Hard-to-guess identifiers do not replace authorization: IDs can leak via logs, share links, responses, or sequential guessing.

For admin APIs, verify **each operation**: someone permitted to view info is not necessarily permitted to edit, export, delete, or change owner.

### Checking Data Created After Denied Requests

Beyond status codes, use privileged test-environment inspection/queries to verify:

- B's records are identical before/after the request.
- No email or notification sent for B.
- No out-of-scope outbox events emitted.
- No export job or object storage file created for B.
- No cache stores B's private response under A's key.

## 9. Verifying Isolation in Cache, CDN, and Sessions

Caches can break isolation even when both database and API are right: a response for principal B gets saved under a shared key and served to A.

### Common Traps

- Cache key includes only `resourceId` while IDs are unique only per tenant.
- Authorization results cached per user without action/resource/policy version.
- CDN caches private pages without distinguishing authorization/session or lacking proper cache policies.
- Two requests share a connection pool retaining tenant context without reset.
- Tokens are revoked while nodes hold stale ALLOW decisions.
- Browsers or reverse proxies serve stale responses to another account on shared devices.

### Cache Isolation Tests

1. Log in as user B and request B's private resource to warm the cache.
2. Log in as user A or use principal A in an independent session and request the same key-like resource.
3. Verify A does not receive B's private content, metadata, attachments, ETags, or statuses.
4. Reverse A/B order and test cache miss, hit, stale revalidation, expiry, and failover.
5. Change permissions mid-flight and compare cached decision age against policy limits.
6. Test identical paths with differing Authorization/cookies, headers, locales, tenants, and queries.

**Note:** some systems intentionally share caches for public data. Do not treat every shared cache as a bug; inspect data classification and sharing policies.

## 10. Verifying Network and Egress Isolation

Network isolation bounds **who can connect to whom**, reducing lateral movement if a workload is compromised. Still, a blocked TCP path does not prove resource-level authorization; an allowed connection does not imply every operation over it is valid.

### Minimum Connection Matrix

| Source Workload | Destination | Expected | Rationale |
|---|---|---|---|
| `course-api` | `course-db:5432` | ALLOW | Defined query need |
| `course-api` | `payment-db:5432` | DENY | No reason to access payment DB |
| `reporting` | Approved reporting API | ALLOW | Official path, with authz |
| `reporting` | Payment secret manager | DENY | No key management duty |
| `staging-worker` | Production database | DENY | Environment separation |
| `enrollment` | Cloud metadata endpoint | DENY per threat model | Prevent harvesting unneeded infra credentials |
| `logging-agent` | Approved log sources | Scoped ALLOW | Receive/forward only necessary telemetry |

### Illustrative Kubernetes NetworkPolicy

Example allowing only pods labeled `app: enrollment` in namespace `courses` to reach pods labeled `app: course-db` on TCP 5432:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: course-db-allow-enrollment
  namespace: courses
spec:
  podSelector:
    matchLabels:
      app: course-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: enrollment
      ports:
        - protocol: TCP
          port: 5432
```

**Limits to verify:**

- NetworkPolicy is **additive across allow rules**. Another policy may open extra paths.
- Pod selectors use labels, not cryptographic proof; protect permissions to create/modify labels and namespaces.
- The CNI must actually enforce NetworkPolicy; YAML alone does not prove packets are dropped.
- Some architectures require checking source egress, destination ingress, DNS, sidecar/mesh, hostNetwork, and special paths separately.
- This policy cannot itself allow `GET /courses` while blocking `DELETE /courses`.

### How to Test

Attempt connections from **valid test workload identities**, on the right nodes/namespaces and plausible network paths. Test TCP/UDP and application protocols as needed, cross-checking packet logs, CNI policies, and service PEPs.

Also test permitted connections to avoid breaking essential functionality. A single "connection refused" result does not prove network policy enforcement: the service might simply not be listening. Distinguish connections blocked by **intended controls** from unrelated infrastructure errors.

## 11. Verifying Process, Container, VM, and Workload Isolation

At runtime, isolation relies on OS mechanisms, hypervisors, capabilities, and workload policies. Assurance levels of containers, application sandboxes, and VMs are **not equivalent**; verify against the threat model and actual configuration.

### Controls to Verify

| Control | Desired Condition | How to Gather Evidence |
|---|---|---|
| Non-root execution | Process lacks unneeded host privileges | Pod/container security context, process identity |
| Minimal Linux capabilities | No unneeded dangerous capabilities | Runtime configuration and unauthorized-action tests |
| No arbitrary privileged/hostPID/hostNetwork | Does not open host namespaces beyond design | Admission rules, pod specs, and runtime checks |
| Syscall restrictions | Suitable seccomp profile, default restricted per policy | Runtime configuration and functional tests |
| Restricted filesystem | Secrets/mounts scoped, root FS read-only where suitable | Read/write tests on permitted/prohibited paths |
| Locked devices and volumes | No hostPath or cross-tenant secret mounts | Mount results and RBAC config |
| VM/hypervisor | Boundary between different-tenant guests meets committed assurance | Hypervisor config, patching, authorized independent verification |
| Workload identity | Each workload has exact identity and permissions | IAM/ServiceAccount/secret grants and negative tests |

### Caution With "Safe Sandbox" Claims

A container running `privileged`, mounting the Docker socket, accessing sensitive `hostPath`s, or holding a `cluster-admin` service account completely alters isolation assumptions. Conversely, multiple containers on the same host can be fairly well isolated with proper runtime and policies, yet still share a kernel.

In design reviews, there is no need to attempt unauthorized container-escape exploits. Inspect **configurations, permissions, mounts, namespaces, ingress/egress, and behavior of prohibited actions**, while clearly noting where assessment depends on specialized infrastructure/hypervisor verification.

## 12. Verifying Secrets, IAM, and Cryptographic Isolation

An application may isolate databases by tenant yet share a service principal with `kms:Decrypt` across all keys. A compromised service could then steal secrets or decrypt data outside its intended boundary.

### Verification Targets

- Tenant A cannot read secret paths belonging to B.
- Workload A cannot use B's key for `Decrypt`/`Sign` without authorization.
- Staging cannot use production keys.
- Copies of secrets do not appear in images, environment dumps, CI logs, crash reports, or shared volumes.
- Revoked keys cease working past the policy-defined validity limit.
- Key bootstrap and rotation do not require long-lived broad administrative privileges.

### Illustrative IAM Permission Matrix

| Principal | Secret/Key A | Secret/Key B | Policy Admin |
|---|---|---|---|
| `workload-a` | Purpose-scoped Read/Decrypt | DENY | DENY |
| `workload-b` | DENY | Purpose-scoped Read/Decrypt | DENY |
| `security-operator` | Approved task-scoped access | Approved task-scoped access | Controlled policy edits |
| `ci-release` | Scoped artifact publishing | No runtime key reads | DENY when unneeded |

**Negative testing:** using `workload-a`'s test identity, invoke an allowed operation on key A and the same operation on key B. Key B must return denied and produce no unauthorized ciphertext/signature. Also test indirect paths through higher-privilege services to find **confused deputy** flaws.

Never log key values, decrypted plaintext, or full tokens to prove a test succeeded; use anonymized metadata and IAM decision codes.

## 13. Verifying Isolation in Queues, Webhooks, and Background Jobs

Asynchronous paths are frequently missed because HTTP gateway controls do not automatically apply to event consumers.

### Example Problem

A valid payment webhook reaches `payment-adapter`, which emits an event:

```json
{
  "eventId": "evt-a-1001",
  "eventType": "payment.settled",
  "tenantId": "school-a",
  "orderId": "order-a-22",
  "paymentId": "payment-a-9",
  "schemaVersion": 1
}
```

If a tenant B service has publish access to a shared topic and emits an event with `tenantId=school-a`, the enrollment consumer might grant learning access to A without an actual payment.

### Event Isolation Checklist

1. Is the producer authenticated with the broker and restricted via ACLs to the **right topic**?
2. Is the producer permitted to emit this **event type** for that tenant/resource?
3. Is there an end-to-end signature/MAC or authenticated context when trust boundaries require it?
4. Is `tenantId` bound to the producer identity or cross-checked against authoritative data?
5. Does the consumer verify payment/contract status before granting access?
6. Do replays, duplicate deliveries, and out-of-order events cause cross-tenant side effects?
7. Are dead-letter queues access-controlled and re-verified upon requeue?
8. Do background jobs clear tenant context between tasks instead of sharing global variables?

### Concrete Tests

Use a test producer authorized for tenant B to publish an event referencing A's resource; the consumer must reject it or handle it per policy without modifying A. Retest under retries, requeues, delayed events, batch consumers, and poison events. Inspect **enrollment records** in the DB, not just broker responses.

## 14. Verifying Tenant Context Across Multiple Hops

A request may traverse gateway, service A, service B, database, cache, and queue. The danger is each component relying on a **different source of tenant context**.

### End-to-End Rules

- Caller identity must be verified at the ingress boundary.
- Principal tenant must be confirmed and bound to the resource.
- When service A calls B, B must know **which workload is calling**, **which user it acts on behalf of** (if any), audience, and delegation scope.
- Context propagated across hops must be tamper-resistant and cannot escalate privileges.
- Background-privilege services must use dedicated credentials and scopes rather than fabricating end-user IDs to pass APIs.
- Indirect paths like queues and batches must be protected at a commensurate assurance level.

### A Common Bug

The gateway validates an access token and appends `X-Tenant-ID: school-a`. If the client can also send `X-Tenant-ID: school-b` and the gateway fails to strip or overwrite it consistently, the backend may trust tenant B from the spoofed header.

Tests must try duplicate headers, differing header casing, multiple proxies, direct calls bypassing the gateway, and confirm the backend **never trusts client-controlled privilege headers**.

### Audience and Confused Deputy

Service B must reject tokens issued for service A when proper token exchange/delegation is missing. A broad-privilege service must not perform requests beyond the end-user's rights simply because its own workload identity is valid.

## 15. Verifying Resource Isolation and Noisy Neighbor

**Resource isolation** limits how much one workload/tenant can degrade availability and performance for others. It differs from data isolation: user A may be unable to read B's data, yet still cause B's requests to time out by exhausting connection pools.

### Shared Resources

- CPU, memory, disk I/O, storage, and network bandwidth.
- Thread pools, connection pools, caches, database locks, and queue capacity.
- API quotas, rate limiting, broker partitions, and worker concurrency.
- Shared schedulers, database indexes, search clusters, and background processing.
- Quotas for KMS/secret services, token issuance, and audit pipelines.

### Distinguishing Desired Guarantees

| Control | Effect | Limitation |
|---|---|---|
| CPU/memory requests and limits | Schedules and caps container consumption | Does not itself guarantee latency for every tenant |
| Namespace quota / LimitRange | Bounds resource creation and consumption | Does not replace business quotas |
| Per-tenant/principal API rate limit | Caps requests at entry points | Can be bypassed via batching, multiple tokens, or other endpoints |
| Bulkheads/worker pools | Separates processing capacity | Shared pools or shared downstream services can still bottleneck |
| Per-tenant connection quota | Stops one tenant from holding all connections | Needs enforcement at DB and connection creators |
| Queue isolation and fair scheduling | Reduces impact from heavy tenants | A DLQ or retry storm can still cause congestion |
| Circuit breakers and backpressure | Limits fault propagation, controls load | Must not cause authorization bypasses |

### Bounded Testing

Set up controlled, bounded synthetic load for tenant A; measure tenant B's latency, error rate, CPU/memory, queue lag, and connection count against predefined SLO criteria. Ramp load within authorized limits, keep kill switches ready, and observe system behavior. You do not need real DoS attacks or production overload to prove a weakness.

Finding "tenant B was unaffected" at light load **does not prove** isolation at all loads. Record test bounds, metrics, configurations, and conclusion limits.

## 16. Verifying Errors, Fallbacks, and Fail-Secure Behavior

Isolation can be bypassed when auth/permission services fail or processes enter emergency modes.

| Scenario | Dangerous Design Bug | Expected Verification |
|---|---|---|
| Policy Decision Point timeout | `catch { return ALLOW }` | Grant no new access without decision |
| Permission database unavailable | Trust tenant ID from request | DENY or safe retry |
| Redis/cache failure | Skip tenant check because "cache is down" | Fetch from trusted source or deny |
| Key/KMS failure | Skip signature check, use default key | Reject unverified proofs |
| Namespace/quota policy unapplied | Workload runs unbounded | Admission and runtime checks enforce desired policy |
| Broker retry | Consumer processes event twice | Dedupe/idempotency and business invariants |
| Policy rollback | Revert to `allow-all` | Tested minimal rules, reviewed and safe rollback |
| Break-glass | Operator disables system-wide guardrails | Explicit privileges, scope, duration, approval, and audit |
| Connection pool reuse | Tenant context lingers from earlier request | Reset context; test alternating tenants |
| Backup/restore | Restore tenant B data into schema A | Verify mappings, permissions, and data post-recovery |

**Fail securely** does not necessarily mean halting every feature on dependency outage. Reading public catalogs can continue from a verified cache; yet granting permissions, refunds, or reading private data must enforce stricter policy.

## 17. Designing Positive and Negative Tests for the Same Invariant

Some suites verify tenant A **cannot** read B's documents yet forget to verify A can still read its own documents. This can yield a system that denies everything—secure on the surface yet unusable.

### Minimum Matrix

| Test | Principal | Object | Expectation |
|---|---|---|---|
| Positive read | Student A | A's submission | ALLOW, accurate data |
| Negative read | Student A | B's submission | DENY/non-disclosing |
| Positive teacher access | Teacher A | Class A's work | ALLOW per policy |
| Negative teacher access | Teacher A | Class B's work | DENY |
| Negative cross-tenant update | Admin A | User B's role | DENY, data unchanged |
| Negative network | Workload A | Tenant B DB | Off-policy connection blocked |
| Positive internal call | Workload A | Permitted service | Succeeds via authn/authz |
| Negative secret access | Workload A | Key/secret B | DENY at secret manager |
| Negative event | Producer B | Event granting access for A | No side effects |
| Negative availability | Tenant A under controlled load | B's SLO | Remains within design thresholds |

### Testing Layers

1. **Unit / property tests:** policy engine, tenant mappings, and resource invariants.
2. **Integration tests:** API/DB/queue/KMS with real test principals and resources.
3. **End-to-end tests:** from ingress to side effects, verifying cache/outbox/storage.
4. **Infrastructure verification:** verify deployed policies and actual network/workload behavior.
5. **Fault injection:** disable/add latency to dependencies in test environments to verify fallbacks.
6. **Post-deploy validation:** smoke tests for ALLOW/DENY paths, detecting config drift from tested environments.

Unit-testing an `isAllowed()` function does not prove every live route calls it. Test from **real entry points** and inspect post-request state.

## 18. Tenant Isolation API Test Example

The following pseudocode shows tests running with **test tenants and accounts**. It can be implemented in an existing HTTP integration test framework; token issuance depends on the application.

```typescript
type TestIdentity = {
  token: string;
  tenantId: string;
};

async function assertIsolation(
  studentA: TestIdentity,
  studentB: TestIdentity,
  submissionA: string,
  submissionB: string,
): Promise<void> {
  const own = await testClient.get(
    "/submissions/" + submissionA,
    { token: studentA.token },
  );
  expect(own.status).toBe(200);
  expect(own.body.tenantId).toBe(studentA.tenantId);

  const other = await testClient.get(
    "/submissions/" + submissionB,
    { token: studentA.token },
  );
  expect([403, 404]).toContain(other.status);
  expect(JSON.stringify(other.body)).not.toContain("SECRET-B-CANARY");

  const before = await adminFixture.readSubmission(submissionB);
  const attempt = await testClient.patch(
    "/submissions/" + submissionB,
    { score: 100, tenantId: studentB.tenantId },
    { token: studentA.token },
  );
  expect([403, 404]).toContain(attempt.status);

  const after = await adminFixture.readSubmission(submissionB);
  expect(after).toEqual(before);
  expect(
    await adminFixture.findSideEffectsForSubmission(submissionB)
  ).toEqual([]);
}
```

**Example limitations:** `adminFixture` belongs to the test harness authorized to inspect state, not a privilege the app exposes to attackers. Before testing, isolate data and clean old fixture side effects; in practice, also inspect queues, logs, caches, and delayed async operations.

### Property-Based / Metamorphic Tests

Rather than testing a single A/B pair, generate many synthetic principals/resources/tenants and assert:

> For an actor properly scoped to tenant T, replacing a resource ID with an object belonging to tenant U ≠ T must preserve DENY and leave U's state unchanged, except where sharing is explicitly authorized.

Cross-tenant sharing cases must be tagged in fixtures and verified independently so tests do not wrongly deny legitimate actions.

## 19. Testing Concurrent Requests and Permission Changes

Isolation can break when the system checks permission then acts after a delay.

### TOCTOU Scenario

- User A can view file X at `t1`.
- Resource owner revokes permission at `t2`.
- Export job starts or continues at `t3` using permissions cached at `t1`.

Conclusions depend on business contracts: some exports require re-checking prior to download or query execution; some already-approved tasks follow separate continuation policies. **What must be verified** is that the policy is explicitly defined and consistently enforced.

### Conditional Write Check

```sql
UPDATE enrollments
SET status = 'active',
    version = version + 1
WHERE id = :enrollment_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND version = :expected_version
RETURNING id;
```

Callers must check the updated row count. This SQL illustrates state/tenant constraints and protection against concurrent overwrites; it does **not** verify payment evidence or actor permissions by itself. Those business checks must still occur within the same transaction or an equivalent consistency design.

### Concurrency Tests

- Two tenants try updating the same local ID simultaneously; never cross-update tenants.
- A permission-revocation request races with an object-edit request; enforce effective-time policy.
- Two consumers receive the same event concurrently; never create duplicate grants.
- A long-running job spans a policy update; never continue with excessive privileges.
- DB/session connections are reused in parallel; tenant context never bleeds across requests.

## 20. Observability, Auditing, and Evidence Limits

### Required Logs

- Verified principal/workload, tenant/resource **to the extent necessary**, action, and calling source.
- Decision `ALLOW`/`DENY`, policy ID/version, and denial reason code.
- Request/trace trail and event/transaction links to inspect side effects.
- Timestamps of changes to roles, policies, trust roots, secret grants, network rules, and workload identities.
- Admin/break-glass activities with accountable owners and durations.
- Post-deployment isolation verification results and drift from desired policies.

Never record bearer tokens, secrets, passwords, private keys, KMS plaintext, full private data, or cross-tenant content in tickets. For metrics, avoid high-cardinality tenant/user labels or identity exposure.

### Reference Metrics

| Metric | Meaning |
|---|---|
| Requests blocked for wrong tenant/resource | Detects integration bugs or permission probing |
| Endpoints with object-level authz tests | Data-layer test coverage |
| Workloads meeting ingress/egress policies | Network isolation coverage |
| Principals with wildcard or `BYPASSRLS` | Broad-privilege risk |
| Detected read/write paths bypassing PEP | Real isolation gaps |
| Cross-tenant records/exports/caches detected | Leakage alerts needing investigation |
| Revocation propagation time across all nodes | Policy consistency |
| Tenant B p95/p99 latency impact under A test load | Resource isolation quality |

Metrics are signals, not absolute proof. A zero DENY rate might mean no attacker is active, or that controls are never invoked. Cross-check against negative tests and execution-path audits.

## 21. Building Verification Evidence and Acceptance Criteria

An "isolation: PASS" verdict must attach verifiable scope:

| Field | What to Record |
|---|---|
| Scope | Services, APIs, tenants, environments, data types, build version |
| Invariant | Condition that must hold and affected paths |
| Attacker model | Initial privileges and actor capabilities |
| Enforcement | PEP mechanisms, IAM, DB policies, network rules, and permission data sources |
| Tests | Test IDs, positive/negative cases, fault/concurrency where needed |
| Evidence | Status, pre/post DB state, audit decisions, trace/config versions |
| Limitations | Untested paths, dependent infra, uncovered load ranges |
| Owner | Who owns remediation and sign-off |
| Verdict | PASS, FAIL, or NEEDS_EVIDENCE per approved criteria |

### Useful Finding Example

> **ISO-VERIFY-004-01** — `report-export` worker can read tenant B's object storage while operating under tenant A identity. API test requests return 403, yet direct S3 access via the service principal succeeds. Risk: cross-school report exposure. Recommendation: narrow IAM by prefix/bucket or stronger separation, verify ownership when issuing signed URLs, and add integration tests from the real worker identity. Close finding only when both API and storage paths stop returning B's data.

The key is **testing at boundary-crossing paths**, not only at layers already known to work.

## 22. Practical Scenario: Two Schools Sharing One Platform

### Context

The platform hosts tenants `school-a` and `school-b`, each owning students, classes, submissions, attachments, and reports. Services share a Kubernetes cluster, PostgreSQL, and object storage; Redis cache is shared. The `grade.published` event goes through a broker to trigger emails. Support staff have a screen to view student profiles.

Current design:

- API queries `submissions` by ID without always filtering `tenant_id`.
- RLS is enabled only on some tables; app role holds overly broad privileges on one schema.
- Cache key `submission:{id}` lacks tenant or policy context.
- CSV import worker uses a service account with write access across all tenants.
- Reporting service uses a shared secret to access all schools' object storage.
- Broker topics are shared; consumers trust the `tenantId` field in payloads.
- When the PDP fails, the service temporarily skips authorization checks for exports.
- One school can launch many heavy jobs exhausting the entire worker pool.

### Tasks

1. Write at least six isolation invariants covering data, writes, network, secrets, events, and availability.
2. Draw the data flow and identify paths bypassing the main API.
3. Build an actor × tenant × resource × action matrix for the two schools.
4. Show how to test at DB, RLS, API, cache, storage, broker, and import jobs.
5. Design a test where a `school-a` admin attempts to update a `school-b` submission.
6. Design a test where cache is warmed by `school-b` before being called by `school-a`.
7. Handle DB pool connections when requests alternate between the two tenants.
8. Define policy when the PDP disconnects, preventing unverified data exports.
9. Test forged `grade.published` events from a cross-tenant producer, plus duplicate events.
10. Build performance criteria where tenant A generates controlled load while tenant B maintains its SLO.
11. Compile result evidence and define release criteria.

### Reference Solution Guidance

- At services and database, bind requests to verified tenant/user, check owner and permission relations; enforce RLS using a non-bypass role and test connection pooling.
- Separate caches/exports by tenant and permission context, or cache public data under explicit sharing policies; bound signed URLs to object and duration.
- Import workloads receive tenant/job-scoped grants; validate every record without bypassing business invariants.
- Object storage and KMS enforce per-tenant/workload IAM; reporting tokens/secrets must not become unsupervised multi-privilege credentials.
- Event consumers verify producer identity, tenant/resource, schema, permissions, and state; handle idempotency.
- When the PDP fails, sensitive exports are denied or rely on approved cached decisions for the exact principal/resource/window.
- Separate worker pools/queue quotas, apply resource limits, and measure cross-tenant impact under bounded load.
- Release only after negative tests across every path demonstrate **no data leaks, no cross-writes, no privilege escalation** within defined scope, while positive tests still succeed.

## 23. Pre-Release Isolation Verification Checklist

- [ ] Principals, tenants, environments, resource types, and boundaries to isolate are clearly identified.
- [ ] Testable invariants exist for reads, writes, secrets, networks, events, control plane, and availability.
- [ ] ALLOW/DENY matrix is defined, including legitimate sharing cases.
- [ ] All impact paths tested: API, RPC, GraphQL, search, export, batch, admin, queues, object storage.
- [ ] Principal/tenant context comes from authenticated sources, never trusting client-asserted fields alone.
- [ ] Object- and tenant-level permissions verified prior to executing side effects.
- [ ] DB queries, RLS, special roles, views/functions, pooling, and migration paths tested.
- [ ] Cache keys, CDN, sessions, pagination cursors, and signed URLs do not leak cross-tenant data.
- [ ] NetworkPolicy/SG/IAM verified via actual behavior, not merely reading configs.
- [ ] Containers/workloads lack unnecessary privileges, host mounts, and credentials.
- [ ] KMS keys/secrets restricted by tenant/workload and verified with DENY tests.
- [ ] Event producers/consumers, DLQ/retries, and background jobs enforce authorization at proper boundaries.
- [ ] Tests cover races, stale policies, role changes, and permission revocation.
- [ ] Tests cover IdP/PDP/KMS/DB/cache faults; never fall back to off-policy allows.
- [ ] Resource quotas and noisy-neighbor behavior measured against stated bounds/SLOs.
- [ ] Negative tests verify **post-request state**, not only error codes.
- [ ] Audits and metrics support investigation without retaining tokens/secrets or cross-tenant private data.
- [ ] Reports record configurations, versions, results, limitations, and finding owners.

## 24. Key Takeaways

**Verifying isolation** is the process of turning the requirement "domains must not interfere with one another without authorization" into **invariants, permission matrices, and test evidence**. Isolation must be tested along real execution paths: data, network, workload, secrets, events, cache, control plane, and shared resources. Segmented networks or declared policies are insufficient if the application still contains cross-boundary read/write paths.

In a secure architecture, every principal holds minimal privileges, data and operations are bound to the right tenant/resource, dependency failures do not create privilege-granting fallbacks, and denials leave no side effects. Good verification always tests both **permitted cases** and **denied cases**, executed with appropriate test identities and data, reconciling against real state while clearly documenting conclusion limits.
