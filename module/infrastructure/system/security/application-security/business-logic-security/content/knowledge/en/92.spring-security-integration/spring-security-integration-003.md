# SecurityContext actor identity

## 1. Objective and scenarios to protect

In the **Spring Security Integration** chapter, obtaining the right actor identity is the foundation for object-level authorization, preventing self-approval, recording audits, and handling duplicate commands. If an application takes the performer from the request body or an unauthenticated header, business checks may look structurally right while being applied to the wrong person.

For example, Alice creates a purchase request and only Carol is allowed to approve it. Alice adds `approverId=Carol` or an `X-Actor-Id` header so the application records Carol as the approver. If the server trusts this data, the non-self-approval rule can be bypassed without compromising Carol's session.

This lesson focuses on how to:

- Read the identity established in `SecurityContext`.
- Distinguish authenticated principal, business actor, tenant, and object-level permissions.
- Build an adapter that converts the principal into an actor with a stable identifier.
- Reject anonymous tokens, non-conforming principals, and missing contexts.
- Bring the actor into approval decisions together with transaction boundaries.
- Handle thread switches, background tasks, audits, and identity-spoofing tests.

The examples use Java 17+ with the Servlet/Spring MVC model, and the APIs are aligned with Spring Security 7.0 documentation. These are illustrative components, not a complete project or instructions to change your existing application's dependencies. Applications must use compatible versions and authentication configurations appropriate to their project.

## 2. Concepts that must be separated

### 2.1. From context to business decision

```text
Verified credential/session/token
-> Authentication in SecurityContext
-> Principal per the authentication mechanism contract
-> Mapping to internal account/actor
-> Resolving current tenant and permissions
-> Checking object, revision, workflow, and invariants
-> Executing command within a consistent boundary
```

`SecurityContextHolder` provides the context containing `Authentication`. In the default Servlet configuration, this information is bound to the processing thread. `Authentication` holds the principal and authorities; the principal type depends on the authentication mechanism. [Spring Security 7.0 — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/7.0/servlet/authentication/architecture.html).

Identity answers "who is acting." Authorization answers "what may this subject do with which object." The state machine and invariants further decide "is this action valid given the current state and data."

### 2.2. Actor is not synonymous with every ID in a request

| Value | Meaning | Appropriate source |
| --- | --- | --- |
| Actor/account ID | Subject performing the action | Verified authentication and internal mapping |
| Requester ID | Person who created the request | Stored object data |
| Target user ID | User object being acted upon | Input requiring authorization check, not the actor |
| Approver ID | Person actually making the approval decision | Actor at approval time, never taken arbitrarily from the body |
| Tenant ID | Selected and authorized data scope | Verified tenant context, membership, and object |
| Correlation ID | Trace linkage across processing steps | Controlled tracing mechanism, not proof of identity |

An "manage Bob's account" endpoint still has the manager as the actor, not automatically Bob. Acting on behalf of someone else requires an explicit delegation model, not swapping the actor ID and erasing the trace of who actually initiated it.

## 3. SecurityContext is the source of identity within a trust boundary

### 3.1. Reading context does not replace authentication

In a properly configured Servlet flow, authentication filters/providers verify credentials or tokens before placing the result into the context. The application service reads that result; it does not parse an actor header itself to decide who is calling.

However, the context is not an unforgeable certificate against code running in the same JVM. A custom filter or code allowed to call `setContext` can install a wrong authentication. Therefore, control which components are allowed to establish identity and never build filters that trust raw actor IDs from input.

Identity headers supplied by a reverse proxy/gateway are meaningful only with a complete pre-authentication design: network boundaries, sender authentication, stripping forged client headers, and mapping rules. A header name sounding "internal" does not create that guarantee.

### 3.2. Never fall back to a system actor

When the context is missing or the principal is unsupported, a protected business action must fail closed per contract. Dangerous fallbacks include:

- Missing user falls back to an admin/system account.
- Wrong principal type parses `getName()` as an arbitrary account ID.
- Worker missing context grabs requester ID from the payload and treats it as authenticated.
- Missing membership trusts the tenant in the request to proceed.

A valid system actor must be designed and authenticated via its own path with limited privileges. It is not a fallback for identity-resolution failures.

### 3.3. Stable identities over display names

