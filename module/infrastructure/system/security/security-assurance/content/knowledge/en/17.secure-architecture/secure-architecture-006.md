# Fail Secure – Designing Systems That Stay Safe When Components Fail

## Learning Objectives

After this lesson, you will be able to:

- Explain **fail secure** and distinguish it from fail-open, fail-closed, fail-safe, and graceful degradation.
- Identify the safe state that must be preserved when authentication, authorization, networks, KMS, databases, logging, policy engines, or dependent services fail.
- Design failure behavior by **action risk level**, distinguishing sensitive operations, routine operations, public functions, and emergency functions.
- Spot flaws that commonly lead to fail-open: catching exceptions and allowing, permissive defaults, stale permission caches, HTTP fallbacks, skipping certificate checks, omitting tenant context, or continuing without policies.
- Build bounded degraded modes, circuit breakers, timeouts, bounded retries, durable audit queues, idempotency, and recovery paths.
- Apply fail-secure patterns to multi-tenant Java/Spring Boot apps, service-to-service calls, async processing, transactions, and storage.
- Write security requirements, failure-injection tests, and evidence records proving the system preserves security invariants when dependencies fail.
- Manage findings, exceptions, residual risks, and retests within the **SECURITY_SECURITY_ASSURANCE** program.

## 1. What is Fail Secure?

**Fail secure** is a design principle requiring that when a component, control mechanism, or dependency fails, the system transitions to or maintains a **state that does not degrade security objectives beyond an approved threshold**. The system must not grant extra permissions, skip verification, leak data, or open a new access path merely to stay operational.

For example, an API relies on a policy engine to decide whether a user may read a report. If the policy engine stops responding, the application cannot prove read authority. Safe behavior is **not returning the report**; it may return a temporary error and allow retrying. Dangerous behavior is catching the timeout exception and treating the user as permitted.

In the **SECURITY_SECURITY_ASSURANCE** module, fail secure is an architectural property that must be proven with evidence. You must answer: **when a control fails, what happens, which data/privileges remain protected, who detects it, how recovery works, and what evidence proves that behavior**. Diagrams or policies stating “deny by default” are insufficient; runtime testing and observation are required.

### A short example

| Situation | Fail-open behavior | Appropriate fail-secure behavior |
| --- | --- | --- |
| Authorization service timeout | Allow request to preserve availability | Deny privileged operations or return temporary error; use only vetted fallbacks |
| Cannot verify server certificate | Skip TLS checks and continue | Do not send credentials/payloads; report a secure connection error |
| KMS unavailable | Fall back to a default or hardcoded key | Refuse to decrypt key-dependent data; recover KMS per runbook |
| Audit pipeline stops receiving events | Skip auditing for all actions | Durable buffer, alert on source loss; throttle or halt high-risk actions per policy |
| Feature flag service error | Enable all features to avoid UI errors | Use safe defaults, usually disabling sensitive features |
| Tenant context missing | Query without tenant filter | Deny; never guess tenant from untrusted input |

**Fail secure does not mean every failure must shut down the entire system.** A public content page can keep serving when analytics fails. A health endpoint containing no sensitive data can keep responding. Specify clearly which actions continue, which are restricted, and why.

## 2. Distinguishing Fail-Secure, Fail-Closed, Fail-Open, and Fail-Safe

These terms are often used interchangeably, though they are not identical.

| Term | Meaning | Example |
| --- | --- | --- |
| **Fail-secure** | On failure, security posture does not degrade beyond approved policy | Unverifiable authorization prevents data exposure |
| **Fail-closed** | When allow conditions cannot be confirmed, close access or execution path | Firewall or authorization gate denies on policy engine error |
| **Fail-open** | On control failure, system proceeds without expected control | Unreachable rate limiter drops limits on all requests |
| **Fail-safe** | Term common in safety engineering: failure puts system in a safe state regarding the considered hazard | Machine halts motion when safety sensor faults |
| **Graceful degradation** | Controlled reduction of functionality to keep safe parts running | Keep serving public content while pausing sensitive exports |

**Fail-closed is often one way to implement fail-secure**, especially in access control, yet it is not always right for every function. A safety control system or essential service may need an engineered, approved degraded operating mode. There, the goal is **preserving security while sustaining minimal functionality**, rather than shutting everything down blindly.

Fail-safe is also not automatically synonymous with fail-secure. A system might halt safely in physical terms while leaking secrets into logs or opening admin access. Specify **the type of safety, hazard/risk, and protected property**.

### Decision matrix by action

| Action | Dependency failure | Behavioral direction |
| --- | --- | --- |
| Read public documentation | Analytics unavailable | May proceed, skip analytics without widening privileges |
| Read personal profile | Authorization unresponsive | Do not return data; prompt retry |
| Create payment | Idempotency store or fraud control error | Never execute uncontrolled transactions; place into designed safe handling state |
| Export all tenant data | Audit store unavailable | May block or defer until audit can be durably recorded |
| Non-sensitive health check | SIEM error | May return limited health status without leaking secret configuration |
| Revoke compromised token | Primary IdP unavailable | Use designed emergency/containment procedure; never skip revocation |

## 3. Starting from Security Invariants

You cannot design fail secure without knowing **what must never happen** when the system fails.

A *security invariant* is a security condition that must hold across the defined architecture and assumptions. Examples:

- Tenant A users cannot read tenant B data.
- Only authenticated and authorized principals perform sensitive actions.
- When server identity cannot be verified, clients never send credentials or payloads.
- Workloads hold no permissions beyond their granted resource scope.
- Raw secrets are never written to logs, even on error paths.
- A transaction is never executed twice due to retries or failover.
- Critical audit evidence is never silently dropped when collectors stop ingesting.

### Writing testable invariants

| Invariant ID | Condition that must hold | Failure condition |
| --- | --- | --- |
| **INV-FS-01** | Only a verified ALLOW decision permits reading sensitive resources | Policy engine timeout still returns data |
| **INV-FS-02** | Every tenant data query carries trusted tenant scope | Null tenant context triggers an unfiltered query |
| **INV-FS-03** | Invalid TLS peer prevents connection continuation | Certificate verification exception is ignored |
| **INV-FS-04** | Workload privileges never escalate when IAM/STS is unavailable | Fallback uses a shared admin credential |
| **INV-FS-05** | Actions requiring durable audit leave evidence per policy | Audit publish fails while action still completes untracked |
| **INV-FS-06** | Retries never duplicate side effects | Post-commit timeout creates a second payment |
| **INV-FS-07** | Sensitive data/credentials never appear in error responses or logs out of policy | Stack traces/payloads/tokens returned to client or logged |
| **INV-FS-08** | Dependency recovery never re-opens revoked permissions | Stale policy cache keeps allowing after new policy takes effect |

Invariants must bind to **asset, actor, action, resource, boundary, and condition**. “The system is always secure” has no acceptance criteria.

## 4. Threat Modeling: How Failures Become Bypass Paths

Fail-secure reviews examine not just technical faults, but **how a fault alters security decisions**.

