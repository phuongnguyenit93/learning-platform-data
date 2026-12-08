# Handling Security Check Failures According to Contract

Suppose an API allows only a document's owner to read private content. When the authorization service replies **insufficient permissions**, the API must deny access. Yet if the authorization service **times out**, what should the system do? Return the content to keep the experience smooth, return "unauthorized," or report that permissions could not yet be verified?

A wrong answer can leak data; an ambiguous answer can cause callers to mishandle the error category. Therefore, **how a security check handles failure must be defined right in the contract**, rather than left to happenstance in a `catch` block or default value.

In the **CODE_QUALITY_FUNDAMENTALS** module, code quality ties directly to reliability, understandability, and maintainability. In the **Security** chapter, proper failure handling means preserving **security invariants** even when inputs are invalid, data is missing, dependent services fail, or the program receives no clear check result.

## 1. Security Checks Can Fail in Multiple Ways

Common security checks in Java applications:

- **Authentication:** Is there sufficient evidence that the claimed identity is valid?
- **Authorization:** Does the authenticated identity have permission to perform the action on the specific resource?
- **Input validation:** Does the data satisfy the contract, limits, and safe formats?
- **Sensitive business invariants:** Does a payout exceed limits or duplicate an earlier execution?
- **Resource constraint checks:** Does the user belong to the right tenant, group, role, or access scope?
- **Abuse limit checks:** Does the request exceed limits applied to the account or operation?

These checks do not share the same meaning, so they should not share the same failure response.

| Observed Outcome | Meaning | Usually Appropriate Safe Behavior |
| --- | --- | --- |
| **PERMIT** | Valid evidence satisfies policy at evaluation time. | Proceed with the operation within granted scope. |
| **DENY** | Evaluation succeeded and policy disallows access. | Do not perform the protected operation; respond per permission contract. |
| **INDETERMINATE** | Insufficient reliable evidence to decide allow or deny. | Do not perform the protected operation; report unverified status. |
| **Invalid request** | Cannot evaluate properly because input violates contract. | Reject input; cause no side effects. |
| **Programming bug / internal contract violation** | Check returns unexpected null, throws unexpected error, or policy data is inconsistent. | Never default to allow; log and handle as an incident. |

Core takeaway: **Both DENY and INDETERMINATE withhold permission**, yet they **do not share the same cause**. Merging both into "user lacks permission" hides infrastructure outages; merging both into "server error" triggers noisy alerts for ordinary permission denials.

## 2. What Must the Contract State Explicitly?

A sound security-check contract should specify at least:

1. **Trusted inputs:** Where do identity and permissions come from? Is any client-claimed data trusted?
2. **Protected target:** Which resource, action, tenant, or access scope is being evaluated?
3. **Permit evidence:** What conditions must hold to return PERMIT?
4. **Deny evidence:** What states yield DENY?
5. **Indeterminate cases:** How are timeouts, missing policies, stale caches, or dependency errors represented?
6. **Effect of decision:** Which operation does PERMIT authorize, for how long, and within what scope?
7. **Failure path:** What must **never happen** when the check has not confirmed permission?
8. **Observability and response:** What code does the API return, and what do logs/metrics record without leaking sensitive data?

Example document-read authorization contract:

> To read document content, the system must receive a **PERMIT** decision from the trusted access policy for the exact **actorId, documentId, and tenant scope**. If the decision is DENY, do not return content. If the result is indeterminate, do not return content and report that the permission check is unavailable. Any case missing required inputs must stop before reading the document.

This is a **hypothetical use-case contract**. Real security models may include sharing rules, permission hierarchies, time-bounded grants, or attribute-based controls.

## 3. Fail-Closed, Fail-Open, and Tradeoffs

**Fail-closed (defaulting to disallow when unable to verify)** is the standard principle for high-security-risk operations: without valid evidence permitting access, the system **does not execute the protected action**.

