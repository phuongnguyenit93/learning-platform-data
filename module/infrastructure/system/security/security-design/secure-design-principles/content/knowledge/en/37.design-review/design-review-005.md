# Finding Control Bypass Paths

> **Chapter:** Design review  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Orientation:** Apply least privilege, secure defaults, defense in depth, failing securely, trust boundary analysis, and attack surface minimization to evaluate architectural decisions prior to implementation.

## 1. What Is a Control Bypass and Why Find It During Design Review?

A **security control** is a mechanism, process, or constraint designed to prevent, detect, or mitigate the impact of unauthorized behavior. Examples include authentication, resource-level authorization, rate limiting, message signatures, input validation, encryption, operation approvals, and auditing.

A **control bypass** occurs when a request or sequence of operations achieves an effect that is supposed to be governed by a security control, yet traverses a path where that control is not enforced or is applied in the wrong context.

Crucially, a bypass does not require "breaking" an algorithm. Common architectural flaws include:

- The API gateway checks identity, yet the service still exposes a direct call path.
- The HTTP endpoint checks permissions, while a message queue consumer writes the same data without checking.
- A new route validates the tenant, while a bulk data import job blindly trusts the tenant ID inside the file.
- The API checks monetary limits per request, yet two concurrent requests exceed the aggregate limit.
- The policy engine becomes unavailable and the proxy automatically falls back to allow-all mode.
- Updated permissions have taken effect, yet a stale cache still permits resource updates.

An effective design review must answer: **does every path leading to a sensitive effect pass through the appropriate controls?** The goal is to catch flaws in diagrams and contracts before they reach production.

### Learning Outcomes

After this lesson, learners can:

1. Precisely write security invariants and identify the "effect points" needing protection.
2. Enumerate direct, indirect, asynchronous, administrative, fallback, and error-handling entry paths.
3. Map routes across trust boundaries and control enforcement points.
4. Use counter-example questions to uncover bypasses in authentication, authorization, validation, quotas, and other controls.
5. Design negative tests, concurrency tests, and fail-safe tests for each hypothesized bypass.
6. Document review evidence, risk levels, acceptance conditions, and remediation ownership.

## 2. Three Components of a Bypass Path

A bypass hypothesis is expressed with three elements:

1. **Protected effect:** reading personal data, granting course access, issuing refunds, changing MFA, exporting files, or deleting accounts.
2. **Required control:** who can do what, on which resource, in what context, along with mandatory preconditions and audit logs.
3. **Execution path capable of producing the effect:** HTTP, RPC, event handlers, cronjobs, bulk imports, admin consoles, caches, batches, or direct database operations.

Example:

> **Invariant:** Every paid enrollment grant must reconcile against a valid payment for the right order, learner, and tenant.  
> **Suspected path:** An event consumer receives `enrollment.grant` from a broad-write topic and updates the enrollment table directly.  
> **Review question:** If the consumer does not verify the emitter and payment status, can a low-privilege producer create course access?  
> **Conclusion to verify:** Business controls must reside at the write operation or an unbypassable enforcement point, covering both synchronous and asynchronous flows.

Never stop at saying "we have JWTs" or "we have a WAF." You must prove controls protect the **concrete effect** across **every path producing that effect**.

## 3. Start from Invariants Rather Than a List of Tools

Before hunting for bypasses, describe what the system must always guarantee, even if a component fails or is compromised.

| Invariant | If violated | Control scope to inspect |
|---|---|---|
| Users read only data they own or that is shared with them | Cross-user/cross-tenant data leak | All read, search, export, report, and cache paths |
| Only an authorized owner can change MFA | Account takeover | APIs, recovery, support, admin, batch migrations |
| Never grant course access without payment proof | Unauthorized access to paid content | APIs, webhooks, queues, manual adjustments, jobs |
| Refunds require appropriate permissions and limits | Financial loss or fraud | APIs, workers, dashboards, ledgers, internal jobs |
| All sensitive updates have trustworthy audits | Uninvestigable incidents, hidden actions | Success, failure, retry branches, and admin channels |
| Secrets never enter logs/telemetry | Credential exposure | Gateways, middleware, exceptions, DLQs, traces, analytics |
| Revoked tokens grant no access past validity bounds | Continued use of canceled rights | Gateways, backends, WebSockets, workers, caches |

A good invariant must be **verifiable**. "The system is highly secure" lacks concrete test conditions. "Every file deletion checks delete permissions on both file and tenant at commit time" translates directly into test scenarios.

### Mini-Exercise: Identifying Effect Points

For a "update learner grade" feature, which endpoints actually alter grades? There may be several:

- `PATCH /grades/{id}` for instructors.
- Bulk CSV grade import job.
- Administrative grade-adjustment UI.
- Consumer for `grades.recalculated` events.
- Recovery or external-system synchronization jobs.