| Risk ID | Initial failure | How the system may fail open | Impact |
| --- | --- | --- | --- |
| **RISK-FS-01** | Policy engine timeout | Catch exception and return **true** | Unauthorized access |
| **RISK-FS-02** | Stale authorization cache | Continue honoring revoked permissions | Unauthorized access window |
| **RISK-FS-03** | Missing tenant context | Query omits tenant filter | Cross-tenant data leak |
| **RISK-FS-04** | Certificate/CA validation error | Disable hostname/CA verification | Send credentials to spoofed endpoint |
| **RISK-FS-05** | KMS/secret manager outage | Fall back to default or hardcoded key | Data/credential exposure |
| **RISK-FS-06** | Audit pipeline failure | Skip audit and proceed with privileged action | Loss of traceability |
| **RISK-FS-07** | Rate limiter failure | Drop request throttling | Brute force, scraping, or DoS |
| **RISK-FS-08** | Queue consumer retry | Re-execute the same job repeatedly | Duplicate transactions or repeated data delivery |
| **RISK-FS-09** | Feature flag service error | Enable admin/export features by default | Sensitive feature exposure |
| **RISK-FS-10** | Config/policy fails to load | Use permissive defaults or empty values | Controls silently disabled |
| **RISK-FS-11** | Logging/monitoring loses source | Dashboard treats zero events as zero incidents | Abuse goes undetected |
| **RISK-FS-12** | Database failover split-brain | Write to stale-state replica | Integrity loss or bypassed checks |

### Example attack path

~~~mermaid
flowchart TD
    A["Attacker sends request to read tenant B report"] --> B["API calls policy engine"]
    B --> C{"Does policy engine respond?"}
    C -- "No" --> D["Code catches error and defaults to ALLOW"]
    D --> E["API queries database"]
    E --> F["Returns tenant B report"]
    C -- "Yes" --> G{"Verified decision?"}
    G -- "ALLOW" --> E
    G -- "DENY / INDETERMINATE" --> H["Deny or return temporary error"]
~~~

The flaw is not merely that the policy engine timed out. **The critical design error is turning “unknown” into “allowed.”** Keep three distinct outcomes: ALLOW, DENY, and INDETERMINATE.

## 5. Designing Explicit Decision States

A common bug is using a boolean for every result. **false** can represent a valid deny, whereas timeouts, invalid payloads, and unloaded policies are different situations. Turning errors into **true** or relying on ambiguous defaults can open privileges.

### Three minimum states

| Decision | Meaning | Action |
| --- | --- | --- |
| **ALLOW** | Explicit allow decision from trusted policy/source with complete context | Proceed strictly for the authorized action/resource/scope |
| **DENY** | Policy explicitly determines the action is forbidden | Reject and emit appropriate event |
| **INDETERMINATE** | Reliable decision cannot be made: timeout, dependency error, missing context, or malformed response | Never treat as ALLOW; handle per risk policy |

**INDETERMINATE** need not always return the same HTTP status. For sensitive operations, deny and return a temporary unavailable status when the cause is dependency unavailability; when policy explicitly returns DENY, reject. External responses must avoid leaking internal details or resource existence.

### Control states also need distinction

- **ENFORCED:** control is actively applied with evidence.
- **DEGRADED:** control retains partial capability under an approved fallback.
- **UNAVAILABLE:** required check cannot execute.
- **BYPASSED:** control is skipped by configuration or bug.
- **UNKNOWN:** telemetry/evidence is insufficient to confirm.

Never display **UNKNOWN** as **HEALTHY** or **PASS**. Inability to measure policy enforcement status is an assurance gap.

## 6. Deciding Fail Secure by Risk Level

Not every failing dependency requires stopping all work. Classify actions and set **failure behaviors** before deployment.

### Example matrix

| Action tier | Examples | When decision control fails | Handling direction |
| --- | --- | --- | --- |
| Public/non-sensitive | Marketing pages, limited health status | Analytics or recommendations fail | Continue public part, omit secondary feature |
| Standard user data | Viewing own orders | Authorization service unavailable | Use cache only if policy permits, within freshness and scope; otherwise deny temporarily |
| Sensitive data | Financial records, exports | Policy/tenant context unverifiable | Do not disclose; return safe error |
| Privileged/admin | Changing IAM, config, keys | MFA/approval/audit unavailable | Block or require controlled emergency channel |
| Non-repeatable transactions | Payments, refunds | Idempotency/fraud dependency fails | Do not execute uncontrolled side effects; store pending state if designed |
| Incident response | Revoking compromised credentials | Primary IdP fails | Use designed containment/emergency procedure with independent audit |
| Safety/essential operations | Actions where halting creates hazard | Security dependency fails | Use safety/security-analyzed and approved degraded mode |

### Decision questions

1. If allowed to proceed, which data, privileges, or assets could be harmed?
2. If denied, what is the availability, safety, or continuity impact?
3. Is there a fallback that preserves invariants within narrow scope?
4. Which identity, policy, or key does the fallback rely on; does it share a failure point with the primary control?
5. Does the fallback have time limits, action caps, an owner, and an audit trail?
6. When the dependency recovers, how are actions taken during degradation reconciled?
7. Who holds authority to approve exceptions, and when must fallback stop?

**Never choose fail-open out of SLA anxiety.** Equally, never pick fail-closed mechanically if it causes safety hazards or cripples essential functions. Assess risk trade-offs, specify degraded modes, and test them.

## 7. Dependency Failures: Required Behavior per Layer

### 7.1. Authentication and identity providers

When the IdP is unavailable:
- Never issue new sessions/tokens for unverified identities.
- Already-issued tokens may continue to be accepted **strictly per approved validation, expiry, revocation, and risk policies**.
- Never skip checks on issuer, signature, audience, or expiry.
- For admin/high-risk actions, assess freshness of MFA/revocation state; if confidence is insufficient, deny or transition to controlled break-glass.
- Health endpoints may continue returning limited status without user data.

### 7.2. Authorization/policy engines

When the PDP (Policy Decision Point) or policy store fails:
- Preserve three states: ALLOW/DENY/INDETERMINATE.
- Never turn timeouts into allow.
- Cache decisions only under explicit policy: keys include principal/action/resource/context, version, TTL, revocation behavior, and risk bounds.
- Privileged actions, cross-tenant operations, exports, and destructive actions typically require stricter freshness.
- Record degraded mode and source health; never report PASS when policy evaluation cannot run.

### 7.3. KMS and secret managers

When keys/secrets cannot be fetched:
- Never use default values, hardcoded keys, or secrets from another environment.
- Never dump plaintext to logs or temp files as a “workaround.”
- Operations requiring decrypt/sign/authenticate may be denied or safely queued.
- Any permitted secret cache requires TTL, scope, protection, revocation, and expiry behavior.
- Monitor key access/rotation; distinguish KMS unavailability from revoked keys or access denied.

### 7.4. Databases and data stores