Do not use mutable emails, display names, or usernames as unique keys for financial decisions, self-approval checks, or long-term audits unless the system guarantees corresponding immutability.

Actors should use an immutable internal account ID per contract. For federated identities, store the identity source and mapping relationship; identical name strings from two different sources do not automatically represent the same person.

## 4. Anonymous users and authentication assurance levels

### 4.1. Having an Authentication does not mean logged in

Spring Security may place an `AnonymousAuthenticationToken` in the context for an unauthenticated request. Therefore, having a non-null authentication in the context is not enough to conclude an authenticated actor exists. [Spring Security 7.0 — Anonymous Authentication](https://docs.spring.io/spring-security/reference/7.0/servlet/authentication/anonymous.html).

Do not rely solely on:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    // Not enough to conclude a logged-in user exists.
}
```

An anonymous token can carry the authenticated flag in its model. You must distinguish the type/trust level of the authentication rather than comparing the principal to a string like `"anonymousUser"` and assuming everything else is safe.

### 4.2. AuthenticationTrustResolver

`AuthenticationTrustResolver` provides a way to distinguish anonymous and remember-me authentications. In the 7.0 API, `isAuthenticated(authentication)` checks that authentication is non-null, authenticated, and not anonymous; `isFullyAuthenticated` also excludes remember-me. [Spring Security 7.0 — AuthenticationTrustResolver](https://docs.spring.io/spring-security/reference/7.0/api/java/org/springframework/security/authentication/AuthenticationTrustResolver.html).

"Fully authenticated" under this classification does not by itself prove MFA, recent authentication, or signing of the exact transaction content. If an action requires step-up authentication, the application must verify additional evidence and recency per policy.

In the example, the adapter establishes whether an authenticated actor exists; the approval service additionally requires non-remember-me authentication. Both conditions are stated explicitly rather than conflating identity with all assurance requirements.

## 5. Designing principals and internal actors

### 5.1. Principal contract in the example

The example designates `AppPrincipal` as the principal constructed by the trusted authentication layer. It holds the internal account ID and the active tenant selected through a valid process.

The following types belong in separate Java files per Java's public type rules:

```java
import java.security.Principal;
import java.util.Objects;
import java.util.UUID;

public record AppPrincipal(
        UUID accountId,
        UUID activeTenantId) implements Principal {

    public AppPrincipal {
        Objects.requireNonNull(accountId);
        Objects.requireNonNull(activeTenantId);
    }

    @Override
    public String getName() {
        return accountId.toString();
    }
}
```

```java
import java.util.Objects;
import java.util.UUID;

public record Actor(UUID accountId, UUID tenantId) {
    public Actor {
        Objects.requireNonNull(accountId);
        Objects.requireNonNull(tenantId);
    }
}
```

`AppPrincipal` is not created automatically just because the application uses form login. With default mechanisms, the principal may be `UserDetails`; a JWT resource server may use a different principal. You need a verified adapter/provider/converter that constructs the right contract, or a resolver tailored to the actual principal type.

Never build an authenticated token directly from a client-submitted DTO containing `accountId`, tenant, and roles. A record with type-valid fields does not prove a trusted identity source.

### 5.2. Tenant in a principal is a controlled choice, not a permanent grant

Tenant selection can start from user input, but the server must verify the actor is permitted to operate in that tenant. When membership is revoked, an old principal must not retain permissions indefinitely.

In the lesson's model, every sensitive command re-checks that the account is active and the membership is current. If policy requires revocation to take effect atomically with transactions, data/coordination mechanisms must support that guarantee; re-reading a single row without coordination does not prevent races.

Do not mutate a shared principal or context mid-flight to switch tenants for an already-started command. A command needs a consistent actor/tenant snapshot, while authorization decisions remain checked against policy.

### 5.3. Actor record is not a self-issued capability

The domain can accept `Actor` as a parameter for testability and to reduce Spring coupling. However, inbound application adapters must be the ones obtaining it from a trusted source.

Do not let clients call an endpoint accepting a raw actor record and pass it to the domain as verified. Naming a type `Actor` does not turn an input into proof of authentication.

## 6. Building a CurrentActor adapter with explicit rejection behavior

### 6.1. Port for the application service

```java
public interface CurrentActor {
    Actor require();
}
```

An illustrative directory:

```java
import java.util.UUID;