Controls placed on one UI page or one HTTP route do not automatically protect the rest.

## 4. Threat Model: Which Paths Can an Attacker Control?

A design review must state attacker capabilities per boundary; never lump everyone into "external Internet user."

| Actor | Assumed capabilities | Bypasses worth examining |
|---|---|---|
| Unauthenticated guest | Sends public requests and chooses parameters | Endpoints missing auth, unprotected routes |
| Legitimate low-privilege user | Holds valid session/token, swaps resource IDs | BOLA/IDOR, object permissions, cross-tenant access |
| API-key integration client | Sends protocol requests within key scope | Over-broad scopes, internal paths trusting weak keys |
| Compromised workload | Holds real workload identity and network rights | Lateral movement, over-broad service account privileges |
| Broker producer | Permitted to publish certain events | Consumer trusts all topic events, skips event-type checks |
| Support staff | Permitted to act via internal tools | Support alters state while skipping account-owner verification |
| Operator/CI job | Permitted to deploy, run migrations, or edit configs | Bypasses via runbooks, feature flags, rollbacks, policy drift |
| Attacker controlling dependencies | Induces DNS faults, timeouts, anomalous data | Fail-open, fallbacks to untrusted sources |
| Attacker holding old messages | Resubmits previously valid messages | Replay, duplicate side effects, stale state |

**Review constraint:** bypass testing is conducted strictly in authorized systems and environments. During design reviews, hypotheses and test cases can use dummy data without attempting to access real user data.

### Assumptions to Put in Writing

- Is the gateway the sole entry point, or are there direct ports/secondary ingresses?
- Does only one service hold write rights to business data, or do batch/admin/ETL paths also write?
- Which component creates identity headers, and can clients spoof them?
- Are events signed, or are producer permissions restricted by event type?
- How are caches of revoked permissions invalidated?
- When policy/IdP/KMS is unavailable, which operations remain allowed?
- Do rollback paths or emergency modes skip any verification steps?

Any unverified assumption must be flagged for verification rather than treated as fact.

## 5. Map the Attack Surface Along Data Flows

A high-level service diagram is insufficient. Use a **Data Flow Diagram (DFD)** showing data sources, trust boundaries, and state-changing paths.

```mermaid
flowchart LR
    U["User"] --> G["API Gateway / PEP"]
    A["Partner App"] --> G
    G --> E["Enrollment API"]
    P["Payment Provider"] --> W["Webhook Adapter"]
    W --> Q[("Message Broker")]
    Q --> C["Enrollment Consumer"]
    S["Support Console"] --> M["Manual Adjustment"]
    J["Scheduled Import Job"] --> M
    E --> DB[("Enrollment DB")]
    C --> DB
    M --> DB
    I["Identity / Policy"] -.-> G
    I -.-> E
    I -.-> C
    I -.-> M
```

Looking at the diagram, the HTTP enrollment endpoint might enforce complete permission checks, yet `Consumer`, `Manual Adjustment`, and `Scheduled Import Job` all update the same database. These paths warrant dedicated review because they can sidestep gateway filters.

### Build a Path Table

| Entry path | Caller/source | Point capable of producing effect | Actual enforcement point | Hypothesis to test |
|---|---|---|---|---|
| Public HTTP | Logged-in user | Enrollment API → DB | Gateway + API | Is any route reaching the service directly? |
| Internal RPC | Service-to-service | Enrollment API → DB | mTLS + API | Does it trust network or service name over resource rights? |
| Webhook | Payment provider | Adapter → queue → consumer → DB | Webhook signature, consumer policy | Can event types be forged or replayed? |
| Bulk import | Admin/ETL | Job → DB | Job IAM + validation | Does it share business invariants? |
| Support console | Support staff | Admin API → DB | RBAC + process verification | Can account-owner verification/dual approval be skipped? |
| Restore/migration | Operator | Script → DB | Runbook, IAM, audit | Does it alter data outside control mechanisms? |

**Tip:** start from sensitive read/write points in databases, storage, secret managers, or external systems, then trace backward to find **all callers**. This uncovers paths omitted from initial happy-path diagrams.

## 6. A Systematic Method to Find Bypasses

A repeatable seven-step review workflow:

1. **Pick a sensitive effect.** For example, "transition enrollment state from pending to active."
2. **Write the invariant.** Allowed only with confirmed payment matching the tenant.
3. **List every path to the effect.** Include APIs, events, crons, support, migrations, and infrastructure permissions.
4. **Attach controls to each path.** Name the exact PEP location, verification method, and trusted data sources.
5. **Form counter-example hypotheses.** What if the gateway is skipped? Resource ID swapped? Event duplicated? Cache stale? Checking system fails?
6. **Produce evidence.** Tests, traces, policy configs, unit/integration tests, or reviewer code/deployment verification.
7. **Evaluate and remediate.** Rank risk by impact, exploitability, and blast radius; assign owners and closure criteria.