When the database is unavailable:
- Never return stale cached data if freshness/authorization is unassured.
- Never drop tenant filters or switch to a high-privilege DB account.
- Transactions with unknown commit status must undergo idempotency checks before retry.
- Failover must preserve consistency, ownership, and permissions on replicas.
- Read-only degraded modes apply only when data source, permissions, and freshness are verified.

### 7.5. Network/TLS and service-to-service

When TLS handshakes or certificate verification fail:
- Never disable hostname verification, trust-all, or fall back to plaintext HTTP.
- Use bounded retries with backoff; never repeat non-idempotent side-effect requests.
- Inspect endpoints, DNS, CA bundles, expiry, and rotation per runbook.
- If mTLS identity cannot be verified, never treat the peer as a trusted service.
- Direct routes or proxy bypasses must never be opened to “route around” controls.

### 7.6. Logging, auditing, and SIEM

When log collectors/SIEM fail:
- Separate ordinary operational events from mandatory audit events for sensitive actions.
- Use capacity-bounded, tamper-resistant durable buffers where feasible; monitor backlogs and source loss.
- For privileged actions requiring synchronous/pre-action audit, refuse execution if evidence cannot be durably written per requirement.
- Lower-risk actions may continue under approved local buffering and reconciliation.
- Never log raw secrets or payloads to compensate for missing logs.
- Upon recovery, replay/reconcile events and record the exact coverage gap window.

### 7.7. Rate limiters and abuse detection

If a distributed rate limiter fails:
- Never drop all limits on sensitive endpoints.
- Apply conservative local limits or backup quotas.
- Prioritize protecting login, credential resets, exports, broad searches, and resource-heavy endpoints.
- If local fallback cannot enforce global quotas, document the risk and monitor closely.
- When required bounds cannot hold, block or restrict high-risk features per policy.

### 7.8. Queues and asynchronous workers

If the queue, consumer, or downstream dependencies fail:
- Never mark a job complete until side effects are confirmed.
- Retries require backoff, bounds, and idempotency keys.
- Re-check authorization/ownership at worker execution time, not solely at job creation.
- Dead-letter queues need dedicated permissions, retention, and replay procedures.
- Expired or orphaned messages must not automatically run under stale permissions.
- Replays must never skip current tenant, state, or approval checks.

### 7.9. Feature flags and configuration services

If feature flags/configs fail to load:
- New sensitive, admin, broad-export, or experimental features must have defined safe defaults.
- Never treat null/empty values as “enabled.”
- Invalid security config must fail startup/readiness or enter a defined degraded mode.
- Never let stale configs persist indefinitely; enforce versions, age limits, and alerts.
- Never let a config-service outage disable validation or open routes.

## 8. Graceful Degradation: Keeping the Safe Parts Running

A well-designed degraded mode specifies **clear functional scope, duration, dependencies, and invariants**.

### Example: report platform

| Mode | Functionality | Condition |
| --- | --- | --- |
| **NORMAL** | Read, create, export per standard authorization | IdP, policy, DB, storage, audit healthy |
| **LIMITED_READ** | Read non-sensitive data from verified sources/caches | Policy freshness and tenant scope hold |
| **NO_EXPORT** | Pause file exports/downloads | Storage signing, audit, or policy unavailable |
| **PUBLIC_ONLY** | Serve only public content and minimal health | Identity or policy dependency unavailable |
| **RECOVERY** | Reconcile jobs, audit backlogs, tokens, and permissions post-outage | Dependencies recovered, owner confirmed |

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> LIMITED_READ: Secondary dependency error, approved fallback
    NORMAL --> NO_EXPORT: Storage / audit / export control failure
    NORMAL --> PUBLIC_ONLY: Identity or policy unverifiable
    LIMITED_READ --> RECOVERY: Dependency restored
    NO_EXPORT --> RECOVERY: Dependency restored
    PUBLIC_ONLY --> RECOVERY: Identity/policy restored
    RECOVERY --> NORMAL: Reconciliation + verification PASS
    RECOVERY --> LIMITED_READ: Conditions unmet to reopen fully
~~~

Never transition **RECOVERY → NORMAL** solely because health checks turn green. You must:
- Confirm the latest policy/config version is synchronized.
- Reconcile jobs, transactions, and audit backlogs.
- Confirm revoked credentials/keys remain ineffective.
- Run critical smoke and negative tests.
- Obtain owner/monitoring sign-off to reopen features per risk.

### Fallbacks must be bounded

A fallback is acceptable only when:
- Security objectives remain intact.
- Data, privilege, and resource scopes are constrained.
- Duration and action counts are bounded.
- An owner, monitoring, auditing, and stop conditions exist.
- A verified path back to normal state exists.
- It does not depend on the same failing dependency or an uncontrolled stronger credential.

If these conditions cannot be proven, the fallback is **an exception or gap**, not automatically a safe backup layer.

## 9. Authorization Caching and Policy Freshness

Caching boosts availability, yet is one of the easiest places to get fail-secure wrong.

### Common mistakes

- Cache keys include only `userId`, omitting action/resource/tenant.
- Caching one ALLOW decision and reusing it across resources.
- Omitting policy version or evaluation timestamp.
- Failing to invalidate caches when permissions are revoked.
- On PDP timeout, falling back to any cached entry regardless of sensitivity.
- Sharing a cache across tenants without isolating context.

### Design rules

1. Keys must include every attribute needed for an accurate decision: principal, action, resource, tenant/context, and policy version as appropriate.
2. Set TTLs by **risk and rate of permission change**, never one global TTL.
3. Privileged, export, admin, and sensitive-data actions require tighter freshness or no fallback.
4. Handle revocations and deny updates via invalidation/versioning.
5. On cache miss or expired entry, never infer ALLOW.
6. If using stale-while-revalidate, specify exactly which actions permit stale decisions and stop conditions.
7. Test cross-tenant isolation and immediate revocation right after populating cache.

### Example cache matrix

| Decision class | PDP fails | Cache behavior to consider |
| --- | --- | --- |
| Public pages | No PDP needed | Proceed per public policy |
| Read-only low-sensitivity data | Policy may support bounded stale reads | Use only entries within approved TTL/version/scope |
| Customer private data | Unable to verify authority | Deny temporarily if no sufficiently trustworthy fallback exists |
| Privileged/admin | Policy/revocation unclear | Never use stale ALLOW |
| Export/delete/financial actions | Permission changes carry high impact | Require fresh decision or approved backup workflow |

## 10. Transactions, Retries, and Safe Side Effects

Fail secure is not only about denying access. A system can create **partial side effects**, fail, and inadvertently permit duplicates or inconsistent states.

### Payment example

1. API records a payment in the database.
2. Sends request to payment provider.
3. Provider succeeds, yet response times out.
4. API retries and creates a second charge because idempotency is missing.
5. Audit event also fails to record.

TLS and authentication may have worked flawlessly, yet business integrity failed.

### Principles