public interface ActorDirectory {
    Actor requireActiveMembership(UUID accountId, UUID tenantId);
}
```

Contract of `requireActiveMembership`: resolve account/tenant from authoritative data, reject inactive accounts or invalid memberships, and return the requested ID pair when satisfied. It does not automatically grant all permissions on objects within that tenant.

### 6.2. Adapter reading SecurityContext

```java
import org.springframework.security.authentication.AuthenticationCredentialsNotFoundException;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

@Component
public class SecurityContextCurrentActor implements CurrentActor {
    private final AuthenticationTrustResolver trustResolver =
        new AuthenticationTrustResolverImpl();

    private final ActorDirectory actorDirectory;

    public SecurityContextCurrentActor(ActorDirectory actorDirectory) {
        this.actorDirectory = actorDirectory;
    }

    @Override
    public Actor require() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        if (!trustResolver.isAuthenticated(authentication)) {
            throw new AuthenticationCredentialsNotFoundException(
                "An authenticated actor is required"
            );
        }

        if (!(authentication.getPrincipal() instanceof AppPrincipal principal)) {
            throw new AuthenticationServiceException(
                "Unsupported principal contract"
            );
        }

        return actorDirectory.requireActiveMembership(
            principal.accountId(),
            principal.activeTenantId()
        );
    }
}
```

The adapter does not read the body, query string, or `X-Actor-Id`. It does not fall back when the principal is the wrong type. A principal contract mismatch should be observed as a configuration/integration error and fail safely without disclosing internal details to the client.

Exception types and response mappings must be verified in the application's filter chain/error handling. APIs may use an entry point/handler returning 401 or 403 depending on the scenario; web forms may redirect to login. Do not infer the final response solely from an exception in a unit test.

This adapter supports only the `AppPrincipal` contract. If the application uses multiple authentication mechanisms, provide explicit resolvers per mechanism and controlled selection rules; never fail a cast and trust `getName()` as a generic fallback.

## 7. Using the actor in application services and transactions

### 7.1. Endpoints do not accept arbitrary approvers

An approval request may contain:

```json
{
  "expectedRevisionId": "85d3db65-13b8-47ba-848c-7d93dd7ecb70",
  "idempotencyKey": "approve-request-example-001"
}
```

No `approverId` is needed to identify who is approving. The actor is obtained by the service from `CurrentActor`; the requester and the data being approved come from the persisted object.

Unknown fields in JSON may be rejected or ignored per API configuration. What is mandatory is that they cannot alter the actual actor or protected business data.

### 7.2. Illustrative service

The dependencies below are hypothetical business ports that must be implemented in a project:

```java
import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PurchaseApprovalApplicationService {
    private final CurrentActor currentActor;
    private final PurchaseRequestRepository requests;
    private final PurchaseApprovalPermissions permissions;
    private final ApprovalCommands approvalCommands;

    public PurchaseApprovalApplicationService(
            CurrentActor currentActor,
            PurchaseRequestRepository requests,
            PurchaseApprovalPermissions permissions,
            ApprovalCommands approvalCommands) {
        this.currentActor = currentActor;
        this.requests = requests;
        this.permissions = permissions;
        this.approvalCommands = approvalCommands;
    }

    @Transactional
    @PreAuthorize(
        "isFullyAuthenticated() and hasAuthority('PURCHASE_APPROVE')"
    )
    public void approve(
            UUID requestId,
            UUID expectedRevisionId,
            String idempotencyKey) {
        Actor actor = currentActor.require();

        PurchaseRequest request = requests
            .findForUpdate(actor.tenantId(), requestId)
            .orElseThrow(() -> new AccessDeniedException(
                "Request is not accessible"
            ));

        permissions.requireCanApprove(actor, request);

        if (request.requesterId().equals(actor.accountId())) {
            throw new AccessDeniedException("Self approval is forbidden");
        }

        approvalCommands.approveOnce(
            actor,
            request,
            expectedRevisionId,
            idempotencyKey
        );
    }
}
```

Port contracts:

| Component | Responsibility |
| --- | --- |
| `findForUpdate(tenantId, requestId)` | Read/lock the right object within the tenant, rather than loading cross-tenant and forgetting to check |
| `requireCanApprove(actor, request)` | Check current permission on the object and approval relationship |
| `approveOnce(...)` | Verify revision, state, and idempotency; record approval and transition state consistently |
| Local transaction | Cover required changes and audit/outbox according to design |

Authorities in authentication are coarse-grained conditions. `requireCanApprove` must still protect membership, scope, and current permissions per policy; authorities granted earlier may not reflect all subsequent data changes.

### 7.3. The right identity still needs the right invariants

Carol being the right actor is not enough to approve a cancelled request or a revision different from the content Carol reviewed. `expectedRevisionId` binds approval intent to specific content; the service must reject on mismatch.

Resubmitting the same command must not create a second approval or increment business versions outside the contract. Idempotency must have an appropriate scope and verify content; it must not allow Alice to use Carol's key to retrieve data or make decisions on Carol's behalf.

Actor and tenant must be recorded alongside the actual committed approval. Never write Carol into the audit log merely because the body claimed Carol was the approver or because the request operated on Carol's object.

## 8. Enable method security and understand proxy limits

### 8.1. Annotations must be activated

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

Spring Security supports `@PreAuthorize` on services when method security is enabled; adding the starter alone does not activate method-level annotations. [Spring Security 7.0 — Method Security](https://docs.spring.io/spring-security/reference/7.0/servlet/authorization/method-security.html).

HTTP authentication/authorization configuration must still exist and be tested. This lesson does not present a single `SecurityFilterChain` because form/session, bearer tokens, and pre-authentication have different contracts.

### 8.2. Do not let tests bypass the real execution path

With standard AOP proxying, invoking via a Spring-managed bean is necessary for the corresponding interceptors to run. A direct internal call within the same instance can bypass the proxy; instantiating the service with `new` in tests also does not prove `@PreAuthorize` executed.

Domain guards in the service are necessary barriers, not an excuse to skip proxy testing. Integration tests must invoke the real bean through the path the application uses.

Do not assume an authorization expression querying the database runs inside the body's transaction/lock merely because the method also has `@Transactional`. Advisor ordering and consistency design must be understood; mutable business conditions still need checking at the appropriate boundary.

## 9. @AuthenticationPrincipal and JWT mechanisms

### 9.1. Resolving the principal in controllers when needed

Spring MVC provides `@AuthenticationPrincipal` to resolve `Authentication.getPrincipal()` into a controller parameter. This annotation retrieves the principal under the existing authentication mechanism; it does not automatically convert it into a business actor. [Spring Security 7.0 — Spring MVC Integration](https://docs.spring.io/spring-security/reference/7.0/servlet/integrations/mvc.html).

For example, a profile-only endpoint might use:

```java
@GetMapping("/me")
public ProfileView me(
        @AuthenticationPrincipal AppPrincipal principal) {
    return profiles.loadForAuthenticatedPrincipal(principal);
}
```

This example assumes the endpoint is protected and the principal contract is properly configured. Null or mismatched types must be handled per policy; never fall back to a high-privilege default profile.

For sensitive commands, the application service in this lesson calls `CurrentActor` itself so controllers, job adapters, or other callers cannot pass an arbitrary actor and have it treated as verified.

### 9.2. JWT does not default to an AppPrincipal

In standard JWT resource server configurations, the principal is `Jwt`, and authentication may be `JwtAuthenticationToken`. Applications must map according to their actual configuration rather than using the same cast as a custom principal.

Spring documentation describes how resource servers verify JWTs and map principals/authorities. Additional checks such as audience must be configured per the API contract; merely being able to read claims does not constitute token verification. [Spring Security 7.0 — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/7.0/servlet/oauth2/resource-server/jwt.html).

A business mapping flow can look like:

```text
JWT verified by properly configured decoder/validators
-> trusted issuer + subject per identity contract
-> internal account within the issuer's namespace
-> permitted tenant selection
-> current membership/account
-> Actor used for business decisions
```

Do not take a raw JWT from the body and base64-decode it to build an actor. Do not use an un-namespaced `sub` if the system supports multiple issuers; nor substitute email or `getName()` for identity without checking how the converter defines them.

Even a signed tenant claim must match the issuer's trust contract and application permissions. It does not automatically grant access to every object sharing that tenant ID, and membership may change while the token remains valid.

## 10. ThreadLocal, asynchronous tasks, and actor bleed risks

### 10.1. Thread switches require explicit propagation

Do not assume an arbitrary executor or `CompletableFuture` shares the current request's context. Missing context can fail jobs; leaked context can run a job under the previous request's identity.

Spring provides wrappers such as `DelegatingSecurityContextRunnable` and `DelegatingSecurityContextExecutor` to install the context when a task runs and clear it afterward. [Spring Security 7.0 — Concurrency Support](https://docs.spring.io/spring-security/reference/7.0/servlet/integrations/concurrency.html).

Example with a lifecycle-managed executor:

```java
import java.util.concurrent.Executor;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;