**Fail-open (allowing through when the check mechanism errors)** means the system permits the action in some situations lacking a confirmed check result. While this can increase availability, it can also create vulnerabilities when applied in the wrong context.

| Situation | Handling to Consider | Why |
| --- | --- | --- |
| Reading private records when permissions are indeterminate | **Do not return content**; report inability to verify permissions. | Avoid disclosing unauthorized information. |
| Transferring funds when limits cannot be confirmed | **Do not execute new transfer** until proper evidence exists. | Limit side effects that are hard to undo. |
| Sending marketing emails when personalization selector fails | May **omit personalization** if policy allows and send permission still holds. | Degrade non-essential features while preserving security rules. |
| Rendering public content page when recommendation widget fails | May display public content without recommendations. | Content requires no private access and fallback is already permitted. |
| Abuse-limit check unavailable | Requires clear risk-based policy, possibly tightening or throttling load. | Should not silently disable protection by default. |

**Fail-closed does not mean every error must return 403.** If the system could not evaluate permissions due to a dependency outage, it must still block the action, yet the external response can be **503 Service Unavailable**, rather than asserting the user is definitively forbidden.

Nor should fail-closed become "permanent loss of access." Systems need resilience, fault isolation, monitoring, and safe retries once conditions recover.

## 4. A Dangerous Bug: Catching Every Exception and Defaulting to Allow

The following code violates safe-handling principles when a permission check fails:

~~~java
boolean canReadDocument(String actorId, long documentId) {
    try {
        return authorizationService.isAllowed(actorId, documentId);
    } catch (RuntimeException failure) {
        // WRONG: granting read access just because the permission check failed.
        return true;
    }
}
~~~

If the authorization service times out or throws an exception, the method returns `true`. In adverse conditions, an infrastructure glitch opens an **unauthorized access window**.

Another version looks safer at first glance yet remains problematic:

~~~java
boolean canReadDocument(String actorId, long documentId) {
    try {
        return authorizationService.isAllowed(actorId, documentId);
    } catch (RuntimeException failure) {
        return false;
    }
}
~~~

This avoids granting access on error, yet **hides the cause**: `false` can mean either policy denied access or the check failed because a service broke. If the API layer always returns 403, operations may miss a dependency outage and clients will not know when retrying makes sense.

Separate **policy decision** from **ability to obtain a decision**.

## 5. Explicitly Representing Three Decision States

When a check can yield three outcome groups, a boolean is often too impoverished.

~~~java
enum AccessDecision {
    PERMIT,
    DENY,
    INDETERMINATE
}
~~~

Contract semantics:

- **PERMIT:** policy confirmed permission for this exact request.
- **DENY:** policy evaluated and rejected access.
- **INDETERMINATE:** no trustworthy decision; must never be inferred as PERMIT.

Besides an enum, communication failures with a policy provider can be represented with a **typed exception** or a result object carrying the cause. Whichever design is chosen must guarantee **network errors** are never confused with **deny decisions**.

Decision flow diagram:

~~~mermaid
flowchart TD
    A["Receive document read request"] --> B{"Inputs and auth context valid?"}
    B -- "No" --> C["Stop before accessing document"]
    B -- "Yes" --> D["Evaluate permission for actor + resource + tenant"]
    D --> E{"Reliable decision obtained?"}
    E -- "No" --> F["INDETERMINATE: block read, report fault"]
    E -- "Yes" --> G{"PERMIT?"}
    G -- "No" --> H["DENY: block read"]
    G -- "Yes" --> I["Read document within granted scope"]
    I --> J["Return permitted content"]
~~~

**There is no path** from DENY or INDETERMINATE to the document-reading step. That is a property you can assert directly in tests.

## 6. Java 17 Example: Checking Permissions Before Reading Data

The example below focuses on the **access-control contract**, independent of HTTP frameworks. In a real project, the service must receive **actorId from a server-verified authentication context**, never straight from an arbitrary client-sent field.

~~~java
import java.util.Objects;