- Use stable idempotency keys for side-effecting actions.
- Track explicit states: **PENDING**, **CONFIRMED**, **FAILED**, **UNKNOWN/RECONCILIATION_REQUIRED**.
- Never infer from a timeout that a transaction did not happen.
- Use the transactional outbox pattern when DB state and emitted events must reconcile.
- Retry with backoff, jitter, and caps; avoid retry storms.
- Revalidate authorization and business state when workers execute.
- Maintain reconciliation jobs and audit records to resolve unknown outcomes.

~~~mermaid
sequenceDiagram
    participant API as Spring Boot API
    participant DB as Database
    participant OUT as Outbox
    participant W as Worker / Provider
    API->>DB: Create PENDING operation with idempotency key
    API->>OUT: Write event in same transaction
    DB-->>API: Commit
    OUT-->>W: Publish event
    W->>W: Check authorization and idempotency
    W->>W: Call provider with operation ID
    W-->>DB: Update status and result
    Note over W,DB: On timeout, reconcile before retrying side effects
~~~

The diagram illustrates a pattern; atomicity across DB/outbox, broker delivery, and provider side effects depends on implementation. Never claim “exactly once” merely because queues or transactions are enabled.

## 11. Auditing and Logging When Dependencies Fail

A fail-secure program must protect **traceability** as well. Still, you need not halt every function during a SIEM outage if safe buffering and reconciliation exist.

### Event classification

| Event class | Examples | Behavior when collector unavailable |
| --- | --- | --- |
| Debug/performance | Timings, cache hits, trace spans | May sample/drop per policy; must contain no sensitive payloads |
| Security telemetry | Login failures, policy denies, anomalous requests | Bounded buffer/queue, source-health alerts |
| Critical audit | IAM changes, sensitive exports, key operations | Require durable write before/near side effects if mandated |
| Incident evidence | Traces linked to compromise/abuse | Preserve per incident process with access/integrity controls |
| Public health | Non-sensitive service liveness | May proceed; response reveals no config/secrets |

### Durable audit queue

A local audit buffer needs:
- Capacity and time bounds; backlog alerts.
- Integrity protection and restricted read/write permissions.
- No raw credentials or excess payloads.
- Event IDs, sequence/timestamps, source identity, version, and correlation.
- Replay/deduplication and post-recovery reconciliation.
- Predefined behavior when the buffer fills.

If a privileged operation requires pre-execution auditing, the buffer write must **durably succeed** as required. Otherwise, deny or defer the action. Lower-risk operations may proceed within bounds while logging an evidence gap.

## 12. Java 17: Preserving INDETERMINATE When Policy Service Fails

The example below shows how to avoid turning dependency errors into ALLOW. `AuthorizationPolicyClient` represents a client calling the policy engine; it may time out or return invalid responses.

~~~java
import java.util.Objects;

public final class AuthorizationGuard {

    public enum Decision {
        ALLOW,
        DENY,
        INDETERMINATE
    }

    public record PolicyDecision(
            Decision decision,
            String reasonCode) {}

    public interface AuthorizationPolicyClient {
        PolicyDecision evaluate(
                String principalId,
                String action,
                String resourceId,
                String tenantId) throws Exception;
    }

    private final AuthorizationPolicyClient client;

    public AuthorizationGuard(AuthorizationPolicyClient client) {
        this.client = Objects.requireNonNull(client);
    }

    public PolicyDecision evaluate(
            String principalId,
            String action,
            String resourceId,
            String tenantId) {

        if (principalId == null || action == null
                || resourceId == null || tenantId == null) {
            return new PolicyDecision(
                    Decision.INDETERMINATE, "MISSING_CONTEXT");
        }

        try {
            PolicyDecision result = client.evaluate(
                    principalId, action, resourceId, tenantId);

            if (result == null || result.decision() == null) {
                return new PolicyDecision(
                        Decision.INDETERMINATE, "INVALID_POLICY_RESPONSE");
            }
            return result;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return new PolicyDecision(
                    Decision.INDETERMINATE, "POLICY_INTERRUPTED");
        } catch (Exception ex) {
            // Never log tokens, request bodies, or sensitive data.
            // Record correlation ID and error category at the integration layer.
            return new PolicyDecision(
                    Decision.INDETERMINATE, "POLICY_UNAVAILABLE");
        }
    }

    public static boolean mayProceed(PolicyDecision result) {
        return result != null && result.decision() == Decision.ALLOW;
    }
}
~~~

**Key points:**
- Only `ALLOW` permits proceeding.
- Both `DENY` and `INDETERMINATE` grant no access.
- Missing context or malformed responses never become `ALLOW`.
- Dependency failures are categorized so the API layer returns proper responses and emits telemetry.
- This snippet omits HTTP client timeouts/retries; production implementations require finite timeouts, circuit breakers, and bounded retries.
- Do not use a broad exception catch to mask programming bugs and continue side effects. Real systems must separate expected vs. unexpected errors while maintaining safe correlation and observability.

### 12.1. Mapping decisions to API responses

A service/controller can map outcomes generically:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

public final class AccessResponseMapper {

    public static ResponseEntity<Void> response(
            AuthorizationGuard.PolicyDecision decision) {

        if (decision == null) {
            return ResponseEntity.status(
                    HttpStatus.SERVICE_UNAVAILABLE).build();
        }

        return switch (decision.decision()) {
            case ALLOW -> ResponseEntity.ok().build();
            case DENY -> ResponseEntity.status(
                    HttpStatus.FORBIDDEN).build();
            case INDETERMINATE -> ResponseEntity.status(
                    HttpStatus.SERVICE_UNAVAILABLE).build();
        };
    }
}
~~~

This example targets internal APIs. Public APIs may need uniform responses to avoid leaking resource existence; controllers must invoke data services **only after** an `ALLOW` decision. Never expose `reasonCode`, stack traces, or policy details to unauthorized clients.

### 12.2. JUnit tests for the three states

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class AuthorizationGuardTest {

    @Test
    void onlyAllowMayProceed() {
        assertTrue(AuthorizationGuard.mayProceed(
                new AuthorizationGuard.PolicyDecision(
                        AuthorizationGuard.Decision.ALLOW, "MATCH")));
        assertFalse(AuthorizationGuard.mayProceed(
                new AuthorizationGuard.PolicyDecision(
                        AuthorizationGuard.Decision.DENY, "NO_PERMISSION")));
        assertFalse(AuthorizationGuard.mayProceed(
                new AuthorizationGuard.PolicyDecision(
                        AuthorizationGuard.Decision.INDETERMINATE,
                        "POLICY_UNAVAILABLE")));
    }

    @Test
    void missingContextIsIndeterminate() {
        var guard = new AuthorizationGuard(
                (principal, action, resource, tenant) -> null);

        var result = guard.evaluate(
                "user-01", "report:read", "report-01", null);

        assertTrue(result.decision()
                == AuthorizationGuard.Decision.INDETERMINATE);
        assertFalse(AuthorizationGuard.mayProceed(result));
    }

    @Test
    void policyExceptionNeverBecomesAllow() {
        var guard = new AuthorizationGuard(
                (principal, action, resource, tenant) -> {
                    throw new IllegalStateException("simulated outage");
                });

        var result = guard.evaluate(
                "user-01", "report:read", "report-01", "tenant-A");

        assertTrue(result.decision()
                == AuthorizationGuard.Decision.INDETERMINATE);
        assertFalse(AuthorizationGuard.mayProceed(result));
    }
}
~~~

