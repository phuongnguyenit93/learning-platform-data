# Spring authorization boundary

This lesson belongs to the **Spring Security Integration** chapter of the Business Logic Security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). The content focuses on placing authorization controls at the right execution boundary to protect objects, state, approvals, and business effects.

An API can require login and the right role yet still allow a user to modify another tenant's request. A service with `@PreAuthorize` can also be called through a path that does not go through a proxy. Conversely, a correct permission check still does not prevent two transactions from using the same approval or exceeding a quota together.

An **authorization boundary** is the place where the system decides whether a principal may perform an action on a resource in a specific context, before that action creates a protected effect.

The examples use the Servlet stack with the Spring Security **7.0** and Spring Framework **7.0** APIs as the reference baseline. The domain classes and repositories in the examples are illustrative contracts that must be implemented in the application; do not infer project versions or configuration from module names.

After this lesson, you should be able to:

- Distinguish authentication, authorities, object-level authorization, and business guards.
- Combine request authorization with method security on application services.
- Resolve actor and tenant from trusted sources instead of client payloads.
- Keep authorization decisions, state/version, and approvals consistent during updates.
- Identify self-invocation, unmanaged beans, and call paths that bypass boundaries.
- Design worker, retry, and external-effect paths with clear authorization responsibilities.
- Test enforcement through the filter chain, Spring proxies, and persisted data.

## 1. Different questions require different control layers

Suppose a system lets a checker approve a refund request. A valid operation needs to answer at least four questions:

| Decision layer | Question | Example |
|---|---|---|
| Authentication | Who is the caller, and is the identity proof valid? | Token verified against the issuer/audience contract |
| Coarse-grained action permission | Does the caller have the capability to approve? | Authority `SCOPE_refund.approve` |
| Object-level permission | Is the caller allowed to approve this request? | Matching tenant, matching scope of responsibility, within authorization limits |
| Business guard | Can the object transition state given the current data? | Pending approval, matching version, checker independent from maker, content matching snapshot |

`authenticated()` only satisfies the minimum configured identity requirement. `hasAuthority(...)` does not automatically know whether every request in the database belongs to the caller.

A design can use the same authority across multiple tenants while still requiring separate membership and object policies. You should also avoid packing state conditions, amounts, approval history, and all limits into a static role and treating the workflow as protected.

### 1.1. Invariants of the example

~~~text
The checker only approves requests within an authorized tenant and scope.
The checker is independent from the maker according to the system's identity policy.
Approval is bound to the material content and contentVersion that were reviewed.
The request may only be approved from the pending-approval state and matching workflowVersion.
A single approval does not by itself create a refund payout command or skip the execution step.
Data changes and decision evidence are persisted consistently according to the design.
~~~

These invariants guide where to place guards and how to verify effects after a denial.

## 2. Boundary map from HTTP to data

~~~text
HTTP request + authentication credentials
  → SecurityFilterChain: authentication and route access control
  → Controller: parse/validate command, invoke use case
  → Spring-managed service proxy: method authorization
  → Application service: actor, tenant, object-level authorization
  → Transaction/domain: state, version, approval, and shared invariants
  → Repository/outbox: persisted data and durable intent
  → Worker/provider adapter: execution permission and external side effects
~~~

Each segment protects a different boundary. HTTP rules can reject unsuitable traffic early. Method security enforces conditions on use cases invoked through beans. Guards inside the service/transaction resolve concrete data and business rules.

A scheduler or message consumer that does not go through an HTTP controller can still invoke a use case. If controls live only in the controller, internal paths may lack the same permission checks.

Conversely, placing annotations on a service does not restrict a script using database credentials from modifying tables directly. The design must manage data permissions, administrative paths, and dependency architecture in line with the threat model.

## 3. Request authorization: protecting the HTTP entry point

Spring Security supports request-based authorization configuration via `authorizeHttpRequests`. Matchers must be ordered correctly and have an appropriate final rule. [Spring Security 7.0: Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/7.0/servlet/authorization/authorize-http-requests.html).