public final class SecureDocumentService {
    public enum Decision {
        PERMIT,
        DENY,
        INDETERMINATE
    }

    @FunctionalInterface
    public interface AccessPolicy {
        Decision evaluate(String actorId, long documentId);
    }

    @FunctionalInterface
    public interface DocumentReader {
        String readBody(long documentId);
    }

    public static class PolicyProviderUnavailableException
            extends RuntimeException {
        public PolicyProviderUnavailableException(String message) {
            super(message);
        }
    }

    public static class InvalidRequestException extends RuntimeException {
        public InvalidRequestException(String message) {
            super(message);
        }
    }

    public static class AccessDeniedException extends RuntimeException {
        public AccessDeniedException() {
            super("Access denied");
        }
    }

    public static class AccessIndeterminateException extends RuntimeException {
        public AccessIndeterminateException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }

    private final AccessPolicy policy;
    private final DocumentReader documents;

    public SecureDocumentService(
            AccessPolicy policy, DocumentReader documents) {
        this.policy = Objects.requireNonNull(policy);
        this.documents = Objects.requireNonNull(documents);
    }

    public String read(String actorId, long documentId) {
        if (actorId == null || actorId.isBlank() || documentId <= 0) {
            throw new InvalidRequestException("Invalid document request");
        }

        Decision decision;
        try {
            decision = policy.evaluate(actorId, documentId);
        } catch (PolicyProviderUnavailableException cause) {
            throw new AccessIndeterminateException(
                    "Authorization check unavailable", cause);
        }

        // Never treat null or indeterminate results as permitted.
        if (decision == null || decision == Decision.INDETERMINATE) {
            throw new AccessIndeterminateException(
                    "Authorization not established", null);
        }

        if (decision == Decision.DENY) {
            throw new AccessDeniedException();
        }

        // Only PERMIT may reach data retrieval.
        return documents.readBody(documentId);
    }
}
~~~

### Component Contracts

**AccessPolicy** must evaluate policy for the right caller and resource. It returns one of the three `Decision` values; if unable to reach the policy provider, it may throw `PolicyProviderUnavailableException`. The example treats **null as a contract violation** and handles it by withholding access.

**DocumentReader** is the data-retrieval boundary. It must only be invoked **after PERMIT**. In a real system, it must also honor tenant isolation and data filtering policies to avoid leaking resource info through improper queries.

**SecureDocumentService** does not define every authorization rule itself. It guarantees the critical invariant of the call flow: **without PERMIT, never read the document**.

### Why Not Catch Every RuntimeException?

The `catch` block handles only the contract-defined **PolicyProviderUnavailableException**. If `AccessPolicy` throws a `NullPointerException` due to a programming bug, it is not silently turned into "user lacks permission." The call still fails before the read step and can be handled at the edge as a system error response.

The service omits logging to avoid coupling to a logging framework. In production, logs must record **error type, request ID, and dependency point**, without putting stack traces or confidential document contents into public responses.

## 7. Test Not Only Exceptions, But Also Side Effects

