# Authorization event listeners

## 1. Role in business logic security

An authorization event listener is a component that receives events about an authorization decision: whether an invocation was granted or denied at a protection boundary. In the **Spring Security Integration** chapter, listeners help observe behaviors such as attempts to approve another tenant's request, calls exceeding role privileges, or repeated probing of resources the caller does not own.

The goal of this lesson is to build an explainable observability pipeline: where the decision is made, what the listener actually knows, which data is recorded, and how events relate to transaction outcomes. Listeners aid abuse detection; business rules must still be enforced where decisions and state changes take place.

The running example is a refund system with these invariants:

- Only a user belonging to the tenant owning the request may act on that request.
- The request creator must not self-approve their own request.
- Only requests in `PENDING_APPROVAL` may be approved.
- Total refunded amount must not exceed the remaining refundable amount of the original payment.
- Two concurrent requests or a resent request must not produce two refunds.

A user holding the `refund:approve` authority can still violate the invariants above. Authorization events are useful when they accurately reflect the decision that was evaluated; they do not automatically add missing conditions into policies.

**Example scope:** Java 17, a Servlet application using Spring Security 6.5, and `AuthorizationManager`-based method security. This is the API baseline of the lesson, not a prescription for deployment versions. Code snippets belong in their respective Java files; examples explicitly marked "pseudocode" describe application contracts, not built-in Spring APIs. WebFlux, legacy voter mechanisms, and other versions must be cross-checked separately.

## 2. Distinguishing permission decisions from business outcomes

| Signal | What it confirms | What it does not confirm |
|---|---|---|
| Authentication event | An authentication step succeeded or failed | Whether the user may approve a specific request |
| `AuthorizationDeniedEvent` | An authorization decision was denied at the event emission point | That the entire request caused zero side effects across every layer |
| `AuthorizationGrantedEvent` | A decision at a checkpoint allowed execution | That all invariants were checked, or that the transaction committed |
| Domain event such as `RefundApproved` | Business code reached the point of emitting the event | That changes are durable if the transaction can still roll back |
| Outbox row committed with data | Data and event-emission intent were saved atomically in the same transaction | That the consumer processed it, or that the external payment system completed |

Therefore, distinguish at least three outcomes in your audit design:

```text
AUTHORIZATION_GRANTED     -> passed an authorization gate
BUSINESS_REJECTED         -> blocked by a business invariant or state rule
REFUND_APPROVAL_COMMITTED -> approval change was committed
```

If a policy checks only the authority, a self-approval blocked in the domain can emit `AUTHORIZATION_GRANTED` followed by `BUSINESS_REJECTED`. The two signals do not contradict each other: they describe two different checks. If you want self-approval to be a Spring Security denial, move that condition into the policy evaluated by `AuthorizationManager`; you still need to address consistency when data changes concurrently.

## 3. Where are events emitted from?

For request flows using `AuthorizationFilter`, the filter obtains the result from the manager, invokes the publisher, and only then proceeds or denies. The protected object passed into that filter's event is `HttpServletRequest`, even though the manager inside the request matcher configuration may work with a different context. Do not blindly cast every web event object to `RequestAuthorizationContext`. See [AuthorizationFilter 6.5.0 source](https://github.com/spring-projects/spring-security/blob/6.5.0/web/src/main/java/org/springframework/security/web/access/intercept/AuthorizationFilter.java).

For method security, the object type depends on the interception point:

| Checkpoint | Common object type in this lesson's flow | Meaning for business logic |
|---|---|---|
| Before method, e.g., `@PreAuthorize` | `MethodInvocation` | Checked before executing the method body |
| After method, e.g., `@PostAuthorize` | `MethodInvocationResult` | The body has already run; the context object holds both invocation and result |
| Custom publisher | Application-chosen type | Must have its own contract; never guess based on event names |