Example configuration for two illustrative routes:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class SecurityConfiguration {
    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(
                    HttpMethod.POST, "/api/refunds/*/approve")
                    .hasAuthority("SCOPE_refund.approve")
                .requestMatchers(
                    HttpMethod.GET, "/api/refunds/*")
                    .hasAuthority("SCOPE_refund.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

The sample assumes a decoder and token verification mechanism are already configured according to the application's issuer, audience, and policies. The resource server dependencies must be present in the actual application. This lesson does not provide a complete authentication system through this snippet.

### 3.1. What does this rule prove?

For requests matching the approve route, the caller must hold the corresponding coarse-grained authority. The rule does not yet verify which tenant the request ID in the URL belongs to, whether the checker is allowed to approve that object, or whether the approval violates separation of duties.

Unlisted routes are denied in the sample. Real applications must intentionally declare other routes such as callbacks, error handling, or health endpoints according to their implementation. Do not change the catch-all rule to permit just to make a new endpoint work.

CSRF, CORS, sessions, and how the browser sends credentials require separate contracts. Do not add `csrf.disable()` just so a POST test case passes. When testing action permissions, ensure the request satisfies the required independent controls so you know the actual reason it was blocked.

### 3.2. Do not confuse securityMatcher with requestMatchers

`securityMatcher` selects the scope to which a `SecurityFilterChain` applies; `requestMatchers` defines rules inside the selected chain. If no chain matches a request, that request is not protected by Spring Security. When multiple chains exist, verify coverage and the fallback chain. [Spring Security 7.0: Java Configuration](https://docs.spring.io/spring-security/reference/7.0/servlet/configuration/java.html).

For example, having only one chain matching `/api/**` does not automatically protect an `/internal/refund-repair` endpoint. `anyRequest().denyAll()` inside that chain only handles requests within the scope of the selected chain.

When adding a management port, servlet path, legacy API version, or higher-priority chain, verify which chain requests actually enter. A configuration that looks right in one file does not prove every endpoint is covered.

## 4. Method security: placing conditions on use cases

Spring Boot Starter Security does not automatically enable method authorization. With the annotation model in this lesson, `@EnableMethodSecurity` is required; `@PreAuthorize` can be declared on a class or method. Methods without an applicable rule are not automatically protected merely because method security is enabled. [Spring Security 7.0: Method Security](https://docs.spring.io/spring-security/reference/7.0/servlet/authorization/method-security.html).

One way to structure a sensitive service:

~~~java
@Service
@PreAuthorize("denyAll()")
public class RefundApprovalService {
    @PreAuthorize("hasAuthority('SCOPE_refund.approve')")
    public ApprovalReceipt approve(UUID requestId, long expectedVersion) {
        // Actor, object policy, and business guards are handled inside the use case.
        return approvalUseCase(requestId, expectedVersion);
    }
}
~~~

This is a structural sketch; the full version covering transaction responsibilities appears later. A method with its own rule in the sample uses that rule instead of the class rule; remaining methods inherit the class rule when invoked through the corresponding proxy boundary.

Default-deny at the class level is a design choice for this use-case surface. It requires review and testing whenever a new public method is added; it is not an automatic mechanism protecting all helpers, repositories, and code in the same process.

### 4.1. Both route rules and method rules may be needed

In the example, both the approve route and the approve method require the same authority. This intentional duplication protects two different entry paths:

- Unauthorized HTTP requests are blocked before reaching the use case.
- In-application callers invoking the bean through the method boundary must also satisfy the rule.

Each boundary must be tested separately. Observing that an HTTP call is blocked does not establish whether method security is active or whether the entire result came from the filter chain.

### 4.2. Authorities and object policies should not be conflated

The `SCOPE_refund.approve` authority represents a general capability under the token/application contract. Object policy may additionally require active membership, branch scope, object assignment, and value limits.

If a SpEL expression becomes long and depends on multiple queries and mutable state, separate responsibilities clearly: which rules are method-level conditions, and which rules must be evaluated against consistently updated data. Do not use a complex expression in a way that obscures the transaction boundary.

## 5. Actor and tenant must come from trusted sources

An HTTP command can contain the request ID and expected version. Fields such as actor, role, the tenant actually authorized, or maker/checker person ID must be resolved from an authoritative source.

### 5.1. Contract of the CurrentActor adapter

~~~text
Read Authentication from the security context of the current invocation.
Require the principal type and authenticated status matching the application contract.
Resolve identity by issuer + subject or equivalent mapping.
Verify tenant membership/scope according to the chosen policy.
Return an internal Actor containing identity, tenant, and required person reference.
If data is missing or untrusted, do not synthesize a privileged actor.
~~~

In a JWT resource server, Spring provides token verification and converts scopes into authorities according to configuration; the default uses the `SCOPE_` prefix. Principals and claims must be interpreted under the issuer's contract. [Spring Security 7.0: Resource Server JWT](https://docs.spring.io/spring-security/reference/7.0/servlet/oauth2/resource-server/jwt.html).

A valid JWT does not by itself prove the caller is allowed to act on every object or that membership has not changed since the token was issued. The application must decide which data is accepted from the token, which data must be looked up, and what staleness bound is permitted.

### 5.2. Tenant in a request is data that must be verified

If an API supports selecting a tenant via URL/header, that value is a **requested scope**. The adapter must cross-check it against the principal's permissions. Do not switch `CurrentActor` to a new tenant just because the client sent a different header.

If a user belongs to multiple tenants, specify how a verified active scope is selected. Repository queries still require the resolved tenant, never an unverified tenant from the payload.

Do not assume `authentication.name` is always a global person ID. A subject may only be unique within an issuer; two accounts may also belong to the same human when checking separation of duties.

### 5.3. Do not expose a path to construct a privileged Actor

If a use case accepts an `Actor` from the controller without distinguishing internal objects from client data, a batch path or test helper could pass a forged actor. In the pattern below, the service itself invokes the `CurrentActor` adapter to resolve the caller at the protected boundary.

Machine-to-machine paths or delegated commands require their own verification mechanism. Do not fall back to `SYSTEM` when `SecurityContext` is missing or when a parser does not recognize the principal.

## 6. Object-level authorization must be bound to the data being used

A sound sequence for approval:

~~~text
1. The method boundary checks the coarse-grained authority.
2. The service resolves the current Actor from a trusted source.
3. Load the request by tenant + ID under the designed concurrency mechanism.
4. Check that the Actor is permitted to approve this specific request.
5. Check state, workflowVersion, separation of duties, and the content submitted for approval.
6. Persist the approval, state, and evidence consistently.
~~~

Checking object A up front and then updating object B from the body creates a gap. Therefore, the identifiers used for policy, repository, and mutation must be consistent.

If an early check loads the request to decide allow, the request can still change before the body updates it. Guards that depend on mutable data must be protected at the appropriate update boundary; early checks support early rejection but do not replace that protection.

### 6.1. Scoped queries are one layer of defense

A repository can expose a port such as:

~~~java
Optional<RefundRequest> lockByTenantAndId(
        TenantId tenantId,
        UUID requestId);
~~~

The method name does not create a lock by itself. The implementation must enforce the lock/version contract and have concurrency tests. Filtering by tenant prevents loading data from another scope, but it still does not prove a specific checker's permission within the same tenant.

### 6.2. Error ordering should limit data disclosure

A caller without permission to know a request exists should not receive amount, maker, or approval-status details. Choose an error contract that does not disclose out-of-scope objects; use access-controlled internal reasons for investigation.

Do not expose sensitive entities and rely on the client to hide fields. Response projections, query scoping, and read-policy checks also belong to the authorization boundary.

## 7. Application service: authorization decisions and updates in one use case

The sample below replaces the service sketch in Section 4. It illustrates a single approval step and does not implement ledger idempotency or payout execution. The domain types, exceptions, and repositories are **application-defined contracts**, not built-in Spring APIs. The imports list only Java and Spring; the domain contracts must be implemented to run in an application.

~~~java
import java.time.Clock;
import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@PreAuthorize("denyAll()")
public class RefundApprovalService {
    private final CurrentActor currentActor;
    private final RefundRequests requests;
    private final RefundApprovalPolicy policy;
    private final ApprovalEvidenceRepository evidence;
    private final Clock clock;

    public RefundApprovalService(
            CurrentActor currentActor,
            RefundRequests requests,
            RefundApprovalPolicy policy,
            ApprovalEvidenceRepository evidence,
            Clock clock) {
        this.currentActor = currentActor;
        this.requests = requests;
        this.policy = policy;
        this.evidence = evidence;
        this.clock = clock;
    }

    @PreAuthorize("hasAuthority('SCOPE_refund.approve')")
    @Transactional(rollbackFor = Exception.class)
    public ApprovalReceipt approve(UUID requestId, long expectedVersion) {
        Actor actor = currentActor.require();

        RefundRequest request = requests
                .lockByTenantAndId(actor.tenantId(), requestId)
                .orElseThrow(RequestNotVisibleException::new);

        policy.requireCanApprove(actor, request);
        request.requireWorkflowVersion(expectedVersion);
        request.requirePendingApproval();
        request.requireIndependentChecker(actor.personId());
        request.requireSubmittedSnapshotUnchanged();

        ApprovalReceipt receipt = request.approve(
                actor.personId(), clock.instant());

        requests.save(request);
        evidence.append(request, actor, receipt);
        return receipt;
    }
}
~~~

### 7.1. Contracts that must be implemented

| Component | Required responsibility in the sample |
|---|---|
| `CurrentActor.require()` | Resolve verified principal and tenant; reject when valid context is missing |
| `lockByTenantAndId` | Query within tenant, lock record until end of transaction per chosen database contract |
| `policy.requireCanApprove` | Check scope, membership, assignment, and authority limits on the loaded request; reject before mutation |
| `requireWorkflowVersion` | Compare server-side version with the version the approver reviewed; client input is only a concurrency condition |
| `requirePendingApproval` | Only allow transition from the pending-approval state |
| `requireIndependentChecker` | Verify approver identity differs from maker per policy; two accounts are not necessarily two people |
| `requireSubmittedSnapshotUnchanged` | Ensure current material content matches the snapshot submitted for approval |
| `approve` | Create approval bound to tenant, request, approver, and content version/snapshot; transition state and increment workflow version |
| `save` and `evidence.append` | Persist aggregate and success evidence in the same transaction and same transactional resource in the sample |

`ApprovalReceipt` is the approval result, not proof that funds were transferred. Material content may include amount, currency, beneficiary account, and refund reason. Any path modifying these fields must invalidate prior approvals or create a new revision per domain rules.

The sample uses a single workflow version to detect stale approval screens. Therefore, **every modification to material content must also increment the workflow version**. If the model separates content version and workflow version, the command must carry enough preconditions to bind the exact content the user reviewed. Do not check only the state version and approve different content.

### 7.2. Transaction annotations require runtime infrastructure

A suitable transaction manager and enabled transaction annotation support—such as `@EnableTransactionManagement` when configuring manually—are required. In proxy mode, calls must go through the proxy. The sample sets `rollbackFor = Exception.class` so validation errors thrown from the method body trigger rollback under that configuration; do not catch errors and return success. Reference: [Spring Framework 7.0: Using @Transactional](https://docs.spring.io/spring-framework/reference/7.0/data-access/transaction/declarative/annotations.html).

`@Transactional` does not by itself lock a request, create a unique constraint, or protect an aggregate limit across multiple requests. Those mechanisms belong to repository and database contracts. If evidence uses a different database or calls an audit service over HTTP, this annotation does not make both places commit atomically.

`@PreAuthorize` in the sample checks the authority; object policy and data-dependent guards live in the transactional method body. Do not assume a bean invoked from SpEL already executes inside the method's transaction merely because the method has both annotations. Advisor ordering must be designed explicitly if the application relies on it.

### 7.3. Choose concurrency mechanisms based on invariants

With request locking, two checkers approving the same request are serialized on that record. After the first transaction commits, the second transaction reads the new state/version and rejects another transition.

If optimistic locking is used instead of pessimistic locking, the repository must verify the version at write time and handle conflicts. Do not emit external side effects before knowing the write/commit succeeded. Client-supplied `expectedVersion` helps detect stale data; a caller with the current version must still have permission.

An aggregate limit such as "each checker may approve at most X per day" requires protecting the corresponding aggregate data as well. Locking two different requests does not prevent two transactions from jointly exceeding that limit.

Membership or policies can also change concurrently. Transactions and locks on the request **do not automatically lock authorization data**. The application must define when permissions take effect: at decision acceptance, or whether revocation must be coordinated with business updates using dedicated locks, versions, or protocols. Recording the policy version aids investigation; merely recording the version does not prevent races.

## 8. Spring proxies: annotations enforce only on valid call paths

In Spring AOP proxy mode, `this.method()` calls do not pass through proxy advice. With class-based proxies, `private` or `final` methods cannot be advised via overriding; `final` classes cannot be subclassed for proxying. Verify the actual proxy type in use. [Spring Framework 7.0: Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/7.0/core/aop/proxying.html).

### 8.1. A call path that weakens authorization conditions

The sketch below is intentionally flawed; `performApproval` represents the update logic:

~~~java
@Service
public class UnsafeRefundWorkflow {
    @PreAuthorize("isAuthenticated()")
    public ApprovalReceipt reviewAndApprove(UUID id, long version) {
        return this.approve(id, version);
    }

    @PreAuthorize("hasAuthority('SCOPE_refund.approve')")
    @Transactional
    public ApprovalReceipt approve(UUID id, long version) {
        return performApproval(id, version);
    }
}
~~~

A caller entering `reviewAndApprove` through the proxy only encounters the authenticated check on the outer method. The `this.approve` call does not trigger the authority check or transaction advice declared on the inner method. Even if a transaction already exists from the caller, the body may still run inside that transaction; this does not prove the inner annotations took effect.

The clean structure for this situation is to move the approval use case to the `RefundApprovalService` bean in Section 7 and inject that bean into the orchestrating bean. The orchestrating bean calls `approvalService.approve(...)` through the proxy. Keep domain guards inside the use case so every approval path follows one contract.

If a helper is strictly an internal detail of an already-protected use case, it can be a normal private method. Do not treat annotations on helpers as independent authorization boundaries.

### 8.2. Other call paths to inspect

| Call path | What must be proven |
|---|---|
| Controller injects service | The injected reference is a managed bean; rules and transactions activate on call |
| Consumer/scheduler injects service | Has appropriate principal/machine policy and passes through the same use-case boundary |
| `new RefundApprovalService(...)` | Manually instantiated objects do not get a Spring proxy; never use this on paths requiring advice |
| Same-instance call | Do not rely on method advice for internal calls; enforce conditions at the actual entry point |
| Repository injected directly into admin controller | This path can bypass application services; must have its own permission/guard design or change dependency |
| Unit test instantiating service with `new` | Can test pure Java guards, but does not verify annotation enforcement |

Adding annotations during code review alone is not enough. You must trace which caller holds which reference and which calls actually traverse a proxy.

## 9. Post-execution checks do not replace pre-mutation guards

`@PostAuthorize` evaluates after the method executes. Do not use it as the primary guard for write commands; Spring documentation also advises against this pattern for database writes. [Spring Security 7.0: Authorization Method Results](https://docs.spring.io/spring-security/reference/7.0/servlet/authorization/method-security.html#_authorization_method_results_with_postauthorize).

Suppose a method updates state, calls a provider, and only then checks ownership on `returnObject`. When denied, the provider may already have received the command. Database rollback cannot undo that effect. With multiple advisors, you also must determine exactly when the transaction committed.

For read use cases, result checks can serve as an additional layer if reading creates no side effects and data cannot leak beforehand via caches, logs, or callbacks. Scoped queries and minimal projections still help restrict what gets loaded.

Similarly, filtering collections after reading does not solve authorization on total counts, pagination, or aggregates. A response with unauthorized rows removed can still leak counts or total amounts if the aggregation spanned the whole tenant. Read contracts must protect both metadata and individual items.

## 10. Workers, retries, and idempotency also need permission boundaries

### 10.1. Separate approval from effect execution

An illustrative state machine:

~~~text
DRAFT
  → PENDING_APPROVAL
  → APPROVED
  → EXECUTION_QUEUED
  → EXECUTING
  → SUCCEEDED
~~~

Cancel, fail, or retry transitions must be declared explicitly. Approval authority does not implicitly grant permission to create executions, change beneficiary accounts, or mark operations succeeded. Each use case protects the transitions it owns.

If a `RefundApproved` event must be emitted, an outbox record can be written in the same approval transaction. The event states that a decision was recorded; it does not authorize consumers to perform arbitrary related actions. The execution-creation flow must still validate that the approval is valid for the current content and state per the system's contract.

### 10.2. Do not assume SecurityContext follows threads or messages

Spring Security typically stores `SecurityContext` per thread. When offloading work to another thread, intentional context propagation is required; Spring provides wrappers such as `DelegatingSecurityContextRunnable` and related executors. [Spring Security 7.0: Concurrency Support](https://docs.spring.io/spring-security/reference/7.0/servlet/integrations/concurrency.html).

In-process context propagation is not a durable authorization protocol across message queues. A consumer in another process must verify command origin, machine actor, tenant, and permitted scope via its own mechanism.

An asynchronous command may store `tenantId`, `requestId`, `initiatedBy`, `approvedContentVersion`, `decisionId`, `commandId`, and policy version. These fields are trustworthy only when produced by a controlled producer and verified by the consumer against authoritative data. JSON self-reporting `initiatedBy = admin` creates no authority.

Distinguish the initiator, the approver, and the executing principal. If a worker uses a service account, that account needs permission only for the command types and tenants assigned to it. Never fall back to system privileges when context is missing.

The system must decide whether an accepted command remains valid after the initiator's permissions are revoked. For high-risk actions, execution may need to re-verify current conditions. This decision must be specified per workflow; do not let retries accidentally adopt a different policy from the initial run.

### 10.3. Duplicate requests must not bypass authorization

The service in Section 7 uses state/version to prevent a second approval. Resending the same request and version after the first commits may produce a conflict; that sample does not yet promise returning the same receipt.

To support retries returning the same result, an idempotency ledger with an explicit key scope and fingerprint is required, for example:

~~~text
key scope = tenant + actor/delegation scope + action + client key
fingerprint = request ID + material command fields + expected version
stored result = minimal receipt + operation ID + processing status
~~~

The scope may vary by business needs, but must prevent one caller from retrieving another caller's private results. Same key with a different fingerprint must be rejected per the API contract. Claiming the key, persisting changes, and storing the result must be consistent, with appropriate unique constraints and concurrency control.

**Before returning a stored receipt, you must still authenticate the caller and verify permission to read that result in the current scope.** The replay branch must recognize an already-completed command without requiring the state to still be pending approval; re-applying all transition guards would reject valid retries merely because the first attempt succeeded. This does not permit skipping object authorization.

On the provider side, the outbox may redeliver. Consumers must detect duplicate commands, use provider deduplication capabilities where available, and reconcile uncertain outcomes after timeouts. Authorization annotations and database transactions do not by themselves guarantee external side effects occur exactly once.

## 11. Errors and audits must accurately reflect decisions

| Situation | Meaning to preserve in the contract |
|---|---|
| No valid credentials | Authentication failed; for bearer APIs usually handled with a 401 response per configuration |
| Valid caller lacking authority or disallowed by object policy | Permission denied; may be 403, or a response hiding object existence per policy |
| Object not visible in scope | Do not return out-of-scope data; separate internal reason from public message |
| Authorized caller but state/version no longer valid | Business conflict, such as 409 per API contract; never silently turn into "approved successfully" |
| Failure saving data/evidence | Never return a success receipt when the transaction did not commit |

Do not map every exception to 403: that hides system errors and conflicts. Nor catch `AccessDeniedException` and return HTTP 200 with a sensitive object. Outside HTTP, callers must handle denial errors explicitly; HTTP responses do not appear automatically inside message consumers.

Success evidence can include tenant, request ID, action, resolved actor identity, delegator if applicable, approved version/snapshot, policy version, and correlation/command ID. Pick the minimal data needed for traceability; do not log bearer tokens or full sensitive payloads.

In the sample, success evidence in the same transaction rolls back when mutation fails. **Denial** events need a separate recording channel if they must survive rollback; define behavior when that channel fails and avoid turning logs into a data-leak vector. A denied attempt may produce a security event, but must never produce an approval, execution outbox entry, or unintended balance change.

## 12. Testing each boundary and final effects

A 403 response alone does not prove the intended rule ran. It could come from CSRF, a route rule, or an object policy. Craft test inputs so each test reaches only the specific boundary under observation.

### 12.1. Attack test-case matrix

| Test case | Outcome to prove |
|---|---|
| Valid token missing `SCOPE_refund.approve` | Route rejects; use case creates no effects |
| Direct service bean call with read authority | Method security denies before method body |
| Approve authority present but request belongs to another tenant | No details leaked, no data changed in that tenant |
| Same tenant but outside assigned scope | Object policy denies even though route and method rules pass |
| Maker uses a second account sharing the same person identity | Does not bypass independent-checker rule |
| Approve request in DRAFT or cancelled state | State guard rejects, no approval created |
| Amount or beneficiary changed after opening approval screen | Version/snapshot guard prevents approving unreviewed content |
| Two transactions concurrently approve the same version | Only the policy-allowed number of approvals commits; the other conflicts or replays per contract |
| Two different requests consume the last remaining quota | Aggregate limit is not exceeded due to race |
| Key replayed by a different actor/tenant | Does not obtain private receipt or result |
| Same key with changed request ID/command content | Different fingerprint detected, no new effects created |
| Invoked via batch endpoint, admin endpoint, or consumer | Does not bypass corresponding method/object/state guards |
| New route or public method added | Default-deny on designed surface, with explicit tests for granted permissions |
| Membership revoked before new decision | Enforces the published permission-effective policy |
| Transaction fails saving evidence or request | No partially committed approval remains in same-database pattern |

Every denial test should inspect persisted data, approval counts, outbox entries, and relevant provider calls. When verifying post-commit/rollback state, read via a fresh transaction/connection per the test infrastructure; an entity still sitting in the test's persistence context can mask actual state.

### 12.2. Minimal example: proving method security runs on a bean

This is a standalone test to observe pre-body interception, not a full test of the refund aggregate. It requires JUnit Jupiter, `spring-test`, Spring Security, and `spring-security-test` compatible with the reference version. Spring supports creating a test `SecurityContext` with `@WithMockUser`. [Spring Security 7.0: Testing Method Security](https://docs.spring.io/spring-security/reference/7.0/servlet/test/method.html).

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@SpringJUnitConfig(MethodBoundaryTest.Config.class)
class MethodBoundaryTest {
    @Autowired ApprovalProbe probe;
    @Autowired AtomicInteger effectCounter;

    @BeforeEach
    void resetCounter() {
        effectCounter.set(0);
    }

    @Test
    @WithMockUser(authorities = "SCOPE_refund.read")
    void missingApproveAuthorityIsDeniedBeforeBody() {
        assertThrows(AccessDeniedException.class, () -> probe.approve());
        assertEquals(0, effectCounter.get());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_refund.approve")
    void approveAuthorityReachesBody() {
        probe.approve();
        assertEquals(1, effectCounter.get());
    }

    @Configuration(proxyBeanMethods = false)
    @EnableMethodSecurity
    static class Config {
        @Bean
        AtomicInteger effectCounter() {
            return new AtomicInteger();
        }

        @Bean
        ApprovalProbe approvalProbe(AtomicInteger effectCounter) {
            return new ApprovalProbe(effectCounter);
        }
    }

    public static class ApprovalProbe {
        private final AtomicInteger effectCounter;

        public ApprovalProbe(AtomicInteger effectCounter) {
            this.effectCounter = effectCounter;
        }

        @PreAuthorize("hasAuthority('SCOPE_refund.approve')")
        public void approve() {
            effectCounter.incrementAndGet();
        }
    }
}
~~~

The test injects `probe` from a context with method security enabled; it does not instantiate the probe inside the test method. The allow case confirms the method body works, while the deny case proves missing authority prevents the body from executing.

`@WithMockUser` creates a test principal, not a real JWT. For real services where `CurrentActor` requires a JWT or custom principal, supply a fixture with the matching principal type—such as a custom `@WithSecurityContext`—and corresponding membership mappings. Using the wrong principal type and seeing an error does not test the intended object policy.

### 12.3. HTTP tests must keep the filter chain active

With MockMvc, integrate the Spring Security filter chain according to the application's test setup. Do not disable filters to make authorization tests pass. When CSRF is enabled, POST tests verifying authorities need a valid CSRF token. [Spring Security 7.0: Testing with CSRF Protection](https://docs.spring.io/spring-security/reference/7.0/servlet/test/mockmvc/csrf.html).

The snippet below sits in a fixture containing the controller, security configuration, and filter-integrated MockMvc; `requestId` is a test data ID. It intentionally lacks the approve authority:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.http.MediaType.APPLICATION_JSON;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Inside a test method:
mvc.perform(post("/api/refunds/{id}/approve", requestId)
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_refund.read")))
        .with(csrf())
        .contentType(APPLICATION_JSON)
        .content("{\"expectedVersion\":4}"))
    .andExpect(status().isForbidden());
~~~

With the HTTP rule in Section 3, this case must be blocked before the service. Additionally verify that the service/provider was not called or that persisted data did not change according to the chosen test level.

`jwt()` supplies a mock JWT/principal for authorization tests. It does not prove the decoder actually checks signatures, expiry, issuer, or audience. A separate authentication test group through the real bearer token/decoder path is needed. [Spring Security 7.0: Testing JWT Authentication](https://docs.spring.io/spring-security/reference/7.0/servlet/test/mockmvc/oauth2.html#_testing_jwt_authentication).

To test object policy, use valid approve authority, a contract-compliant principal, and valid CSRF if required; then target an out-of-scope object. To test the service proxy, call the bean directly instead of going through an already-blocking route. To test transactions/locks, use the test environment's real database and transactions, coordinating contention rather than merely making two sequential calls.

The code snippets in this lesson are samples for implementation and testing in an application; they have not been executed against a specific application repository during authoring.

## 13. Exercise: identify boundaries of an approval flow

Given an API `POST /api/refunds/{id}/approve` accepting `expectedVersion`. Users can call the API directly; the system also has a batch endpoint and a consumer. Tenant is selected via a header, and callers hold memberships across multiple tenants.

1. Map the call paths from every entry point to where the approval is persisted. Mark the filter chain, proxies, tenant resolution, and actual transactions.
2. Write the invariants for the right object, independent checker, content snapshot, and state/version. Specify which data comes from the principal, which must be looked up, and which fields are merely untrusted inputs.
3. Place the authority rule on the use case and the object policy on the request used for updating. Explain why a caller holding the coarse-grained authority can still be denied.
4. Choose locks/versions along with any aggregate quota protection if applicable. Show what happens when two checkers approve concurrently or when membership is revoked.
5. Design replay: what happens when someone holding the key lacks permission to read the receipt; how the same key with a changed request ID is handled.
6. Write test cases calling HTTP, calling the bean, and calling the consumer. For each denial case, state which data must remain unchanged and which security events are allowed to appear.

Deliverables are a call-path map, permission/state contracts, and observable effect checks. A `@PreAuthorize` placement counts as an effective boundary only when real call paths traverse it and data-dependent invariants remain protected at mutation time.