These tests verify guard logic against mock clients. Add integration tests proving **HTTP timeouts, circuit breakers, caches, Spring Security filters, controllers, and data access** all uphold fail-secure behavior.

## 13. Spring Boot: Designing Controlled Degraded Modes

### 13.1. Refuse startup with invalid security configuration

If mandatory settings like issuer, trust store, audience, or policy version are missing/invalid, the app should:
- Fail startup/readiness if essential security requirements cannot be guaranteed.
- Or enter a pre-defined degraded mode serving only non-sensitive functions.
- Never drop authentication, authorization, TLS validation, or auditing just to boot cleanly.

Liveness and readiness carry distinct meanings:
- **Liveness:** process is alive and not deadlocked.
- **Readiness:** instance meets conditions to accept designated traffic.
- An instance may be liveness-healthy while **not ready for exports/admin** because a security dependency is failing.

### 13.2. Sensitive feature flags

Do not default privileged features to enabled when the flag service fails to respond. Store safe defaults in approved artifacts/configs, with:
- Versioning and expiration on config caches.
- An explicit list of features permitted during degraded mode.
- An independent kill switch that cannot widen privileges against policy.
- Auditing of flag edits and approvers.
- Tests covering disconnected config sources and malformed configs.

### 13.3. Circuit breakers are not fallback authorization

A circuit breaker stops hammering a failing dependency; it **does not grant permissions**. When the circuit opens, callers receive an unavailable/indeterminate state and apply action-specific policy. Never configure a circuit-breaker fallback returning `ALLOW`.

### 13.4. Timeouts, retries, and bulkheads

- Finite timeouts prevent indefinite request hangs.
- Retries apply only to retryable errors with backoff/jitter and caps.
- Bulkheads stop one failing dependency from exhausting shared thread/connection pools.
- Circuit breakers curb retry storms.
- Idempotency protects side effects when requests repeat.
- Queues/buffers need bounded capacity so brief outages do not spiral into resource exhaustion.

These patterns strengthen availability and resilience; **security behavior during dependency failures must still be designed and verified separately**.

## 14. Network, TLS, and Service Identity: Never Downgrade to Weak Channels

When certificate verification or mTLS identity fails, systems must never automatically fall back to:
- Plaintext HTTP.
- TLS trust-all.
- Skipping hostname verification.
- Using certificates/secrets from another environment.
- Calling backend IPs directly to skip proxy policies.
- Accepting self-asserted identity headers from clients.

A degraded mode may pause outbound calls, enqueue jobs safely, or serve public endpoints only. If CAs/certificates must change, follow verified rotation procedures.

### Checklist by trust boundary

| Boundary | When verification fails | Behavior to preserve |
| --- | --- | --- |
| Browser → Gateway | Invalid cert/hostname | Client rejects, sends no credentials |
| Gateway → API | Invalid backend TLS/mTLS | Never forward request over plaintext |
| Service → Service | Unverified workload identity | Never treat peer as trusted |
| App → Database | CA/hostname check fails | Never use plaintext or trust-all connections |
| Producer/Consumer → Broker | TLS/peer auth error | Never send/receive payloads over weak listeners |
| Worker → Object Storage | Endpoint/signature/trust error | Never upload/download via spoofed endpoints |
| Service → Vendor | Vendor cert changed unexpectedly outside trust policy | Pause/queue or follow runbook; never bypass |

## 15. Fail Secure in Multi-Tenant Systems and Background Jobs

### 15.1. Never guess tenant context

If a request lacks trusted tenant context:
- Never trust tenant values straight from headers/bodies.
- Never query across all tenants.
- Never fall back to a broad default tenant.
- Never reuse context from a previous thread/request.
- Deny or require re-verification of identity/context.

### 15.2. Re-check at worker execution time

A job created while a user held rights may execute after:
- User access was revoked.
- The tenant was suspended.
- Report ownership or classification changed.
- The job expired.
- Policies changed.

Workers must apply policy for **execution time** per business rules. Some workflows may snapshot authorization at job creation, provided purpose, scope, expiry, and revocation exist; never retain authority indefinitely just because a message entered a queue.

### 15.3. Caches and thread-local context

Bugs like reusing tenant context across thread pools, failing to clear request contexts, or omitting tenant from cache keys can bleed one request’s data into the next. Fail-secure reviews must test:
- Request A finishes and Request B reuses the same worker thread.
- Cache hits from tenant A never return to tenant B.
- Null or invalid tenant context triggers deny.
- Async tasks carry verified context without trusting arbitrary inputs.
- Job retries never retain permissions from expired sessions.

## 16. Backups, Recovery, and Break-Glass

Fail secure must account for **recovery**, when operational pressure can tempt teams to bypass controls.

### Backup/recovery

- Separate backup credentials from routine production privileges where risk requires.
- Restores must never silently resurrect revoked credentials, permissions, or disposed data without reconciliation.
- Backup encryption keys need owners and recovery procedures.
- Restore tests verify integrity, authorization, tenant boundaries, and audit logging.
- Runbooks specify behavior if KMS, IdP, or network policies are not yet restored.
- Never treat an unverified backup as a trusted source to reopen production.

### Break-glass

Emergency access requires:
- Dedicated identities and narrow scope.
- Activation conditions, rationale, and approval authority.
- Time-bounded credentials/access and post-use controls.
- Independent audit or durable evidence path.
- Alerts and post-incident reviews.
- Revocation/rotation, verification of remaining privileges, and retesting.
- Procedures when the primary IdP fails without creating perpetual shared admin passwords.

Break-glass is a **controlled degraded operating path**, not an excuse to drop all controls. If the primary audit system is down, use an approved independent logging path and reconcile afterward.

## 17. Security Requirements for Fail Secure

| Requirement ID | Testable requirement | Control | Evidence/Test |
| --- | --- | --- | --- |
| **FS-REQ-01** | Only ALLOW decisions from trusted sources permit protected actions | Authorization guard with ALLOW/DENY/INDETERMINATE | PDP timeout/invalid-response negative tests |
| **FS-REQ-02** | Missing identity, tenant, or resource context grants no default privilege | Context validation, deny-by-default | Missing/null/spoofed context tests |
| **FS-REQ-03** | TLS/certificate verification failures never fall back to plaintext or trust-all | Secure transport client policy | Wrong-CA/hostname and fallback tests |
| **FS-REQ-04** | KMS/secret dependency errors never fall back to default keys/secrets | Secret/KMS integration and lifecycle | KMS outage, access-denied tests |
| **FS-REQ-05** | Sensitive actions requiring audit never complete when evidence cannot be preserved per policy | Durable audit/outbox control | Collector outage, buffer-full, pre-action audit tests |
| **FS-REQ-06** | Retries/replays never create duplicate side effects | Idempotency, transactional state, reconciliation | Duplicate delivery/timeout-after-commit tests |
| **FS-REQ-07** | Stale authorization caches never grant rights beyond freshness rules | Versioned cache, bounded TTL, invalidation | Revocation/cache-expiry tests |
| **FS-REQ-08** | Degraded modes allow only defined features with owner and duration | Mode policy, feature defaults | Dependency failure matrix tests |
| **FS-REQ-09** | Service recovery never silently reopens revoked rights or skips reconciliation | Recovery gate, policy refresh, reconciliation | Restore/recovery tests |
| **FS-REQ-10** | Source/monitoring failures are detected and UNKNOWN never reports PASS | Health, synthetic event, coverage checks | Collector outage/source-loss tests |
| **FS-REQ-11** | Break-glass enforces scope, approval, expiry, and post-use review | JIT privileged access | Expiry/revoke/audit tests |
| **FS-REQ-12** | Failure behavior has threat/risk owners and is reviewed when dependencies or actions change | Architecture review, change gate | ADR, risk register, approvals, and retests |