Not every alternate path is a bypass. An administrative path with strong controls and independent permissions can be legitimate. The deciding factor is whether that path carries **assurances commensurate with the effect**, documented and monitored.

### Sample Counter-Example Questions

- What if the UI is bypassed completely and the API is called directly?
- What if requests arrive from a compromised internal service?
- What if a call route bypasses the gateway?
- What if a header or claim is caller-supplied data?
- What if inputs are valid yet the resource belongs to another tenant?
- What if a valid message is replayed an hour later or submitted concurrently?
- What if a checking dependency fails, slows down, or returns incomplete data?
- What if policies change while a transaction is in flight?
- What if the feature runs in fallback, migration, or break-glass mode?
- What if client and server parse the same payload differently?

Questions must lead to **concrete verification points**, not generic remarks like "needs stronger security."

## 7. Bypasses via Network, Gateway, and Alternate Ingresses

### Mistake: Placing All Controls at the Gateway

Gateways are helpful for authenticating requests, rate limiting, and normalizing headers. However, an architecture may still expose:

- Directly reachable Kubernetes Service/Pod IPs.
- Secondary ingresses for admin, health, legacy mobile, or partners.
- Internal RPC or gRPC servers listening on separate ports.
- Jobs calling services directly via internal DNS.
- Message consumers modifying data without passing through the gateway.

If protection exists only at the gateway, you must prove all paths not traversing the gateway **cannot achieve equivalent effects**, or enforce commensurate independent controls.

### Defense Pattern

- Restrict ingress with network policies, security groups, firewalls, and service meshes.
- At the target service, verify workload principal, end-user actor when needed, operation, tenant, and resource.
- Trust identity headers only when the gateway binds context securely and backends cannot receive spoofed values from other sources.
- Enforce default-deny rules for ports/endpoints outside the contract.
- Test calls across all real paths: gateway, service DNS, jobs, secondary ingresses, and admin paths.

**Network allow does not equal authorization.** A workload able to connect to a service does not hold permission to call every method on that service.

## 8. Authentication and Authorization Bypasses

This category has high impact because valid proof for action A may be misused for action B.

### Common Paths

| Case | Bypass hypothesis | Expected control |
|---|---|---|
| API checks "logged in" | Client holds valid token yet acts on another object | Resource-level authorization |
| Checks only generic role | User with same role in another tenant | Tenant ownership and access relationship |
| Trusts `X-User-ID` from gateway | Direct caller injects header | Header sanitization and authenticated context |
| JWT has valid signature | Token has wrong issuer/audience or token type | Verify issuer, audience, token type, scope, exp/nbf |
| Valid workload mTLS | Service calls out-of-scope method | Policy on principal + action + resource |
| Admin console with support role | Staff changes MFA without verifying account owner | Recovery workflow, step-up auth, and separation of duties |
| Revoked token | Stale verification cache still accepts | Risk-aligned revocation/TTL |
| Service acting on user's behalf | Service uses own rights exceeding actor's rights | Constrained delegation, confused-deputy defense |

### Example: Checking Against the Real Object

Suppose User A can view their own submission. The API must not decide purely on `role=student`:

```typescript
// Illustrates a target-service guard; not complete application code.
async function getSubmission(
  principal: VerifiedPrincipal,
  submissionId: string
): Promise<Submission> {
  const record = await submissions.findById(submissionId);
  if (!record) throw new NotFound();

  const permitted = await authorization.canReadSubmission({
    userId: principal.userId,
    tenantId: principal.tenantId,
    submissionOwnerId: record.studentId,
    resourceTenantId: record.tenantId,
    submissionId: record.id,
  });
  if (!permitted) throw new Forbidden();

  return selectSafeFields(record);
}
```

In multi-tenant systems, enforce query constraints and/or data-access controls to avoid cross-tenant reads from faulty conditions. Depending on privacy policy, return error codes that avoid revealing out-of-scope object existence.

### Review Questions

- Is policy evaluated **against the actual DB object** or only caller-provided IDs/headers?
- Do other routes reuse the same data-reading function while forgetting to call the guard?
- Can a service account forge requests impersonating any user?
- Does authorization logic differ across GET/list/search/export or HTTP/RPC?
- Are permissions re-checked after data updates or transaction state changes?

## 9. Bypasses via Input Interpretation Mismatches

Some systems protect requests at Layer A while Layer B interprets the same data differently.

### Examples Requiring Normalization