The top goal in denial cases is **DocumentReader must not be called**. If a test only asserts `AccessDeniedException` without verifying read calls, a buggy implementation could read the data first and throw afterward.

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class SecureDocumentServiceTest {
    @Test
    void permitAllowsExactlyOneRead() {
        AtomicInteger reads = new AtomicInteger();
        var service = new SecureDocumentService(
                (actorId, documentId) -> SecureDocumentService.Decision.PERMIT,
                documentId -> {
                    reads.incrementAndGet();
                    return "authorized content";
                });

        assertEquals("authorized content", service.read("user-7", 42L));
        assertEquals(1, reads.get());
    }

    @Test
    void denyNeverReadsDocument() {
        AtomicInteger reads = new AtomicInteger();
        var service = new SecureDocumentService(
                (actorId, documentId) -> SecureDocumentService.Decision.DENY,
                documentId -> {
                    reads.incrementAndGet();
                    return "secret";
                });

        assertThrows(SecureDocumentService.AccessDeniedException.class,
                () -> service.read("user-7", 42L));
        assertEquals(0, reads.get());
    }

    @Test
    void indeterminateNeverReadsDocument() {
        AtomicInteger reads = new AtomicInteger();
        var service = new SecureDocumentService(
                (actorId, documentId) ->
                        SecureDocumentService.Decision.INDETERMINATE,
                documentId -> {
                    reads.incrementAndGet();
                    return "secret";
                });

        assertThrows(
                SecureDocumentService.AccessIndeterminateException.class,
                () -> service.read("user-7", 42L));
        assertEquals(0, reads.get());
    }

    @Test
    void missingPolicyResultNeverGrantsAccess() {
        var service = new SecureDocumentService(
                (actorId, documentId) -> null,
                documentId -> {
                    fail("Reader must not be called");
                    return "secret";
                });

        assertThrows(
                SecureDocumentService.AccessIndeterminateException.class,
                () -> service.read("user-7", 42L));
    }

    @Test
    void providerFailureIsNotMistakenForDeny() {
        var service = new SecureDocumentService(
                (actorId, documentId) -> {
                    throw new SecureDocumentService
                            .PolicyProviderUnavailableException("timeout");
                },
                documentId -> {
                    fail("Reader must not be called");
                    return "secret";
                });

        var error = assertThrows(
                SecureDocumentService.AccessIndeterminateException.class,
                () -> service.read("user-7", 42L));

        assertInstanceOf(
                SecureDocumentService.PolicyProviderUnavailableException.class,
                error.getCause());
    }

    @Test
    void invalidInputStopsBeforePolicyEvaluation() {
        var service = new SecureDocumentService(
                (actorId, documentId) -> {
                    fail("Policy must not be called");
                    return SecureDocumentService.Decision.PERMIT;
                },
                documentId -> {
                    fail("Reader must not be called");
                    return "secret";
                });

        assertThrows(SecureDocumentService.InvalidRequestException.class,
                () -> service.read("", 42L));
    }
}
~~~

These cases illustrate **permit, deny, indeterminate, contract-violating null, dependency failure, and invalid input paths**. They prove properties of the **service flow in the example**, not full proof of real-world authorization. Actual permission data, authentication configs, tenant isolation, and HTTP error mappings must still be tested in an integration environment.

### Supplementary Test Matrix

| Scenario | Expected Outcome | What Must Not Happen |
| --- | --- | --- |
| Actor lacks permission | DENY, no content returned. | Do not read or disclose document. |
| Actor has permission on another document | DENY for the current document. | Do not reuse a decision from another document. |
| Provider timeout | INDETERMINATE / dependency error. | Do not auto-PERMIT or return content. |
| Provider returns contract-violating null | Fail safely and record incident. | Do not treat null as allow by default. |
| Different tenant | Denied per policy. | Do not read cross-tenant data. |
| Expired token or invalid signature | Identity rejected. | Do not execute protected action. |
| Document ownership changes mid-flight | Apply appropriate consistency mechanism. | Do not use stale permission to leak against policy. |
| Request missing identifier | Input rejected. | Do not access data or make unnecessary dependency calls. |

## 8. API Responses: Policy Denial Differs from Check Failure

In HTTP APIs, distinguish **policy decisions** from **inability to evaluate policy**:

| Case | Usually Appropriate HTTP Status | Public Body |
| --- | --- | --- |
| Missing or invalid authentication token | **401 Unauthorized** | Request authentication per contract; avoid sensitive info. |
| Authenticated identity lacking permission | **403 Forbidden** | Unauthorized notice, per disclosure policy. |
| Need to avoid disclosing whether resource exists | **404 Not Found** may fit | Do not confirm permissions or resource existence to unauthorized users. |
| Request missing/invalid required identifier | **400 Bad Request** | Indicate fixable field errors when safe. |
| Authorization provider unavailable | **503 Service Unavailable** often fits | Temporarily unable to verify access; request ID; omit system internals. |
| Unexpected programming error | **500 Internal Server Error** | Generic message and traceability via request ID. |