public final class RequestTaskDispatcher {
    private final Executor securedExecutor;

    public RequestTaskDispatcher(Executor managedDelegate) {
        this.securedExecutor =
            new DelegatingSecurityContextExecutor(managedDelegate);
    }

    public void dispatch(Runnable task) {
        securedExecutor.execute(task);
    }
}
```

The single-argument constructor of the wrapper captures the context at submission time. It differs from passing a fixed context into the wrapper and reusing that same identity for every task.

The example only illustrates in-process propagation. You must integrate the actual executor the application uses, including the `@Async` path if applicable; registering an unused bean does not alter task behavior.

### 10.2. Propagated context is neither a deep copy nor a permanent license

Do not mutate `Authentication`, mutable principals, or a shared context to change user/tenant for another task. Propagating context does not guarantee permissions remain fresh, nor does it capture a full snapshot of the business transaction.

Slow tasks must still re-verify required conditions at execution time. An authentication classified as full does not prove a token/session or transaction approval remains valid after a long delay.

Do not use `MODE_GLOBAL` in a multi-user web application to "fix lost context." Do not treat `MODE_INHERITABLETHREADLOCAL` as a general solution for thread pools: inheriting at thread creation time is not equivalent to passing the right actor per submitted task.

### 10.3. Context cleanup prevents identity leaks

In Spring Security-managed web flows, the framework handles context cleanup. With custom threads/tasks or test code that manually sets the context, ensure cleanup runs even on exception paths.

Never store the "current user" in a static field, nor cache the first request's actor in a singleton service. A singleton can hold an adapter that resolves the actor per invocation; it must not hold a mutable actor shared across requests.

This lesson uses the Servlet model only. Reactive applications need corresponding context mechanisms; do not blindly port ThreadLocal assumptions to a different execution model.

## 11. Durable jobs, service actors, and delegation

### 11.1. Do not serialize SecurityContext into queues

Jobs may run after the request finishes, across restarts, or inside another service. Do not store full `Authentication` objects, credentials, or bearer tokens to retain user permissions indefinitely.

You can store traceability metadata:

```text
businessCommandId, tenantId, objectId, objectRevision
initiatedByAccountId, acceptedAt, policyVersion
authorizationReference if applicable
jobId, correlationId
```

These fields describe an accepted command and its origin. They are not by themselves proof that the queue sender had permission to create the command; queue producers and consumers must be authenticated, authorized, and validated per contract.

### 11.2. Choose an explicit execution model

| Model | What must be verified |
| --- | --- |
| Worker executes an already-approved decision | Durable command/approval exists, scope and continuation conditions remain valid |
| Worker acts on behalf of a user | Delegation authority, expiry, scope, and current permissions per policy |
| Service performs its own responsibility | Service identity has scoped permissions on the target objects/actions |
| Operator replay | Operator has replay permission, command remains valid, and no duplicate effects occur |

Do not stuff the requester into the context and pretend the worker is the logged-in requester. If a worker must invoke a service guarded by method security, provide an appropriately designed inbound adapter/service identity; never fabricate a blanket admin authentication just to satisfy annotations.

### 11.3. Separate initiator and executor

Audits may need separate `initiatedBy`, `executedBy`, and `onBehalfOf` fields. A worker running under a service account must not be recorded as if Carol just logged in and approved again.

Delegation does not erase the real actor. Keep the chain of person/service, delegated scope, object, and evidence so accountability can be traced during incident investigation.

## 12. Audits and error outcomes

### 12.1. Record the actor from a server source at the point of action

An approval/audit record may contain:

```text
actorAccountId, actorKind, tenantId
targetObjectId, objectRevisionId
action, decision, reasonCode
policyVersion, businessCommandId
initiatedBy/executedBy if applicable
correlationId, recordedAt
```

Do not take the audit actor from a similarly named field in the DTO. Do not log full principals, sessions, or tokens to "prove who called"; use identifiers and references sufficient for investigation.

For successful actions, business audits must reflect committed results per design. For denials, retain appropriate evidence while avoiding exposing the existence or contents of unauthorized objects.

### 12.2. Distinguish missing identity, missing permission, and workflow violations

| Situation | Handling to define |
| --- | --- |
| Missing or anonymous authentication | Require authentication per API/web mechanism |
| Principal contract mismatch | Reject, observe integration error, do not fall back |
| Invalid account/membership | Reject per policy, do not trust stale claims instead |
| Valid actor lacking object permission | Create no effects; response must not disclose unauthorized data |
| Authorized actor but invalid request/revision | Reject state transition per business contract |
| Same command already completed | Return/look up previous result after permission check, do not re-execute |

401, 403, 404, or business error codes must align with the application's protocol and non-disclosure policy. The ultimate proof required is the absence of unintended approvals, ledger entries, or side effects—not merely a status code.

## 13. Testing identity and abuse paths

### 13.1. Test that the adapter rejects anonymous tokens

Unit test example using the real adapter and a mock directory. The context is set only to construct the test fixture, not as a production authentication method:

```java
@Test
void anonymousTokenDoesNotBecomeABusinessActor() {
    var context = SecurityContextHolder.createEmptyContext();
    var anonymous = new AnonymousAuthenticationToken(
        "test-key",
        "anonymousUser",
        AuthorityUtils.createAuthorityList("ROLE_ANONYMOUS")
    );
    context.setAuthentication(anonymous);
    SecurityContextHolder.setContext(context);

    try {
        assertTrue(anonymous.isAuthenticated());

        assertThrows(
            AuthenticationCredentialsNotFoundException.class,
            currentActor::require
        );

        verifyNoInteractions(actorDirectory);
    } finally {
        SecurityContextHolder.clearContext();
    }
}
```

This test demonstrates a case easily missed when relying solely on `isAuthenticated()`. Add cases for missing authentication, unauthenticated tokens, wrong principal types, and revoked memberships.

### 13.2. Test that a valid principal maps to the right account and tenant

The success case must prove the adapter queries the directory using the exact account/tenant from the principal placed in the context. The test below uses JUnit Jupiter and Mockito, along with the `AppPrincipal`, `Actor`, `ActorDirectory`, `CurrentActor`, and `SecurityContextCurrentActor` types defined earlier:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;

class SecurityContextCurrentActorTest {
    @Test
    void resolvesInternalActorFromPrincipalAndActiveMembership() {
        UUID accountId = UUID.randomUUID();
        UUID tenantId = UUID.randomUUID();
        Actor expected = new Actor(accountId, tenantId);

        ActorDirectory directory = mock(ActorDirectory.class);
        when(directory.requireActiveMembership(accountId, tenantId))
            .thenReturn(expected);

        CurrentActor currentActor = new SecurityContextCurrentActor(directory);
        var authentication = UsernamePasswordAuthenticationToken.authenticated(
            new AppPrincipal(accountId, tenantId),
            null,
            List.of(new SimpleGrantedAuthority("PURCHASE_APPROVE"))
        );

        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            assertEquals(expected, currentActor.require());
            verify(directory).requireActiveMembership(accountId, tenantId);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

This is a unit test fixture managing context on the test thread manually, without relying on another test harness's auto-restoration mechanism. Creating a fresh context and clearing it in `finally` prevents the fixture from mutating a shared context or leaking the actor into the next test. Spring also recommends creating a new `SecurityContext` rather than modifying the existing context in place when setting authentication programmatically. [Spring Security 7.0 — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/7.0/servlet/authentication/architecture.html).

This test verifies only the identity-resolution contract and directory call with the right IDs; because the directory is mocked, it does not prove real membership checks in the database. Nor does it verify credentials, approval permissions, workflows, or transactions. Those belong to the corresponding authentication, directory, and application service tests.

### 13.3. Test that HTTP ignores spoofed actor headers

The harness below assumes MockMvc includes the Spring Security filter chain, method security, and the real service; the fixture is committed, the approval API maps `AccessDeniedException` to 403, and a valid CSRF token is included to reach business checks.

```java
@Test
void actorHeaderCannotTurnSelfApprovalIntoCarolApproval() throws Exception {
    var f = fixtures.committedRequestCreatedByAlice();
    var before = inspect.businessSnapshot(f.requestId());

    var principal = new AppPrincipal(f.aliceId(), f.tenantId());
    var authentication = UsernamePasswordAuthenticationToken.authenticated(
        principal,
        null,
        List.of(new SimpleGrantedAuthority("PURCHASE_APPROVE"))
    );

    var body = Map.of(
        "expectedRevisionId", f.revisionId().toString(),
        "idempotencyKey", "approve-command-1"
    );

    mvc.perform(post("/purchase-requests/{id}/approve", f.requestId())
            .with(authentication(authentication))
            .with(csrf())
            .header("X-Actor-Id", f.carolId().toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(objectMapper.writeValueAsString(body)))
        .andExpect(status().isForbidden());

    assertEquals(before, inspect.businessSnapshot(f.requestId()));
    assertEquals(0, inspect.approvalCount(f.requestId()));
}
```

Alice in the fixture has the coarse-grained authority and valid membership so the test actually reaches the non-self-approval rule. If CSRF, authentication, or a fixture lacking permission blocks earlier, a 403 may pass without proving what is being tested.

Spring Security Test supports request post-processors for custom authentications. Spring Security must be wired into MockMvc; a standalone controller test does not automatically provide full filter/context integration. [Spring Security 7.0 — Running a Test as a User in Spring MVC Test](https://docs.spring.io/spring-security/reference/7.0/servlet/test/mockmvc/authentication.html).

Because the post-processor injects authentication into the test, it does not prove real credentials/JWTs are verified properly. For JWTs, write decoder/validator tests or HTTP flows using real test tokens to verify signature, issuer, audience, and expiration per configuration.

### 13.4. Required test matrix

| Category | Cases to verify |
| --- | --- |
| Identity source | Body/header/query cannot change the authenticated actor |
| Anonymous | Context holding an anonymous token still yields no business actor |
| Principal | Wrong type or missing mapping is rejected; no falling back to parsing name |
| Tenant | Principal T1 cannot approve T2 objects; tenant input cannot expand membership |
| Permissions | Coarse-grained authority present but object permission missing; revoked permission |
| Approval | Self-approval, changed revision, cancelled or already-decided request |
| Idempotency | Same command creates no new approval; another actor cannot use key to read unauthorized data |
| Proxy | Calling real Spring bean enforces method security; self-invocation paths controlled |
| Async | Two tasks with different actors sharing the same pool do not mix identities |
| Cleanup | Exception in one task does not leak context into the next task |
| JWT | Valid token with invalid account/membership is blocked |
| Worker | Missing context does not fall back to system; `initiatedBy` and `executedBy` are separated |
| Audit | Server-derived actor, accurate tenant/revision; no tokens/credentials logged |
| Assurance | Remember-me or missing step-up fails sensitive action policy |

For thread-pool testing, use a small pool capable of reusing the same threads, bounded barriers/timeouts, and verify both tasks with contexts and tasks that must not inherit one. Do not test a single task for a single user and conclude there is no identity leakage.

## 14. Applied exercise

A Spring MVC application handles purchase approvals. The controller currently accepts `approverId` in the body. The service checks the `APPROVER` role but does not check the object's tenant. A task using `CompletableFuture` reads the context to write audit logs; when no actor is found, the code switches to a system account.

Perform the following:

1. Diagram the identity flow from authentication to the approval decision and point out which data must not be trusted from the client.
2. Design principal/actor mapping with a stable account ID, tenant, and membership verification.
3. Fix the inbound contract so it no longer accepts the approver as the actor source.
4. Place object permission, non-self-approval, revision, and idempotency checks at the appropriate boundaries.
5. Define behavior for anonymous requests, wrong principal types, missing context, or revoked permissions.
6. Choose an async mechanism for short tasks and a service/delegation model for durable jobs.
7. Write tests for spoofed actor header/body, cross-tenant access, anonymous access, and context cleanup across a thread pool.
8. Specify `actor`, `initiatedBy`, `executedBy`, and `revision` to be recorded in audits.

A passing solution must prove identity comes from a trusted authentication boundary, maps cleanly into business logic, and cannot be replaced via input or thread reuse. Correct identity must then pair with permissions, state, revisions, and deduplication to protect the actual action.