- HTTP methods: `GET` and `POST` routes have different rights; middleware must not allow unverified method overrides.
- Paths: trailing slashes, URL encoding, normalization, and path parameters may be parsed differently by gateways vs. backends.
- Queries: duplicate parameters, filter composition, pagination, and ID arrays.
- JSON: duplicate keys, huge numbers, Unicode normalization, unexpected types.
- Headers: header-name normalization, internal headers injected by clients or concatenated by proxies.
- Content types: same route accepting JSON, form, multipart, or gRPC metadata with inconsistent parsing rules.
- Schema versions: older consumers ignoring new fields or applying defaults that alter security meaning.
- Uploads/imports: fields validated on primary APIs skipped in batch files or CSV schemas.

### Defense Pattern

Define a **single parse and canonicalization contract**, validate at ingress, and ensure fields driving authorization are interpreted identically through execution. If request signing is used, signatures must cover every field capable of altering actions or targets.

Example: the gateway validates `/tenants/school-a/records/27`, while the service reads the tenant from a separate query string. If the two layers use different tenant values, an attacker keeps the permitted route while targeting another tenant's data. The fix is using a single verified context and checking tenant equality against the actual record.

## 10. Bypasses via Message Brokers, Events, and Asynchronous Processing

Message brokers do not independently prove messages originated from a component authorized to cause the effect. Distinguish **permission to publish to a topic** from **permission to perform the business action**.

### Bypassed Control Paths

- Webhook adapter verifies signatures, yet pushes events to the queue without verified context.
- A low-privilege producer emits `payment.settled` onto a shared topic.
- Consumer checks only the event name and grants course access.
- Dead-letter queue lets operators edit and replay payloads while skipping signature checks.
- The same valid event is processed twice because the consumer crashed before ACK.
- Out-of-order events cause an older state to overwrite a canceled state.

### Bypass-Reducing Design

```mermaid
sequenceDiagram
    participant P as Payment provider
    participant G as Webhook gateway
    participant Q as Event broker
    participant C as Enrollment consumer
    participant D as Enrollment + Payment DB
    P->>G: Signed payment event
    G->>G: Verify signature + identity + freshness
    alt Invalid
      G-->>P: Reject / safe retry response
    else Valid
      G->>Q: Authenticated event envelope
      Q->>C: Deliver event
      C->>C: Verify producer authority + schema
      C->>D: Check tenant, order, payment state
      D-->>C: State + owner
      C->>D: Atomic dedupe + grant or no-op
      C-->>Q: ACK after safe processing
    end
```

In this design, if the gateway wraps messages into an internal envelope, protect it with signatures/MACs or trusted transport proof and ACLs, and define which identities can emit which events. A gateway signature does not itself prove a payment settled; the consumer must check business state when needed.

### Key Review Question

If an HTTP route is locked down, can publishing a message directly into the queue produce the exact same effect? If yes, controls at the consumer and broker must match in permissions, provenance, integrity, replay defense, and business rules.

## 11. Bypasses via Internal Tasks, Imports, Migrations, and Support

Operational paths are often granted high privileges for incident handling. This creates long-lived "shortcut" risks.

| Path | Risk | Evaluation question |
|---|---|---|
| Admin portal | Overly broad admin roles | Are view, edit, approve, refund, and MFA changes separated? |
| Support workflow | Skipping user verification | Are there evidence, step-up auth, independent approval, and audits? |
| Bulk import | Inputs bypass API rules | Is every row validated and bound by the same business invariants? |
| ETL/sync | External data sources trusted blindly | Provenance, tenant mapping, conflict resolution, and write rights? |
| One-off scripts | Direct DB access | Code review, change record, short-lived identity, rollback, and audit? |
| Schema/data migrations | DB constraints temporarily disabled | Are financial/authorization invariants preserved during transitions? |
| Break-glass | Disabling controls during incidents | Scope, expiration, owner, monitoring, and post-incident review? |

**Do not assume every admin operation is inherently dangerous or unauthorized.** An emergency flow can be legitimate when designed with proper compensating controls. A bypass exists when a sensitive effect is achieved **without the mandated evidence/permissions**, or when a special path can be abused beyond its scope.

Internal data paths can be protected with transactions, stored procedures, resource policies, Row-Level Security where suitable, separated DB roles, and audits. These layers do not replace API protections, yet limit the damage if one flow misses a check.

## 12. Bypasses via Caches, Stale Sessions, and Unsynchronized State

In distributed systems, different layers observe permission states at different times:

- Gateway caches an `ALLOW` decision per user.
- Target service revokes the user's permission on a resource.
- Worker consumes permission-change events late.
- Sessions or access tokens remain unexpired with old scopes.
- CDNs or apps cache previously rendered private data.

### Design Mistakes to Avoid

1. **Under-scoped cache keys:** keying by user ID without action/resource/tenant causes reusing decisions for other objects.
2. **Excessive TTL on sensitive operations:** allowing refunds/data exports after permissions were revoked.
3. **Invalidations failing to reach all instances:** some nodes continue applying old policies.
4. **Fail-open on PDP errors:** returning ALLOW when permissions cannot be queried to preserve availability.
5. **TOCTOU:** permissions are valid at check time, then revoked or resource ownership changes before commit.
6. **Conflating content caching with permission caching:** serving private data from shared caches to other users.