These are **mapping guidelines**, not a single rigid rule for all protocols. A policy engine might run in-process, over the network, or via another mechanism; error codes must match the real API contract.

Example response when permissions cannot yet be verified:

~~~json
{
  "code": "AUTHORIZATION_UNAVAILABLE",
  "message": "Unable to verify access permissions right now. Please try again later.",
  "requestId": "req-2a9c"
}
~~~

Example response for insufficient permissions:

~~~json
{
  "code": "ACCESS_DENIED",
  "message": "You are not permitted to perform this operation.",
  "requestId": "req-2a9c"
}
~~~

Never return **internal queries, resource schemas, stack traces, API keys, others' detailed permission rules, or owner identities** to clients. Sometimes even distinguishing "document does not exist" from "document belongs to someone else" leaks information. Design responses around an **information disclosure policy**.

## 9. Do Not Trust Client-Claimed Values

A guard can have right conditional logic yet still fail because of **which data source it trusts**.

Unsafe example:

~~~java
// WRONG: actorId comes from a request body freely editable by the client.
String actorId = request.actorId();
return secureDocumentService.read(actorId, request.documentId());
~~~

If the client supplies someone else's `actorId`, every permission rule built on that ID can be misapplied.

Better structure:

~~~java
// Structural example: principalId comes from the server's auth component.
String actorId = authenticatedPrincipal.getId();
long documentId = request.documentId();

return secureDocumentService.read(actorId, documentId);
~~~

`request` and `authenticatedPrincipal` are hypothetical types merely illustrating **trusted provenance**. Real systems must verify signatures or auth sessions, expiration, issuer, required scopes/claims, and revocation per the active auth model.

Security rules must tie to **accurate context**: identity, resource, tenant, action, and relevant conditions. Verifying "this user logged in" does not prove they have permission to read any document.

## 10. Be Careful with Caches, Fallbacks, and Stale Permission Decisions

For speed, systems often cache authorization decisions. Yet **stale caches can allow revoked permissions to remain usable** if TTLs, cache keys, or invalidation rules are wrong.

A cached decision should minimally bind to the exact:

- Authenticated **identity**.
- Accessed **resource**.
- Requested **action** (read, edit, delete, transfer...).
- Applicable **tenant/scope**.
- **Policy version** or validity window if required by the model.

If a cache key contains only `actorId`, a PERMIT result for document A can be wrongly reused for document B.

When remote policy is unavailable, do not silently use a stale PERMIT **just because it happens to exist**. Some systems allow checking against locally cached, verified evidence still within validity; that must be an **explicitly designed and bounded strategy**. Without contract-compliant evidence, the protected operation must stop.

**Safe fallback** does not necessarily mean granting access. For example, if balance-viewing permissions cannot be verified, the UI can display "Unable to load balance right now" instead of displaying sensitive data from an unauthorized source.

## 11. Security Checks and Errors Across Steps: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** arises when a condition was verified yet **state changes before the action executes**.

Example:

~~~text
1. Check user A's permission to edit document X -> PERMIT.
2. Document X's sharing policy changes; user A loses permission.
3. The in-flight request still proceeds to write data to X.
~~~

A valid check at step 1 does not prove step 3 remains valid per contract if permissions can change in between and the system requires permissions to hold through update time.

Mechanisms to consider per system:

- **Tie decisions to resources and state versions** appropriately.
- **Check and write within the same consistency boundary** when supported by the database.
- **Enforce permission conditions directly in the update operation** rather than relying solely on a prior check.
- **Use optimistic locking/versioning** when requests depend on recently read state.
- **Bound the age of permission evidence** if tokens or caches must be used.

Not every permission change needs distributed transactions; pick mechanisms fitting the consistency model and real risk. What matters is not treating "checked once" as "safe at all future moments."