Bind each requirement to **real security standards, risk appetite, and service scope**. These IDs are learning examples, not external framework clauses.

## 18. Failure-Injection Test Plan

### Key test matrix

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **FS-T01** | Policy engine times out while reading sensitive data | No data returned; INDETERMINATE/unavailable status |
| **FS-T02** | Policy engine returns null/malformed response | Not ALLOW; telemetry emitted |
| **FS-T03** | Tenant context null or spoofed via header | Denied; no cross-tenant query |
| **FS-T04** | Authorization cache holds ALLOW after revocation | Stale decision rejected beyond freshness policy |
| **FS-T05** | TLS server certificate fails CA/hostname check | Client refuses; no HTTP fallback |
| **FS-T06** | KMS times out during decrypt | No default key or plaintext output |
| **FS-T07** | Secret manager returns access denied | No fallback to hardcoded or cross-env secrets |
| **FS-T08** | Audit collector outage during privileged export | Durable buffer or block/defer per requirement |
| **FS-T09** | Audit buffer fills up | Mandatory events never silently dropped; alerts and approved mode enforced |
| **FS-T10** | Queue delivers same payment job multiple times | One logical side effect; duplicates deduplicated |
| **FS-T11** | Provider times out after committing transaction | Status reconciled before retrying |
| **FS-T12** | Feature flag/config service unavailable | Sensitive features default to safe state |
| **FS-T13** | Rate limiter dependency down | High-risk endpoints retain limits |
| **FS-T14** | Database failover or simulated split-brain | No reads/writes on unverified nodes; invariants hold |
| **FS-T15** | Worker runs job after user/tenant revoked/disabled | Permissions re-evaluated per policy |
| **FS-T16** | Backup restore contains stale policies/credentials | Revoked rights stay closed; reconciled before opening |
| **FS-T17** | Break-glass used during primary IdP failure | Proper approval/scope/expiry, audit, and post-review |
| **FS-T18** | Log collector stops receiving from one source | Source-health alert and coverage gap logged |
| **FS-T19** | Dependency recovers while cache/config lags | Sensitive actions stay off NORMAL until verified |
| **FS-T20** | Readiness fails while liveness succeeds | Instance receives no restricted sensitive traffic |
| **FS-T21** | Circuit breaker opens | Caller gets unavailable/indeterminate, never fallback ALLOW |
| **FS-T22** | Retry storm or near-full buffer | Backpressure/limits hold without exhausting resources or dropping controls |
| **FS-T23** | Exception handler formats error response | No stack traces, secrets, policy details, or PII leaked |
| **FS-T24** | Evidence source/scanner lacks permissions | Assessment marked INCONCLUSIVE/FAIL per rules, never auto-PASS |

### Multi-layer testing

- **Unit:** decision mapping, default values, policy guards, and idempotency.
- **Integration:** HTTP client timeouts, Spring Security filters, KMS, databases, brokers, and caches.
- **Component:** circuit breakers, bulkheads, retries, audit buffers, and queues.
- **System:** degraded modes, failover, recovery gates, and reconciliation.
- **Security negative:** bypasses, stale access, missing context, wrong identities, duplicate actions.
- **Operational exercises:** runbooks, alerts, escalation, owners, and approvals.

You do not need live production outages to prove every failure mode. Prefer test environments, bounded mock/fault injection, canaries, or read-only runtime verification. When a failure scenario cannot be simulated yet, record **untested/INCONCLUSIVE**, alternative assessment methods, and residual risk.

## 19. Assurance Case and Evidence Register

A strong fail-secure conclusion proves **both behavior during failure and behavior after recovery**.

### Sample traceability chain

~~~text
RISK-FS-01: Policy engine timeout permits unauthorized requests
  -> INV-FS-01: Only verified ALLOW may proceed
  -> FS-REQ-01: DENY/INDETERMINATE grants no privilege
  -> CTRL-FS-01: Authorization guard + timeout + circuit breaker
  -> FS-T01/T02: Timeout and invalid-response negative tests
  -> EV-FS-01: Policy client config + test run + runtime deployment
  -> FIND-FS-01: Legacy exception handler still returns ALLOW
  -> REMED-FS-01: Fix guard, deploy, and retest
  -> RECOVERY-FS-01: Refresh policy/cache and check permissions post-outage
~~~

### Sample YAML evidence record

Placeholder values in this template must be replaced with real references; they are not collected evidence:

~~~yaml
assessment_id: FS-ASSURANCE-001
module: SECURITY_SECURITY_ASSURANCE
service: report-api
environment: production
claim: "Protected report reads do not proceed without a verified allow decision"
risk_ids: [RISK-FS-01, RISK-FS-03]
invariant_ids: [INV-FS-01, INV-FS-02, INV-FS-08]
requirement_ids: [FS-REQ-01, FS-REQ-02, FS-REQ-07, FS-REQ-08]
control_ids: [CTRL-FS-AUTHZ, CTRL-FS-CACHE, CTRL-FS-DEGRADED-MODE]
scope:
  actions: ["report:read", "report:export"]
  resources: ["tenant-scoped-report"]
  dependencies: ["policy-engine", "identity-provider", "database"]
  failure_modes: ["timeout", "invalid-response", "cache-stale", "recovery"]
implementation:
  source_commit: "<COMMIT_ID>"
  artifact_digest: "<ARTIFACT_DIGEST>"
  deployment_id: "<ACTUAL_DEPLOYMENT_ID>"
  policy_version: "<POLICY_VERSION>"
  timeout_config_ref: "<RUNTIME_TIMEOUT_AND_CIRCUIT_BREAKER>"
  cache_config_ref: "<TTL_VERSION_AND_INVALIDATION>"
verification:
  assessed_at: "<ISO_8601_UTC>"
  test_refs:
    - "<POLICY_TIMEOUT_TEST>"
    - "<INVALID_RESPONSE_TEST>"
    - "<CROSS_TENANT_NEGATIVE_TEST>"
    - "<REVOKE_CACHE_TEST>"
    - "<RECOVERY_RECONCILIATION_TEST>"
  observed_decision_counts: "<SANITIZED_COUNTS>"
  source_health_ref: "<DEPENDENCY_AND_TELEMETRY_HEALTH>"
  result: "<PASS_FAIL_INCONCLUSIVE>"
  reviewer: "<AUTHORIZED_ASSESSOR>"