### Mitigation Approaches

- Key decision caches by principal, action, resource, tenant, context, policy version, and relevant expiry.
- Define maximum revocation-effect windows per action type; critical actions may require near-real-time checks.
- Use transactions or conditional updates for invariants that must hold at write time.
- Separate public reads eligible for approved caching from permission changes or fund transfers needing strong checks.
- Verify states across rollouts, policy changes, key rotations, worker lag, and failovers.

## 13. Bypasses via Concurrency, Race Conditions, and Intermediate States

A control valid for **a single isolated request** can be bypassed when concurrent requests execute or when a workflow spans multiple steps.

### Rate/Limit Race Example

Suppose policy states "each order may be refunded at most once." Two workers concurrently read `refunded=false` before either updates; checking and writing separately allows both to issue refund commands.

Control pattern:

```sql
UPDATE payments
SET refund_state = 'requested',
    version = version + 1
WHERE id = :payment_id
  AND refund_state = 'eligible'
  AND version = :expected_version
RETURNING id;
```

In this example, only one update wins on the same version/state per DB and transaction semantics. Calls to external payment processors must additionally use **idempotency keys**, outbox, or proper transaction orchestration; the SQL statement alone does **not** guarantee single external refunds.

### State Review Questions

- Can two concurrent paths create duplicate permissions/side effects?
- Is there an "already verified" but uncommitted window where another request can interleave?
- Can a late-arriving event move a resource from a restricted state back to an allowed state?
- Do retries reuse the same idempotency key or generate a fresh request?
- If one step fails, does the system leave granted credentials/permissions unrecorded?
- Does rolling back re-open revoked permissions or keys?

A bypass can arise purely from **operation ordering**, even when every individual check exists in source code.

## 14. Bypasses via Dependency Failures and Fallback Modes

Security controls can depend on Identity Providers, Policy Decision Points, KMS, databases, message verifiers, risk engines, or audit services. Network faults/timeouts can push execution down unexpected branches.

| Scenario | Dangerous handling branch | Safe design |
|---|---|---|
| PDP timeout | `catch { return ALLOW }` | DENY unverified actions; context/TTL-scoped cache per policy if valid |
| Identity provider outage | Allow access without session | Continue only verified sessions within policy limits |
| KMS cannot decrypt | Skip signature/MAC checks | Reject new messages or use policy-protected cached keys |
| Audit service outage | Drop recording of sensitive actions entirely | Durable outbox/logging and clear risk-based behavior |
| Rate limiter outage | Limit becomes unlimited | Fallback limits and hard thresholds at ingress/backend |
| New policy not rolled out to all nodes | Some nodes honor old permissions | Versioned rollouts, readiness checks, fail-safe, post-change tests |
| Config parse error | Default to `allow-all` | Validate config at startup, fail startup, or disable risky operations |
| Health/debug mode | Open unauthenticated endpoints to "put out fires" | Separate privileges and monitored admin channels |

**Fail securely** does not always mean halting the entire service. A fallback may accept previously verified, still-valid evidence within an approved timeframe. It must never synthesize **new permissions** simply because verification failed to respond.

## 15. Reconcile Controls Across All Enforcement Points

A helpful review technique is building a **control coverage matrix**. Each row is a path to an effect; each column is a mandatory control.

| Path creating `enrollment.active` | Source authentication | Tenant/resource permissions | Payment check | Anti-replay | Audit |
|---|---|---|---|---|---|
| HTTP enrollment API | Gateway + service | Service PEP | Service/DB | Transaction | Outbox |
| Payment webhook → consumer | Webhook signature + event identity | Consumer policy | DB/payment ledger | Inbox/dedupe | Event log |
| Admin adjustment | Admin MFA/step-up | RBAC + approval | Approved exception reason | Idempotent command | Controlled audit |
| Bulk import | Workload identity | Tenant mapping and rights | Per-row validation | Unique constraint | Job audit |
| Restore/migration | Operator identity | Change approval, restricted rights | Reconciliation when needed | Safely re-runnable | Change record |

This is a **sample matrix**, not proof that controls are implemented. Reviewers must replace each cell with **concrete enforcement locations**, evidence links, and accountable owners. Blank cells or "trusted internal" notes are signals requiring investigation.

### Criteria for a "Controlled" Cell

- A real component enforces the condition, not merely prose documentation.
- Decision inputs come from sufficiently trusted sources.
- Controls run at the right step prior to side effects.
- Both positive and negative tests exist for that path.
- Failure behavior when the control dependency errors is defined and tested.
- An owner and update process exist when the architecture changes.