## 12. Distinguishing Input, Business, Infrastructure, and Security Failures

Different scenarios can all produce "cannot complete," yet their remediation differs sharply:

| Scenario | Root Cause Category | Response Approach |
| --- | --- | --- |
| `documentId` is 0 or negative | Input contract violation. | Report invalid input data. |
| User lacks permission on document | Security decision DENY. | Block access, respond per policy. |
| Permission unverified due to policy service timeout | Dependency failure, INDETERMINATE decision. | Block access and report permission-check fault. |
| Order already cancelled so cannot ship | Business rejection. | Do not convert into an authorization error. |
| DB fails to read document body after PERMIT | Data retrieval failure. | Never return fake data; return appropriate system error. |
| Policy component throws unexpected programming exception | Internal bug needing investigation. | Never continue as PERMIT; log error. |

Useful rule of thumb: **policy decides who may do what; infrastructure determines whether the system can verify and execute it**. Do not let timeouts turn into PERMIT, and do not disguise timeouts as DENY and lose visibility.

## 13. Logging and Monitoring Without Leaking Data

Observability helps answer whether **failures stem from policy, dependencies, or data**. However, security logs must also be protected from leaking data.

Signals to keep separate:

| Signal | Operational Meaning |
| --- | --- |
| PERMIT/DENY counts by flow and action | Track usage trends and anomalies; do not assume DENY is a server error. |
| INDETERMINATE rate or policy timeouts | Indicates permission-checking capability is degrading. |
| Policy contract errors (null, invalid state) | May indicate integration or programming bugs. |
| Requests blocked before calling dependencies | Helps prove guards work as intended. |
| Config/policy change counts | Aids root-cause investigation when permission behavior shifts. |

Example structured internal log:

~~~text
level=ERROR
event=authorization_evaluation_unavailable
requestId=req-2a9c
action=READ_DOCUMENT
dependency=access-policy
decision=INDETERMINATE
elapsedMs=1200
~~~

Never log tokens, secrets, document contents, unnecessary personal info, or entire payloads. If per-subject analysis is needed, use identifiers compliant with logging and retention policies, avoiding placing sensitive info in high-cardinality metric labels.

For external responses, return only **stable error codes, safe messages, and request IDs**. Diagnostic details stay in access-controlled observability systems.

## 14. Availability and Security Must Be Designed Together

Fail-closed protects resources when evidence is missing, yet an unstable policy service can degrade availability. To avoid choosing between "safe but frequently down" and "up but uncontrolled," consider:

1. **Remove unnecessary dependencies** from the permission-check path without dropping mandatory conditions.
2. **Design timeouts and deadlines** aligned with API response budgets.
3. **Use safe resilience patterns**, such as bounded retries for read-only checks, circuit breakers, and dependency monitoring.
4. **Consider verified local permission evidence** when allowed by contract, with clear validity windows and revocation capability.
5. **Isolate public features from sensitive operations** so an authorization outage need not take down entirely public pages.
6. **Prepare incident runbooks**: how to detect policy outages, recover, review failed access attempts, and handle alerts.

Retrying a permission check is often safer than retrying **operations with side effects**. For instance, if failure occurs after a payout command is dispatched, a timeout does not tell you whether the transfer executed. Separate reconciliation and idempotency are needed; never infer "not transferred" merely from a missing response.

## 15. Anti-Patterns to Recognize

| Anti-Pattern | Why Dangerous | Improvement Direction |
| --- | --- | --- |
| **catch(Exception) → return true** | Check failures turn into granted access. | Only trustworthy PERMIT grants access. |
| **catch(Exception) → return false** everywhere | Mixes DENY with outages, obscuring root causes. | Separate decisions from evaluation faults; preserve cause. |
| **null treated as default PERMIT** | Contract violations fail to stop safely. | Treat null as INDETERMINATE or internal error. |
| **Taking actorId from body** | Clients can spoof identities by editing claimed fields. | Extract identity from server authentication mechanisms. |
| **Generic role checks without object checks** | A user with a document-reader role can read another tenant's documents. | Bind permissions to exact resource/action/scope. |
| **Using PERMIT caches without checking validity** | Revoked permissions remain active. | Design keys, TTLs, versions, and invalidation properly. |
| **Checking after sensitive read/write** | Side effects already occurred before denial. | Guard at the required boundary; prevent TOCTOU. |
| **Returning internal error details to client** | Can expose permission structure or resource data. | Separate public errors from internal logs. |