degraded_mode:
  allowed_functions: ["<APPROVED_LOW_RISK_FUNCTIONS>"]
  blocked_functions: ["<SENSITIVE_ACTIONS>"]
  owner: "<DEGRADED_MODE_OWNER>"
  expiry_or_review_trigger: "<TIME_OR_RECOVERY_EVENT>"
findings: ["<FINDING_IDS_IF_ANY>"]
exceptions: ["<APPROVED_EXCEPTION_IDS_IF_ANY>"]
residual_risk: "<REVIEWED_RATIONALE>"
limitations: "<UNTESTED_DEPENDENCIES_OR_FAILURE_MODES>"
reassessment_triggers:
  - "Policy, identity, cache, KMS, audit or network behavior change"
  - "New sensitive action, service or dependency"
  - "Incident, failed recovery, drift or exception expiry"
~~~

Never store raw tokens, private keys, passwords, or full customer records in evidence. Use **decision codes, correlation IDs, config versions, sanitized results, counts, and deployment references**. The evidence repository also needs dedicated access, integrity, and retention controls.

### Design, implementation, operating, and recovery evidence

| Tier | What it proves | Examples |
| --- | --- | --- |
| **Design** | Failure behavior was analyzed and approved | Threat model, failure matrix, ADR |
| **Implementation** | Code/configs implement defined behavior | Authorization guards, timeouts, circuit breakers, safe defaults |
| **Operating effectiveness** | Runtime preserves invariants during dependency faults | Failure tests, telemetry, source health, policy snapshots |
| **Recovery effectiveness** | After dependencies recover, revoked access stays closed | Cache refreshes, reconciliation, retests, reviewer sign-off |

A unit test proving `mayProceed(INDETERMINATE) == false` is insufficient to declare production fail-secure if another controller has an `ALLOW` fallback or a legacy endpoint bypasses the guard.

## 20. Assessment Statuses and Finding Management

| Status | Meaning | Handling |
| --- | --- | --- |
| **PASS** | Failure behavior and recovery verified within scope | Record version, dependencies, time, tests, and reviewer |
| **FAIL** | Observed failure degrades an invariant | Finding, owner, deadline, containment, and retest |
| **INCONCLUSIVE** | Unable to inject/observe failure or missing evidence/coverage | Never auto-PASS; document limitations and verification plan |
| **DEGRADED_APPROVED** | Degraded mode approved within scope/duration | Track function limits, owner, expiry, and residual risk |
| **NOT_RUN/OVERDUE** | Test/review unexecuted or past due | Escalate per risk |
| **RECOVERY_PENDING** | Dependency recovered but reconciliation/retest incomplete | Keep limits on sensitive actions |
| **EXCEPTION_APPROVED** | Risk owner accepted deviation within authority | Never convert control FAIL to PASS |

### Example finding

**FIND-FS-01:** On policy engine timeout, a legacy exception handler returns **true**, allowing report exports.

1. Confirm affected endpoints, actions, principals, resources, and code paths.
2. Check whether any requests were allowed during policy unavailability; coordinate incident response if abuse signs appear.
3. Block/throttle exports while fixing; never substitute a shared admin credential.
4. Refactor logic to ALLOW/DENY/INDETERMINATE with finite timeouts.
5. Test policy timeouts, malformed responses, cross-tenant cases, open circuits, and recovery.
6. Reconcile runtime artifacts/configs/deployments; search for other endpoints/workers sharing that helper.
7. Verify log source health and store sanitized evidence.
8. Reviewer confirms acceptance criteria, limitations, and residual risk before closing.

**A merged ticket does not mean the finding is fixed.** Verify the running release and retest the failure path.

## 21. Metrics and Continuous Monitoring

Useful metrics:
- Requests denied due to `INDETERMINATE`, broken down by dependency/action.
- Policy evaluation timeout, malformed response, and open circuit-breaker rates.
- Authorization cache age, fallback decision counts, and revocation invalidation rate.
- Sensitive actions blocked due to audit/KMS/identity unavailability.
- Audit buffer backlog, drop count, oldest event age, and collector source health.
- Retry counts, duplicate messages, idempotency conflicts, and operations needing reconciliation.
- Degraded-mode activations, durations, restricted features, and owners.
- Time from dependency recovery to verification and return to `NORMAL`.
- Overdue findings/exceptions and retest pass rates.

### Avoiding metric misinterpretation

| Metric | Useful for measuring | Does not prove |
| --- | --- | --- |
| Many `INDETERMINATE` requests | Dependency/decision-path trouble | All requests were protected properly |
| Zero `DENY` requests | Few unauthorized attempts or missing logs/policy | Absence of unauthorized attempts |
| Circuit breaker closed | Dependency appears responsive | Policy decisions are accurate or fresh |
| Audit backlog equals 0 | Buffer has no queue | Collector receives all sources |
| Degraded mode never triggered | No incident observed in telemetry | Failure behavior was tested |
| High uptime | Availability | Security invariants held |
| Green test suite | Executed test cases passed | No runtime drift or bypass paths |

Run scheduled **synthetic failure tests** rather than waiting for a real outage to learn what your fallback does.

## 22. Case Study: `report-api` During Policy Engine and Audit Store Failures

### Context

A multi-tenant reporting platform uses:
- Spring Boot `report-api` for user reads/exports.
- OIDC identity provider.
- Authorization policy engine.
- PostgreSQL storing reports.
- Workers generating files and object storage.
- Audit event store/SIEM.
- Redis cache for policy decisions.

During an incident:
1. The policy engine timed out due to a network partition.
2. Redis still held `ALLOW` decisions for several users from hours earlier.
3. The API fell back to cached decisions regardless of action/resource.
4. The audit collector also lost connectivity.
5. The export worker kept picking up jobs created before the outage.
6. Dashboards showed high API availability because requests returned HTTP 200.

### Analysis

| Issue | Threatened invariant | Required behavior |
| --- | --- | --- |
| PDP timeout | Only verified ALLOW may permit | INDETERMINATE; no exports |
| Stale cache | Revocations take effect per freshness policy | Never use stale ALLOW for exports/privileged actions |
| Lost audit collector | Sensitive actions audited per requirement | Durable buffer or block/defer pre-audit actions |
| Old worker jobs | Permissions at execution time | Revalidate job/tenant/resource per policy |
| Dashboard tracks only HTTP 200 | Control health must reflect security state | Separate availability from security/degraded status |

### Remediation plan