## 16. Code Example: Centralizing Controls at the Business Write Boundary

This example illustrates a shared command handler used by both HTTP and event consumers, avoiding two divergent copies of business invariants.

```typescript
type VerifiedActor = {
  principalId: string;
  kind: "user" | "workload" | "admin";
  tenantId: string;
  scopes: ReadonlySet<string>;
};

type ActivateEnrollment = {
  enrollmentId: string;
  paymentId: string;
  idempotencyKey: string;
};

// Pseudocode: caller context must be constructed by middleware/consumer
// after verifying tokens, mTLS, event signatures, and trusted provenance.
async function activateEnrollment(
  actor: VerifiedActor,
  command: ActivateEnrollment,
): Promise<void> {
  if (!actor.scopes.has("enrollment:activate")) {
    throw new Forbidden();
  }

  await db.transaction(async (tx) => {
    const enrollment = await tx.lockEnrollment(command.enrollmentId);
    if (!enrollment || enrollment.tenantId !== actor.tenantId) {
      throw new Forbidden();
    }

    const sourceAllowed = await policy.canActivateEnrollment({
      principalId: actor.principalId,
      principalKind: actor.kind,
      enrollment,
      action: "enrollment:activate",
    });
    if (!sourceAllowed) throw new Forbidden();

    const paid = await tx.hasSettledPayment({
      paymentId: command.paymentId,
      enrollmentId: enrollment.id,
      tenantId: enrollment.tenantId,
    });
    if (!paid) throw new InvalidState();

    const firstExecution = await tx.reserveIdempotencyKey({
      scope: "enrollment:activate",
      actorId: actor.principalId,
      commandKey: command.idempotencyKey,
      requestDigest: digestCanonicalCommand(command),
    });
    if (!firstExecution) return; // only after verifying payload match

    await tx.activateEnrollmentIfPending(enrollment.id);
    await tx.enqueueOutboxEvent({
      type: "enrollment.activated",
      enrollmentId: enrollment.id,
    });
  });
}
```

This snippet is **not a complete library**: `reserveIdempotencyKey` must distinguish completed, in-flight, and duplicate IDs with mismatched payloads; transactions must guarantee atomic business effects. Depending on the threat model, policies must evaluate consistently with resource state, and actor identities must be issued appropriately per path.

The architectural point is: HTTP handlers or event consumers pass only **verified contexts**, while critical invariants live in the shared business/transaction layer. Independent controls must still guard ingress, brokers, and gateways at outer boundaries.

### When Cannot Everything Fit Into One Function?

Administrative transactions may require different approvals than standard APIs. In that case, design a separate command/action with **defined invariants and exception permissions**, using the same data-layer safety checks alongside audits, time bounds, and accountable owners. Never expose a `skipAuthorization=true` flag controlled by callers.

## 17. Checking Bypass Paths with a Simple Attack Graph

Use an **attack graph** to ask whether a low-privilege principal can reach a sensitive asset without passing mandatory conditions.

```mermaid
flowchart TD
    A["Low-privilege caller"] --> B{"Entry path?"}
    B --> H["HTTP Gateway"]
    B --> Q["Message Queue"]
    B --> J["Batch/Support"]
    H --> P1["PEP: authn + authz"]
    Q --> P2["Consumer proof + authz"]
    J --> P3["Privileged workflow approval"]
    P1 --> D{"Domain invariant"}
    P2 --> D
    P3 --> D
    D -->|Pass| S["Commit side effect"]
    D -->|Fail| R["Reject + audit"]
```

Every branch reaching `S` must traverse a valid chain of controls. If any path from `Low-privilege caller` to `Commit side effect` misses an authorization/business node, that is a bypass hypothesis requiring resolution.

### Using Hypotheses Instead of "Attempted Attacks"

During design reviews, participants can write:

> If the `reporting` service holds direct `INSERT` rights on the enrollment table, it can bypass payment checks in the Enrollment API. We must inspect `reporting`'s DB privileges and verify in a test environment that update statements are denied.

This is an actionable finding: it identifies **source**, **path**, **impact**, **bypassed control**, and **verification method**, without touching production.

## 18. Designing Test Cases to Prove Paths Are Blocked

### Negative Test Matrix