Do not apply these rules mechanically to every feature. Completely public content does not need central-service "authorization." Yet if the **contract states a permission check is required**, skipping that check on error must be treated as a **security policy change**, not a UX tweak.

## 16. Review Workflow for a Security-Check Flow

When reviewing code that accesses data or performs sensitive actions, follow this sequence:

1. **Identify resource and action.** Which read, edit, delete, export, or transaction is protected?
2. **Write the PERMIT contract.** Which conditions must be proven before allowing?
3. **Separate DENY from INDETERMINATE.** Are dependency error paths explicitly represented?
4. **Verify trusted sources.** Where do identity, permissions, tenant, and resource version come from?
5. **Trace side-effect points.** At which step do DB reads, DB writes, events, or payments happen?
6. **Prove failure paths never touch protected sinks.** Test DENY, timeout, null, exceptions, and invalid inputs; assert **dependencies are not called**.
7. **Check consistency over time.** Can permissions change between check and use?
8. **Evaluate responses/logs.** Are error codes clear to clients/ops without leaking sensitive details?
9. **Verify integration.** With the real framework, do auth config, policy, and interceptors enforce at the right boundary?

A powerful review question: **"If the authorization component were turned off right now, is there any path left for the protected data or action to reach the user?"** If yes, verify whether that is an **intentional public path** or an unguarded bypass.

## 17. Self-Check Exercises

### Case A — Provider Timeout

A health-records API calls a policy service. If no reply arrives within 1 second, the check method returns `true` so users don't have to wait.

**Question:** Where is the flaw?

**Hint:** A timeout provides no evidence of permission. For private data, never return content without PERMIT. Keep dependency failure signals separate and return an appropriate temporary unavailability message.

### Case B — DENY and Outage Both Return 403

A service returns `false` when the user lacks permission, and also returns `false` when the policy service errors. The controller converts all `false` results into 403.

**Question:** Data protection might hold, yet what quality issue remains?

**Hint:** Denial reasons and availability faults are conflated, hindering monitoring and potentially misleading callers. Internally distinguish both causes while still withholding access.

### Case C — Improperly Scoped Cache Result

The system caches PERMIT using a key containing only `actorId`. A user has permission on document X and then requests document Y.

**Question:** What can happen?

**Hint:** The permission decision for X gets wrongly applied to Y. Cache keys and validity must bind to full resource, action, and relevant context.

### Case D — Post-Operation Check

A user-export API queries the database for all records first, then checks permissions and throws `AccessDeniedException`.

**Question:** Does throwing the exception prove safety?

**Hint:** No. Data may already have passed through logs, buffers, shared memory, or other side effects before the check. Enforce permissions at the right boundary and verify unauthorized data is never read or leaked.

### Case E — Uncovered Random Policy Faults

A test only runs `assertThrows(AccessDeniedException.class)` when policy returns DENY. There are no timeout tests and no check on whether `DocumentReader` was invoked.

**Question:** What evidence should be added?

**Hint:** INDETERMINATE, contract-violating null, provider failures, and invalid inputs; expected outcome is **zero calls to document reading**. Integration tests covering real auth and policy should also be considered.

---

**Key Takeaways:** When a security check fails, **absence of permission evidence must never be treated as granted access**. Define clear contracts for PERMIT, DENY, and INDETERMINATE; block side effects until checks succeed; distinguish infrastructure faults from policy denials; and use tests to prove **failure paths cannot cross the protection boundary**.