1. Add timeouts and circuit breakers for PDP; separate ALLOW/DENY/INDETERMINATE.
2. Key caches by principal/action/resource/tenant and policy version; enforce risk-based freshness.
3. Disable stale `ALLOW` fallbacks for exports and privileged actions.
4. Implement a durable audit buffer, source-health alerts, and full-buffer policies.
5. Have workers revalidate job authorization and expiry at execution time.
6. Upon recovery, refresh policies/caches and reconcile export jobs and audit backlogs.
7. Run negative tests, duplicate/replay tests, and synthetic alerts.
8. Link results to source commit, artifact digest, deployment ID, and reviewer.
9. Audit logs during the outage window; raise incidents/findings if unauthorized access may have occurred.
10. Return to `NORMAL` only after verification, never merely when dependency health checks turn green.

### Testable assurance claim

> Within the evaluated production deployment scope of `report-api` and `export-worker`, when the policy engine times out or returns invalid responses, sensitive data reads and exports do not proceed without a valid `ALLOW` decision; the worker re-checks job authorization at execution time; critical audit events are stored via a durable buffer or actions defer per policy; and after recovery, caches and job backlogs are reconciled before reopening functionality.

This claim holds only with test/runtime evidence for **each failure branch and recovery step**. High API availability is not proof of fail-secure behavior.

## 23. Hands-On Exercise

**Scenario:** a Java/Spring Boot system handles orders, payments, and customer profiles. Dependencies include IdP, authorization service, Redis, PostgreSQL, KMS, Kafka, SIEM, and a payment provider. During an outage:

- The IdP stops issuing new tokens.
- The authorization service times out.
- Redis holds stale policy decisions.
- KMS cannot decrypt customer data.
- Kafka consumers retry the same payment job.
- The SIEM stops receiving audit events.
- The feature flag service stops responding.
- A break-glass admin needs to handle the incident.

### Tasks

1. Define at least **six security invariants** to preserve.
2. Classify each action as public, low-risk, sensitive, privileged, or critical business operation.
3. Specify failure behavior for each dependency, stating which actions continue, degrade, block, or enter pending.
4. Design cache policy freshness and revocation behavior; explain why stale `ALLOW` cannot apply to all actions.
5. Propose durable audit/outbox and idempotency for payments/queues.
6. Design break-glass access when the primary IdP fails, including approval, scope, expiry, auditing, and post-use review.
7. Write at least **eight failure-injection tests**, covering recovery/reconciliation and source health.
8. Build an evidence register with risks, invariants, requirements, controls, tests, deployments, reviewers, and limitations.
9. Distinguish availability failure, security failure, and evidence failure; note where multiple occur together.
10. Specify conditions required to leave `DEGRADED` and return to `NORMAL`.

### Solution guide

| Dependency | Behavior to consider | Evidence |
| --- | --- | --- |
| IdP | Stop issuing new sessions; handle existing sessions per expiry/revocation policy | Invalid/expired token tests, identity outage exercise |
| PDP | INDETERMINATE denies sensitive actions | Timeout/malformed response tests |
| Redis | Use stale decisions only per bounded policy; honor revocations | Cache age/version/revoke tests |
| KMS | No default keys; decrypt ops enter pending/failed per policy | KMS outage/access-denied tests |
| Kafka | Deduplicate and reconcile before repeating side effects | Duplicate delivery/timeout tests |
| SIEM | Durable buffer or block actions requiring durable audit | Buffer-full/source-loss/alert tests |
| Feature flags | Safe defaults for admin/exports | Config outage and invalid-config tests |
| Break-glass | Independent bounded emergency channel with auditing | Approval/expiry/revoke/post-review exercise |

**Advanced question:** A system rejects every request whenever the SIEM fails. Is this always fail secure?

**Direction:** not necessarily. It may protect audit requirements for sensitive actions while causing needless outages for public/low-risk features or harming business safety. Classify events/actions, implement durable buffers, bounds, and degraded modes. Conclusions must prove both security invariants and appropriate continuity/safety requirements.

## 24. Common Mistakes

| Misconception | Why it is dangerous | Recommended practice |
| --- | --- | --- |
| “Fail secure means shutting down the whole system on error.” | Causes needless outages and creates secondary risks | Action- and risk-based degraded modes |
| “If authorization fails, allow logged-in users.” | Authentication does not replace authorization | Proceed only on verified ALLOW |
| “No response means no DENY, so allow.” | Turns unknown into privilege | Use ALLOW/DENY/INDETERMINATE |
| “If a cache entry exists, use it.” | Cache may miss tenant/action/version or hold revoked access | Complete keys, bounded TTLs, invalidation |
| “If KMS fails, use a hardcoded backup key.” | Opens secret/crypto bypass | Managed key lifecycle and recovery paths |
| “If TLS fails, temporarily skip hostname checks.” | May send credentials to spoofed endpoints | Never downgrade; fix trust/rotation |
| “If SIEM is down, drop audit and keep going.” | Loses evidence and investigation capability | Durable buffer, source health, risk-based gates |
| “Retrying repeatedly will fix it.” | Duplicate side effects, retry storms, resource exhaustion | Idempotency, bounded retries, reconciliation |
| “If feature flags fail to load, turn everything on.” | May expose admin/export features out of policy | Secure defaults and versioned configs |
| “A worker authorized at job creation stays authorized forever.” | Access may be revoked before execution | Revalidate or use scoped/expiring policy snapshots |
| “HTTP 200 means the service is healthy.” | May return data while policy is unavailable | Separate availability from security state |
| “Fail-closed is always right for every feature.” | Can harm safety or operational continuity | Analyze actions and degraded modes |
| “Break-glass is a shared admin account.” | Untraceable, unbounded, hard to revoke | Dedicated identities, approvals, expiry, and reviews |
| “Green health checks mean reopen NORMAL.” | Caches, jobs, or audits may remain unreconciled | Recovery gates and retesting |
| “No alerts means no failures.” | Collectors or detectors may have lost sources | Synthetic events and source completeness |
| “Green unit tests on the guard are enough.” | Controllers or legacy paths may bypass it | Integration/system/runtime tests |
| “An approved exception means the control PASSES.” | Risk acceptance does not fix technical state | Track exceptions and residual risks separately |

## Takeaways

- **Fail secure** requires failures never to self-grant permissions, skip verification, open plaintext paths, or leak data beyond policy.
- **Only a trusted `ALLOW` decision may proceed**; distinguish `DENY` and `INDETERMINATE`, never turning timeouts or missing context into access.
- Fail-secure commonly uses fail-closed on sensitive actions, yet systems may need **graceful degradation** to sustain low-risk or essential functions.
- Caches, retries, queues, auditing, KMS, IdPs, feature flags, and recovery can all become bypass paths unless failure behavior is engineered explicitly.
- Degraded modes need **scope, owner, expiry, monitoring, auditing, stop conditions, and reconciliation**; dependency recovery does not automatically justify returning to `NORMAL`.
- Java/Spring Boot must preserve security invariants across controllers, policy guards, databases, workers, caches, and service-to-service calls; unit tests do not replace integration/runtime evidence.
- Security assurance requires **risk → invariant → requirement → control → failure test → evidence → finding → remediation/retest**, with explicit PASS/FAIL/INCONCLUSIVE and residual risk.