| Test | Condition | Expected outcome |
|---|---|---|
| Missing authentication | Call protected endpoint without token | DENY, no side effects |
| Wrong audience | Valid token issued for another service | DENY |
| Cross-tenant | Tenant A principal accesses Tenant B resource | DENY from service/data layer |
| Right workload, wrong operation | Read-only workload attempts write | DENY |
| Gateway bypass | Internal path straight to backend | Blocked at network/PEP, or backend enforces full controls |
| Wrong event producer rights | Low-privilege producer emits sensitive event | Rejected, no side effects |
| Message replay | Same event ID/body delivered twice | Effect executes at most once |
| Duplicate ID, altered body | Different payload reuses same idempotency key | DENY or conflict, audited |
| Unauthorized bulk import | Another tenant's record injected in batch | Record rejected, no cross-tenant write |
| Support bypass | Staff lacks approval to alter MFA | DENY |
| Policy timeout | PDP does not respond | Never auto-grants new permissions |
| Stale permission cache | Revoke permission, then invoke sensitive task | Respects policy revocation window |
| Concurrent requests | Same order activated/refunded twice | Cannot violate business invariants |
| Rollback/break-glass | Operational flag toggled in test environment | Never becomes an unaudited or unbounded path |
| Parser mismatch | Duplicate keys, method/path variants | Rejected or interpreted identically |
| Debug endpoint | Call secondary port bypassing main PEP | Achieves no sensitive effect |

**Checking HTTP 403 status alone is insufficient.** Verify that database state, message outboxes, background jobs, caches, and downstream effects remain unchanged. An API can return an error yet still have persisted writes before noticing the violation.

### Contract Tests Across Multiple Entry Points

The same invariant can be verified with a test suite running across HTTP, RPC, events, admin, and imports. Tests use dummy data and minimal permissions; for sensitive operations, capture before/after state to confirm real outcomes.

### Sensible Fault Injection

In authorized environments, simulate:

- Identity/PDP/KMS/DB disconnections.
- Delayed or stale-version responses from permission services.
- Two requests racing on the same transaction.
- Redelivered, out-of-order, or DLQ-routed events.
- Pods starting without sidecars or partially rolled-out policies.
- Log/audit queues temporarily stalled.

The goal is proving **invariants hold during failures**, while measuring impacts on legitimate users.

## 19. Documenting Findings for Engineering Teams to Fix

Good reviews avoid vague remarks like "bypassable" lacking verification criteria.

### Finding Template

| Field | Content |
|---|---|
| ID | `DR-005-01` |
| Effect | Create `enrollment.active` without confirmed payment |
| Invariant | Granting course access requires settled payment matching tenant/order |
| Hypothesized bypass path | Consumer accepts event from broad topic and writes DB directly |
| Trust boundary | Producer → broker → consumer → DB |
| Existing controls | Signature only at webhook gateway; internal event producer unverified |
| Evidence to collect | Topic ACLs, consumer code, DB permissions, test with unprivileged event producer |
| Impact if true | Unauthorized course access across many accounts |
| Remediation option | Authenticate producers, per-event-type policies, enforce domain invariant inside transaction |
| Owner/closure criteria | Enrollment team; low-privilege producer test must DENY with unchanged DB |

Priority depends on **reachability of the bypass path**, privileges required by the attacker, and business impact. A path accessible only to production operators still requires controls, yet is prioritized differently from an unauthenticated public endpoint.

### Acceptable Evidence to Supply

- Code/architecture links, specific enforcement point names.
- Ingress, IAM, broker ACL, NetworkPolicy, or admission configs.
- Test descriptions, before/after results, and tested build versions.
- Policy versions and relevant `ALLOW`/`DENY` decisions.
- Exception/risk-acceptance records with approver and expiration date.

Never put tokens, passwords, private keys, real user data, or sensitive exploit payloads into tickets.

## 20. Pitfalls When Fixing Bypasses

Discovering a bypass is only the beginning. Fixes themselves can introduce new risks.

### Fixing One Route While Missing Equivalent Routes

Patching `POST /grant` while leaving `POST /bulk-grant` untouched leaves the invariant breakable. Audit the **target effect** and all callers, not only the reported URL.

### Placing Controls at a Layer Lacking Context

The gateway can verify tokens yet has no idea if a resource changed owners. For object-level permissions, services or data layers must evaluate against live authoritative state.

### Writing Overly Broad Rules

For example, blocking all traffic between two namespaces can break identity, metrics, or legitimate business jobs. Defenses require least-privilege policies **backed by legitimate flow evidence**; test both ALLOW and DENY cases.

### Creating Operational Bypasses for Incident Fixes

Flags like `disableAuth` or `allowAllOnError` are often added "temporarily." Replace them with break-glass processes featuring strong identity, precise scopes, expirations, audits, and automatic closure—never an arbitrary remote toggle env var.

### Trusting a Weak Signal as a Strong Control

`X-Forwarded-For`, internal IPs, pod names, decoded-but-unverified JWTs, or signatures from arbitrary public keys do not prove authority to perform an effect. Policies must bind **trusted sources** to **specific permissions**.

### Writing Tests That Mirror the Implementation

A test asserting only that `checkPermission` was called does not prove other paths lack bypasses. Tests must send requests through **real entry points**, measure side effects, and probe wrong tenants, wrong permissions, and dependency faults.