`MethodInvocationResult` is a context wrapper, not the returned domain object itself. Extract only necessary method metadata; do not serialize business return values into logs. Reference [MethodInvocationResult 6.5.0](https://github.com/spring-projects/spring-security/blob/6.5.0/core/src/main/java/org/springframework/security/authorization/method/MethodInvocationResult.java) and [after-method interceptor](https://github.com/spring-projects/spring-security/blob/6.5.0/core/src/main/java/org/springframework/security/authorization/method/AuthorizationManagerAfterMethodInterceptor.java).

The refund approval flow can be modeled as follows:

```mermaid
sequenceDiagram
    participant U as Caller
    participant P as Method security proxy
    participant L as Listener
    participant S as Business service
    participant D as Database
    U->>P: approve(refundId)
    P->>P: Evaluate policy
    alt Denied before method
        P->>L: AuthorizationDeniedEvent
        P-->>U: Deny per error-handling config
    else Granted
        opt Publisher configured to emit grants
            P->>L: AuthorizationGrantedEvent
        end
        P->>S: Execute approve
        S->>D: Transaction, check state, update, and write outbox
        alt Transaction succeeds
            D-->>S: Commit
            S-->>U: Result
        else Invariant or conflict violated
            D-->>S: Rollback
            S-->>U: Operation rejected or conflicted
        end
    end
```

The diagram assumes pre-method checks and standard denial handling. Do not use it to infer transaction advisor ordering across all applications. When `@PostAuthorize` is used, the method has already run before the post-method decision; external side effects outside the transaction such as calling a payment gateway are not automatically reversed. The [Method Security](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/method-security.html) documentation explains pre/post mechanisms and coordination with `@Transactional`.

## 4. Registering a publisher and basic listener

### 4.1. Explicit publisher configuration

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authorization.AuthorizationEventPublisher;
import org.springframework.security.authorization.SpringAuthorizationEventPublisher;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
public class AuthorizationObservationConfig {

    @Bean
    AuthorizationEventPublisher authorizationEventPublisher(
            ApplicationEventPublisher applicationEvents) {
        return new SpringAuthorizationEventPublisher(applicationEvents);
    }
}
```

`@EnableMethodSecurity` activates method checks; merely having the Spring Security dependency does not enable this feature. In standard 6.5 configuration, the publisher bean is wired into the pre/post authorize interceptors. Custom-built interceptors must be wired with an appropriate publisher, e.g., via `setAuthorizationEventPublisher`. Compare [method security configuration 6.5.0](https://github.com/spring-projects/spring-security/blob/6.5.0/config/src/main/java/org/springframework/security/config/annotation/method/configuration/PrePostMethodSecurityConfiguration.java).

In 6.5, `SpringAuthorizationEventPublisher` ignores `null` and granted results; it publishes an event when the result is a denial. Therefore, writing only a listener for `AuthorizationGrantedEvent` will not produce a stream recording successes. See [publisher source 6.5.0](https://github.com/spring-projects/spring-security/blob/6.5.0/core/src/main/java/org/springframework/security/authorization/SpringAuthorizationEventPublisher.java).

Standard 6.5 `authorizeHttpRequests` configuration uses the publisher bean if present and provides a default publisher when absent. This does not prove all custom paths are observed. When building custom filters or interceptors, inspect how the publisher is wired and test the actual path. Reference [AuthorizeHttpRequestsConfigurer 6.5.0](https://github.com/spring-projects/spring-security/blob/6.5.0/config/src/main/java/org/springframework/security/config/annotation/web/configurers/AuthorizeHttpRequestsConfigurer.java).

### 4.2. Listener recording minimal signals

The example below records only outcome, actor kind, and program-defined method metadata. It does not log usernames, tokens, arguments, bodies, or return values.

```java
import jakarta.servlet.http.HttpServletRequest;
import org.aopalliance.intercept.MethodInvocation;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.security.authentication.AuthenticationCredentialsNotFoundException;
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.authorization.event.AuthorizationDeniedEvent;
import org.springframework.security.authorization.event.AuthorizationEvent;
import org.springframework.security.authorization.event.AuthorizationGrantedEvent;
import org.springframework.security.authorization.method.MethodInvocationResult;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component
public class AuthorizationObservationListener {

    private static final Logger log =
            LoggerFactory.getLogger(AuthorizationObservationListener.class);

    private final AuthenticationTrustResolver trust =
            new AuthenticationTrustResolverImpl();

    @EventListener
    public void onDenied(AuthorizationDeniedEvent<?> event) {
        observe(event, "DENIED");
    }

    @EventListener
    public void onGranted(AuthorizationGrantedEvent<?> event) {
        observe(event, "GRANTED");
    }

    private void observe(AuthorizationEvent event, String outcome) {
        log.info("authorization outcome={} actorKind={} boundary={}",
                outcome, actorKind(event), boundary(event.getObject()));
    }

    private String actorKind(AuthorizationEvent event) {
        try {
            Authentication authentication = event.getAuthentication().get();
            if (authentication == null || trust.isAnonymous(authentication)) {
                return "ANONYMOUS";
            }
            return authentication.isAuthenticated()
                    ? "AUTHENTICATED" : "UNAUTHENTICATED";
        } catch (AuthenticationCredentialsNotFoundException ex) {
            return "UNAVAILABLE";
        }
    }

    private String boundary(Object object) {
        if (object instanceof MethodInvocation invocation) {
            return "METHOD_BEFORE:" + methodName(invocation);
        }
        if (object instanceof MethodInvocationResult invocationResult) {
            return "METHOD_AFTER:"
                    + methodName(invocationResult.getMethodInvocation());
        }
        if (object instanceof HttpServletRequest) {
            return "HTTP_REQUEST";
        }
        return "OTHER";
    }

    private String methodName(MethodInvocation invocation) {
        return invocation.getMethod().getDeclaringClass().getName()
                + "#" + invocation.getMethod().getName();
    }
}
```

`getAuthentication()` returns a `Supplier<Authentication>`, so the example resolves the supplier immediately inside the synchronous listener. The event API also exposes `getAuthorizationResult()` to retrieve the result if needed; you do not need to cast every result to `AuthorizationDecision`. Reference [AuthorizationEvent 6.5.0](https://github.com/spring-projects/spring-security/blob/6.5.0/core/src/main/java/org/springframework/security/authorization/event/AuthorizationEvent.java).

`actorKind=AUTHENTICATED` speaks only to authentication state, not whether the user has permission on the object. Checking only `isAuthenticated()` is also insufficient to distinguish anonymous tokens; the example uses `AuthenticationTrustResolver`, as explained in [Anonymous Authentication](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/anonymous.html). This log is a starting point for observability, not yet sufficient for object-level auditing or investigating a specific account.

## 5. Emit grant events only for operations requiring tracking

Emitting grants for every request easily drowns sensitive signals in routine traffic. One option is emitting grants for methods marked for auditing, such as refund approvals or quota changes; denials still delegate to the default publisher. This is a design choice of the example, not a standard Spring Security annotation.

Define the marker in `AuditAuthorization.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface AuditAuthorization {
}
```

Publisher for Spring Security 6.5:

```java
import java.lang.reflect.Method;
import java.util.function.Supplier;
import org.aopalliance.intercept.MethodInvocation;
import org.springframework.aop.support.AopUtils;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.core.annotation.AnnotatedElementUtils;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.authorization.AuthorizationEventPublisher;
import org.springframework.security.authorization.AuthorizationResult;
import org.springframework.security.authorization.SpringAuthorizationEventPublisher;
import org.springframework.security.authorization.event.AuthorizationGrantedEvent;
import org.springframework.security.core.Authentication;

public final class SelectiveAuthorizationEventPublisher
        implements AuthorizationEventPublisher {

    private final ApplicationEventPublisher events;
    private final AuthorizationEventPublisher deniedEvents;

    public SelectiveAuthorizationEventPublisher(ApplicationEventPublisher events) {
        this.events = events;
        this.deniedEvents = new SpringAuthorizationEventPublisher(events);
    }

    // Bridge still required to implement the 6.5 branch interface.
    @Override
    @SuppressWarnings("deprecation")
    public <T> void publishAuthorizationEvent(
            Supplier<Authentication> authentication,
            T object, AuthorizationDecision decision) {
        publishAuthorizationEvent(authentication, object,
                (AuthorizationResult) decision);
    }

    @Override
    public <T> void publishAuthorizationEvent(
            Supplier<Authentication> authentication,
            T object, AuthorizationResult result) {
        if (result == null) {
            return;
        }
        if (!result.isGranted()) {
            deniedEvents.publishAuthorizationEvent(authentication, object, result);
            return;
        }
        if (isAuditedBeforeMethod(object)) {
            events.publishEvent(new AuthorizationGrantedEvent<>(
                    authentication, object, result));
        }
    }

    private boolean isAuditedBeforeMethod(Object object) {
        if (!(object instanceof MethodInvocation invocation)
                || invocation.getThis() == null) {
            return false;
        }
        Class<?> targetClass = AopUtils.getTargetClass(invocation.getThis());
        Method method = AopUtils.getMostSpecificMethod(
                invocation.getMethod(), targetClass);
        return AnnotatedElementUtils.hasAnnotation(method, AuditAuthorization.class)
                || AnnotatedElementUtils.hasAnnotation(
                        invocation.getMethod(), AuditAuthorization.class);
    }
}
```

Replace the body of the `authorizationEventPublisher` bean in Section 4 with:

```java
return new SelectiveAuthorizationEventPublisher(applicationEvents);
```

Maintain a single explicitly chosen publisher bean; do not keep both sample beans simultaneously and expect Spring to guess. The custom publisher above is also not annotated with `@Component`, because it is instantiated via `@Bean`.

Two compatibility details must be understood:

- The 6.5 interface still contains the deprecated abstract method taking `AuthorizationDecision` and an overload taking `AuthorizationResult`. Therefore, the example implements both and delegates to the newer overload. Do not copy the bridge method verbatim onto a newer branch where the interface has changed. See [AuthorizationEventPublisher 6.5.0](https://github.com/spring-projects/spring-security/blob/6.5.0/core/src/main/java/org/springframework/security/authorization/AuthorizationEventPublisher.java).
- Grant events are produced from an authorization result, not because a service returned HTTP 200. The constructor accepting `AuthorizationResult` exists in the API baseline in use. See [AuthorizationGrantedEvent 6.5.0](https://github.com/spring-projects/spring-security/blob/6.5.0/core/src/main/java/org/springframework/security/authorization/event/AuthorizationGrantedEvent.java).

The marker only selects observability; it does not grant permissions. The example filter selects only pre-method grants with the marker, skipping HTTP grants and post-method grants. If other checkpoints need auditing, design and test explicit selection rules. For methods with multiple protective checks, a single marker also does not guarantee only one decision or one event occurs.

A `null` result is treated as having no result to emit an event here. Do not turn it into a synthetic `GRANTED` event. Whether a manager is allowed to abstain from making a decision must be defined at the authorization layer, not delegated to listeners.

## 6. Place invariants where business updates occur

A service boundary may declare:

```java
@AuditAuthorization
@PreAuthorize("hasAuthority('refund:approve')")
@Transactional
public void approve(UUID refundId) {
    // Load data, check object permissions, and update within the transaction.
}
```

This is a declaration snippet, not a complete service. The corresponding imports are `PreAuthorize` from Spring Security, `Transactional` from Spring Transaction, and `UUID` from Java. Authority is the entry check; the body must still handle object permissions, state, money, and concurrent updates.

**Pseudocode** example for the body, where all business APIs are application-defined:

```text
actor = trustedIdentity.currentActor()

within transaction:
    refund = refunds.loadForUpdate(actor.tenantId, refundId)
    payment = payments.loadForUpdate(refund.paymentId)

    require objectPolicy.canApprove(actor, refund)
    require refund.createdBy != actor.id
    require refund.state == PENDING_APPROVAL
    require refund.amount > 0
    require refund.currency == payment.currency
    require payment.approvedAndReservedRefunds + refund.amount <= payment.paidAmount

    reserve refund.amount against payment
    transition refund from PENDING_APPROVAL to APPROVED
    insert audit/outbox event REFUND_APPROVAL_COMMITTED

commit transaction
```

`tenantId` used to scope the query must come from the verified and checked identity context, never verbatim from client input. "Load with lock" is one illustrative approach; conditional updates, optimistic locking, or equivalent mechanisms can be used if proven to preserve the same invariants.

In particular, locking only the refund request row may not be enough: two different requests refunding against the same original payment still contend over the remaining balance. You must protect the shared resource holding the limit or totals, using consistent lock ordering to reduce deadlocks. These guarantees belong to the storage and transaction model, and do not appear merely by having a listener.

If object permissions are checked in `@PreAuthorize` and data changes before writing, a time-of-check-to-time-of-use gap can appear. Re-verify critical conditions inside the atomic operation or design the policy to participate appropriately in the transaction. A listener cannot fix that gap by re-checking after receiving a grant.

### 6.1. Not every block emits an event automatically

A `DomainRuleViolation` in the method body does not automatically become an `AuthorizationDeniedEvent`. An `AccessDeniedException` thrown manually by application code does not automatically prove the publisher was invoked either. A manager throwing an exception instead of returning a result can take a different handling branch, so test the exact mechanism in use. In the 6.5 pre-method flow, invoking the publisher happens after receiving the result from the manager; see [AuthorizationManagerBeforeMethodInterceptor](https://github.com/spring-projects/spring-security/blob/6.5.0/core/src/main/java/org/springframework/security/authorization/method/AuthorizationManagerBeforeMethodInterceptor.java).

For custom domain checks, the application can emit dedicated signals such as `RefundApprovalRejected` with `reasonCode=SELF_APPROVAL_FORBIDDEN` or `INVALID_STATE`. Reason codes must be determined right at the check site from an allowed catalog. Do not guess reasons from exception messages, nor label something "cross-tenant" merely because you see status 403.

When returning errors externally, avoid disclosing that a resource exists in another tenant or revealing which step would bypass the workflow. Detailed reason codes can go to an access-controlled internal audit channel.

### 6.2. Idempotency must be enforced before side effects

Suppose a client retries the same approval command after a connection drop. A listener recording two events does not mean two refunds were issued; conversely, seeing only one event does not prove duplicate processing did not occur.

Command idempotency design requires an explicit scope such as `(tenantId, operation, idempotencyKey)`, a unique constraint in the data store, a payload fingerprint to detect same-key/different-content attempts, and a stored result returnable on retry. Access permissions must still be checked when reading stored results; a key must not become a way to read someone else's results. Locking by key also does not replace state and limit checks when the client changes the key.

An audit `eventId` serves to prevent reprocessing the same event. It is distinct from the business command's idempotency key. Consumers should deduplicate by a durable event identifier and design side effects to be safely retryable.

## 7. Snapshot data before asynchronous processing

Normal Spring application events are processed synchronously on the publishing thread. If dispatching to an executor or `@Async`, do not assume the transaction context and thread-local values remain present. Context propagation must be configured explicitly if genuinely needed. See [Spring's application event mechanism](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html).

Authorization events may hold suppliers referencing the authentication context, request, or method invocation. Do not enqueue that raw object for another worker to read after the request has finished. Instead, have the synchronous listener extract a minimal immutable snapshot, then pass the snapshot to the audit pipeline.

An application-defined DTO contract might be:

```java
import java.time.Instant;
import java.util.UUID;

public record AuthorizationAuditSnapshot(
        UUID eventId,
        Instant observedAt,
        String actorRef,
        String tenantRef,
        String operation,
        String boundary,
        String resourceRef,
        String outcome,
        String reasonCode,
        String correlationId) {
}
```

Fields lacking evidence must be represented as unknown per contract, never filled with client-asserted data. For example, an HTTP listener running before MVC may not yet have the route template set by handler mapping. Do not substitute a missing route template with the full URI or query string; record an endpoint label from a controlled matcher catalog or leave it as `UNKNOWN`.

| Field | Sources and limits to enforce |
|---|---|
| `actorRef` | Stable identifier from the verified principal; use an alias or HMAC when masking identity; avoid plain hashes of easily guessed emails |
| `tenantRef` | Server-verified and accepted tenant; do not trust arbitrary headers |
| `operation`, `boundary` | Program-defined codes, e.g., `REFUND_APPROVE`, `METHOD_BEFORE`; avoid free-form strings |
| `resourceRef` | Normalized ID if available; distinguish requested ID from ownership-verified resource |
| `outcome`, `reasonCode` | Actual decision and explicit policy-provided reason; may know only `AUTHORIZATION_DENIED` |
| `correlationId` | Server-generated or format/length-validated; used to correlate signals, never grants permissions |
| `eventId`, `observedAt` | Generated at snapshot time; forwarding retries must preserve the same snapshot's identity |

Do not log `Authentication.toString()`, credentials, access tokens, session cookies, full authority lists, request bodies, full method arguments, or return values. Include only data required for investigation, enforce length limits, and use structured log encoders to prevent control characters from corrupting records. Usernames or failure reasons can contain untrusted data even when surfaced inside a framework object.

An immutable DTO does not imply the data inside is trusted or durably stored. In-memory queues still lose data when the process stops; determine retention needs, read permissions, retention periods, and signal-loss detection.

## 8. Transactions determine audit meaning and durability

### 8.1. Denials must be observed even without a commit

If a listener writes audit records in the same transaction that rolls back, the record can be lost along with the rejected operation. If using `@TransactionalEventListener(AFTER_COMMIT)` to catch denials, events may be missed because there is no transaction or because the transaction does not commit.

Per [Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html), transaction-bound listeners default to `AFTER_COMMIT`; when no transaction exists, they do not run unless `fallbackExecution` is enabled. Enabling fallback also does not make a rolled-back transaction count as committed, so it is not a general fix for denial auditing.

Depending on required guarantees, the application can choose an independent audit channel, an external log collector, or writing in a separate transaction. If using `REQUIRES_NEW`, place the write on a separate bean so the call goes through a proxy, does not depend on uncommitted rows from the outer transaction, and avoids self-lock waits. Separate transactions consume extra connections and still require a policy for audit-store failures.

Do not insert a critical audit row and treat it as durable simply because `save` returned. Know which transaction commits it, who is responsible for retries, and what happens if the process stops.

### 8.2. Business successes should bind to commit

To record approvals that are genuinely persisted, write the audit or outbox entry in the same transaction that updates state. After commit, a worker reads the outbox and forwards it. A process crash between commit and dispatch still leaves the event-publishing intent persisted.

`@TransactionalEventListener(AFTER_COMMIT)` is useful for post-commit steps, but in-memory Spring application events themselves are not durable queues. If the process dies before the listener finishes, notifications can be lost. An outbox or equivalent durable store is required when losing notifications is unacceptable.

If a post-commit listener wants to write additional data, do not assume a normal repository operation will commit into the old transaction. The [TransactionalEventListener](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html) Javadoc notes that transaction resources may remain accessible after completion, yet new changes are not committed into the finished transaction. When separate writes are needed, use a new transaction boundary appropriately or move the write into the business transaction before commit.

With an outbox, consumers can still receive the same event multiple times. Mark sent only after completing the step per the chosen protocol and design idempotent consumers. For refunds to a payment system, "approval committed" and "money refunded" are two distinct states that must be tracked separately.

## 9. Listeners must not become bottlenecks or permission gates

Under the default synchronous configuration, slow listeners slow down requests. If a listener throws an unhandled error, that error can propagate back to the publisher and stop the flow from continuing. This is a behavior of the event mechanism, not how to design an authorization policy. See [SimpleApplicationEventMulticaster](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/context/event/SimpleApplicationEventMulticaster.html).

Operational design must answer specifically:

- **Time bounds:** listeners must not make slow calls to a SIEM or run aggregate queries on the request path; snapshots must be small and bounded.
- **Buffer bounds:** if using a queue, define capacity, overflow policy, worker count, and tested load limits. Never use unbounded buffers.
- **Observability failures:** for telemetry where partial loss is acceptable, isolate observation channel errors per the chosen contract and increment an event-loss metric. Never wrap the entire business flow in a `catch` and proceed as succeeded.
- **Mandatory audits:** if policy requires that sensitive actions cannot proceed without an audit, enforce that constraint explicitly inside the service/transaction before side effects. Do not rely on an incidental error inside a listener to halt business logic.
- **Log-flooding attacks:** aggregate and rate-limit routine signals per actor, tenant, and operation; retain high-risk trails per audit requirements. If sampling, record the rate explicitly so counts are not misread as exact totals.

Monitor metrics such as listener latency, queue depth, dropped record count, oldest outbox record age, and forwarding failures. Metric labels should have bounded cardinality such as operation, outcome, and boundary. Do not use `userId`, `resourceId`, raw URIs, or correlation IDs as metric labels.

One request can produce multiple decisions across filters and services, or across dispatches. An authorization grant can also be rejected by a subsequent check. Therefore, never compute business approval success rates by counting all grant events. Use committed business events for that metric; use authorization events to measure decisions at each boundary.

## 10. Testing protection paths and event semantics

Tests must prove both things: the action is blocked properly and the signal reflects the exact point where it was blocked. A test calling `listener.onDenied(...)` directly proves extraction/logging logic, but does not prove filters, proxies, or the publisher are wired.

### 10.1. Minimal method security integration test example

The example below uses JUnit 5, `spring-test`, `spring-security-test`, and dependencies matching the lesson's API baseline. It builds a small context with one protected method, the default publisher, and the application event recorder. It can be placed in an application test file during implementation; this lesson provides illustrative code only.

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.authorization.AuthorizationEventPublisher;
import org.springframework.security.authorization.SpringAuthorizationEventPublisher;
import org.springframework.security.authorization.event.AuthorizationDeniedEvent;
import org.springframework.security.authorization.event.AuthorizationGrantedEvent;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;
import org.springframework.test.context.junit.jupiter.SpringExtension;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = AuthorizationEventsTest.Config.class)
@RecordApplicationEvents
class AuthorizationEventsTest {

    @Autowired
    ApprovalBoundary boundary;

    @Autowired
    ApplicationEvents events;

    @BeforeEach
    void reset() {
        boundary.reset();
    }

    @Test
    @WithMockUser(authorities = "refund:read")
    void deniedCallDoesNotExecuteMethodAndEmitsDenial() {
        assertThrows(AccessDeniedException.class, () -> boundary.approve());
        assertEquals(0, boundary.executions());
        assertEquals(1L, events.stream(AuthorizationDeniedEvent.class).count());
    }

    @Test
    @WithMockUser(authorities = "refund:approve")
    void allowedCallRunsButDefaultPublisherDoesNotEmitGrant() {
        boundary.approve();
        assertEquals(1, boundary.executions());
        assertEquals(0L, events.stream(AuthorizationDeniedEvent.class).count());
        assertEquals(0L, events.stream(AuthorizationGrantedEvent.class).count());
    }

    @Configuration(proxyBeanMethods = false)
    @EnableMethodSecurity
    static class Config {

        @Bean
        ApprovalBoundary approvalBoundary() {
            return new ApprovalBoundary();
        }

        @Bean
        AuthorizationEventPublisher publisher(ApplicationEventPublisher events) {
            return new SpringAuthorizationEventPublisher(events);
        }
    }

    public static class ApprovalBoundary {

        private final AtomicInteger executions = new AtomicInteger();

        @PreAuthorize("hasAuthority('refund:approve')")
        public void approve() {
            executions.incrementAndGet();
        }

        public int executions() {
            return executions.get();
        }

        public void reset() {
            executions.set(0);
        }
    }
}
```

The test above has only one checkpoint, so asserting exactly one denial is meaningful here. Do not copy that assertion verbatim to a full HTTP request with multiple protection layers. The counter only helps prove the body did not run; in real business tests also inspect data, outbox entries, and calls to external systems.

`@WithMockUser` creates a test identity; it does not automatically simulate an application principal carrying a tenant. For object-level permissions, use a suitable test principal or custom `@WithSecurityContext`. Reference [Testing Method Security 6.5](https://docs.spring.io/spring-security/reference/6.5/servlet/test/method.html).

### 10.2. Scenario matrix for the refund domain

| Scenario | Guarantees to verify | Signals to cross-check |
|---|---|---|
| Missing `refund:approve` | Method does not run; no data written or payment called | Denial at the method boundary in the example configuration |
| Authority present but accessing another tenant | Does not read or modify without permission; no resource info leaked | Policy denial or dedicated rejection event at the check site |
| Creator self-approving | Does not transition state | Accurate internal reason code, never inferred from HTTP status |
| Calling approve before submit step | State machine rejects transition | `BUSINESS_REJECTED` even if an authority grant occurred |
| Two requests approving the same refund | At most one state transition takes effect | Matching commit outcome, conflict, and outbox count |
| Two refunds jointly exceeding one payment's limit | Total approved/reserved never exceeds refundable amount | Verified under concurrent load against a real database |
| Retry with same idempotency key | No second side effect created; result returned per contract | Distinguish repeated request from redelivered event |
| Same key with different payload | Rejected per idempotency contract | Conflict reason contains no sensitive payload |
| Granted then transaction rolls back | Business data and success outbox do not exist | Grant may exist; no committed-success conclusion |
| Audit sink fails or queue full | Matches chosen telemetry/mandatory-audit policy | Error metric or loss signal emitted; denial still enforced |
| Request finishes before audit worker runs | Snapshot remains complete and accurate; no request/supplier retained | No actor confusion from reading another thread's context |
| One request passing multiple checkpoints | Grants are not counted as business successes | Distinguish boundary, operation, and correlation ID |

When testing HTTP, send requests sufficient to reach the checkpoint under test. For instance, a POST blocked early by CSRF does not prove the method policy worked. Verify cookies, authentication mechanisms, and CSRF under the real configuration; observe which layer actually rejected before concluding an authorization event is missing.

Transaction tests must genuinely commit or roll back per scenario. A test always rolled back by the framework afterward cannot confirm `AFTER_COMMIT` listeners or outbox workers operated. For async audit pipelines, wait using bounded condition polling with timeouts and verify processed records; never use fixed sleeps as proof.

## 11. Diagnosing missing expected events

| Symptom | What to verify first |
|---|---|
| No grant yet operation is allowed | Is the default denial-only publisher active? Do grant selection conditions match? |
| Annotation present yet no method check observed | Is method security enabled? Is the object Spring-managed and called through a proxy? |
| Controller returns 403 yet no method event | Did the request reach the method, or was it blocked earlier by filters, CSRF, or another mechanism? |
| Denial received at only one layer | Did an earlier layer stop the flow? It does not mean a later layer lost events if it never executed |
| Test using `new Service()` always succeeds | Bypassing Spring proxy; test does not prove method security |
| Event appeared then vanished after rollback | Did the audit write use the rolled-back transaction? Was `AFTER_COMMIT` misused? |
| Null or wrong actor in background execution | Was a supplier/request retained instead of a snapshot? Is `SecurityContextHolder` being read on another thread? |
| Too many records for one request | Are multiple checkpoints, multiple dispatches, or multiple listeners writing? |
| Service throws error yet no denial event | Does that error branch actually invoke the publisher, or is it a separate domain check? |

In standard proxy mode, internal calls like `this.approve(...)` do not go through the proxy again, so advice on the called method can be skipped. A controllable structure is moving the protected business boundary onto a separate bean invoked through a proxy and testing that call path. See [Spring AOP Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html).

Do not fix missing events by manually publishing events in every controller and treating protection as complete. Manual events may reflect only what the controller chose to log, while internal operations, background jobs, or other call paths remain unprotected. First verify where policies execute and the paths reaching them.

## 12. Using events to detect abuse in context

A single denial can be a user mistake or a stale UI. Investigative value increases when correlating signals across time windows and verified context, such as:

- One actor attempting to approve many different `resourceRef` values and repeatedly failing object-level checks.
- One tenant showing many invalid state transitions after passing authority checks.
- A burst of grants on sensitive operations accompanied by unusual rollbacks or idempotency conflicts.
- Rising request volume paired with falling audit records and rising event-loss metrics, indicating possible log flooding or operational failure.

These rules are detection design suggestions, not Spring Security default thresholds. Choose thresholds based on system traffic and legitimate behavior, preserve necessary evidence, and evaluate false-positive rates. Never lock an account automatically solely from one denial event or unverified input fields.

If risk-analysis results must affect subsequent commands, update risk state through a trusted mechanism and let policies check that state on the next decision. A listener observing after a decision must not be treated as having revoked permission for the currently executing operation.

A complete design keeps three responsibilities clear: **policies decide permissions**, **services and the database protect invariants on update**, and **listeners record evidence matching each decision's true meaning**. When confirming success, track commits and business state; when detecting abuse attempts, preserve denial trails even outside transactions or after rollbacks.