## 21. Practice: Design Review for an Online Learning Platform

### Context

An online learning app has learners, instructors, school admins, and a payment partner. The `enrollment` service manages course access. To transition to `active`, a learner must pay for the right order, or an authorized admin must hold an approved exception.

Proposed design:

1. Frontend calls the gateway; gateway verifies JWT and rate-limits.
2. `Enrollment API` checks scope `enrollment:write` and writes the record.
3. Payment provider sends webhooks to `payments-webhook`; adapter emits events to topic `events`.
4. `Enrollment Consumer` receives `payment.succeeded` and updates enrollment.
5. Support console has a "Grant Access" button calling an internal admin endpoint.
6. Cronjob syncs learner data into DB from CSV files.
7. When the PDP fails to respond, the gateway uses a long-lived ALLOW cache without resource binding.

### Tasks

1. Write **two invariants** for granting course access and administrative permission changes.
2. Draw a DFD covering all paths reaching `enrollment.active` and mark trust boundaries.
3. Build a control table covering HTTP API, webhook, consumer, support, CSV import, and DB.
4. Analyze bypass risk when a low-privilege producer writes to the `events` topic.
5. Point out risks when `enrollment:write` is not paired with tenant and order-record checks.
6. Design handling for slow/failing PDP without auto-granting new permissions.
7. Propose handling for concurrent requests and duplicate events.
8. Write at least six negative tests: wrong tenant, wrong sender, wrong token audience, unauthorized batch import, policy timeout, race condition.
9. Define pre-release acceptance criteria and details to store in the review ticket.

### Reference Solution Guide

- **Invariant:** Never create `enrollment.active` without a valid payment tied to the right order/tenant or an approved process exception; every change is audited.
- **HTTP path:** verify JWT at gateway and service, check scope, tenant, ownership, payment state, and perform atomic update.
- **Webhook path:** verify signature/timestamp/event ID; emit internal events solely using authorized identities.
- **Consumer path:** verify producer and event-type rights, validate order/payment against authoritative source, use inbox/dedupe and business transactions.
- **Support path:** admin holds appropriate role, step-up/approval for special cases, auditing, and no path skipping all controls.
- **Import path:** authenticate job identity, validate records, enforce tenant scoping, and run the same business invariants.
- **Data path:** narrow direct DB write privileges, conditional transaction updates, and proper constraints.
- **On PDP outage:** grant no new permissions due to missing data; use verified context/TTL-bounded cached decisions only if policy permits, being extra cautious for sensitive tasks.

### Advanced Discussion

If an admin genuinely needs to grant free access for a scholarship program, design a **distinct action** like `grant-scholarship-enrollment` with separate permissions, rationale, quotas, and approvals. It should neither fabricate a settled payment nor pass through a "skip payment check" flag on the standard flow. This reduces the risk of turning business exceptions into uncontrolled bypasses.

## 22. Control Bypass Review Checklist

- [ ] Sensitive effects are identified and testable invariants are written.
- [ ] All entry paths and side-effect paths are mapped, including RPC, brokers, jobs, and admin tools.
- [ ] Trust boundaries and origins of identity/tenant/resource context are identified.
- [ ] Ways a low-privilege attacker might pick alternate paths, inputs, or orderings are enumerated.
- [ ] PEPs exist on all controlled paths; never relying solely on UI/gateway.
- [ ] Authentication checks are separated from action- and resource-level authorization.
- [ ] Mechanisms bound scope and prevent compromised services/workloads from abusing broad rights.
- [ ] Data access/import/export/search/cache enforce appropriate tenant and object-ownership checks.
- [ ] Message consumers verify emitter provenance, event type, freshness, and business invariants.
- [ ] Replay, concurrency, idempotency, and intermediate-state controls exist.
- [ ] Safe behavior is defined for all error/timeout/cache/rollback/break-glass branches.
- [ ] Clients cannot self-assert privileged metadata without verified proof.
- [ ] Bypasses are tested via alternate ingresses, secondary routes, events, batches, and DB permissions.
- [ ] Verified that denial means **no side effects occur**, not just HTTP status codes.
- [ ] Findings include evidence, owners, severity, remediation options, and closure tests.
- [ ] Post-fix controls are deployed uniformly across instances with proper telemetry.

## 23. Key Takeaways

**Finding control bypass paths** in a design review means working backward from **the protected effect** to uncover every route a caller could take to produce that effect, then reconciling controls across every route. The hard part is not listing numerous security products, but proving the right identity, right permissions, right data, and right timing at **every enforcement point**.

A trustworthy architecture must withstand alternate paths (secondary APIs, queues, imports, admin tools), anomalous states (stale caches, duplicate events, races), dependency failures (PDP/KMS/identity timeouts), and single-component compromise. Only when invariants hold across both normal and failure flows do controls genuinely protect the system against bypasses.
