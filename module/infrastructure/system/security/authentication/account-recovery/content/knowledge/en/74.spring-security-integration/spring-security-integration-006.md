# Authentication Event Listeners in Account Recovery Flows

## 1. What Do Listeners Help Observe in Account Recovery?

An account recovery system needs to know not only that a password just changed, but also the authentication activity occurring before and after that change. Examples include repeated failed logins leading to a recovery request, a recovery code being tried repeatedly, a user signing in with a new passkey, or an old session attempting to return after the account was secured.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, authentication event listeners provide an integration point to collect these signals from Spring Security. They can support observability, auditing, abuse detection, and correlating login activity with a recovery transaction. However, listeners must interpret event semantics accurately: authentication success, recovery completion, and new session issuance are distinct milestones.

If a listener receives an authentication success event and automatically marks recovery complete, it can bypass credential replacement or MFA steps. If a listener synchronously sends email via a slow provider, normal logins can stall with it. If a listener logs the entire authentication object verbatim, passwords or recovery proofs can leak.

This lesson structures listener usage around three boundaries:

- Authentication mechanism events describe the authentication outcome that mechanism just processed.
- Recovery domain events describe a concrete state change in the account recovery workflow.
- A durable event storage and delivery mechanism determines whether critical side effects execute after failures or restarts.

Examples use Spring Security 6.5 APIs and the Servlet model. Types carrying recovery, observation, and outbox prefixes or semantics in this lesson are application-designed components, not recovery features built into Spring.

## 2. Distinguish Events, Handlers, and Authorization Checks

### 2.1. Authentication Events Are Outcome Signals

Spring Security provides `AuthenticationEventPublisher` and the `DefaultAuthenticationEventPublisher` implementation to translate authentication outcomes into application events. Listeners can receive `AuthenticationSuccessEvent` or subclasses of `AbstractAuthenticationFailureEvent` via `@EventListener`. This mechanism is independent of writing Servlet responses. See [Authentication Events](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/events.html).

Events do not inherently mean "full business privileges granted." If the application uses an authentication mechanism for an intermediate step, success of that step means only what that mechanism's contract states. A successful password check does not prove the user completed MFA required by the product.

### 2.2. Success Handlers and Failure Handlers Serve the HTTP Flow

`AuthenticationSuccessHandler` and `AuthenticationFailureHandler` sit inside web authentication processing. They receive request and response to decide redirects, status codes, or bodies. Listeners are appropriate when observing an outcome without coupling observation logic directly to HTTP response writing.

In flows with authentication filters built on `AbstractAuthenticationProcessingFilter`, the filter also performs its own steps such as session strategy and publishing interactive success events. Therefore, do not treat manager listener ordering as proof that every step inside the filter has finished. See [AbstractAuthenticationProcessingFilter API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/authentication/AbstractAuthenticationProcessingFilter.html).

### 2.3. Mandatory Policies Must Live on the Decision Path

Checks such as unexpired tokens, unused recovery codes, non-suspended accounts, matching tenants, and sufficient MFA assurance must run before granting privileges or committing corresponding changes.

An asynchronous observation listener is not the place to decide whether the current request may proceed. If the system only increments counters inside a post-authentication listener, concurrent requests can bypass limits before the listener runs.

| Integration Point | Appropriate Responsibility | What Must Not Be Inferred From This Point Alone |
|---|---|---|
| Authentication provider or verification service | Validate proof and return scoped outcome | Business credentials were modified |
| Authentication event listener | Collect signals, normalize observations, trigger appropriate handling | Session was definitely saved or recovery definitely committed |
| Success/failure handler | HTTP outcome of a web authentication mechanism | External side effects were successfully delivered |
| Recovery application service | Transition recovery state and preserve invariants | Email reached the recipient |
| Transactional outbox and consumer | Persist delivery intent, retry, prevent duplicate processing | Old access is already blocked if no enforcement check exists |

## 3. Where Are Events Published and When?

### 3.1. Flow Through the AuthenticationManager Actually in Use

`ProviderManager` delegates to providers and publishes events via its configured `AuthenticationEventPublisher`. When instantiating a manager manually, attach the publisher if you expect events; a manually constructed manager does not automatically pick up every publisher bean in the application context. Parent/child manager hierarchies can also cause duplicate publishing when both publish. See [ProviderManager API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/authentication/ProviderManager.html).

This explains a common integration bug: both listener and publisher beans exist, yet login produces no observations. The login endpoint may be calling a different manager from the configured one. A recovery service might also verify proofs directly without invoking `AuthenticationManager`, bypassing authentication event publication altogether.

### 3.2. Manager Success Precedes Other Milestones

In a standard web flow, the sequence looks like the following. The diagram shows one common integration path; custom mechanisms must verify their actual ordering.

```mermaid
sequenceDiagram
    participant F as Web authentication mechanism
    participant M as AuthenticationManager
    participant P as AuthenticationProvider
    participant E as Publisher and listeners
    participant S as Session and context handling
    F->>M: authenticate(authenticationRequest)
    M->>P: Verify proof
    P-->>M: Authentication result
    M->>E: AuthenticationSuccessEvent
    E-->>M: Synchronous listener execution finishes
    M-->>F: Authenticated Authentication
    F->>S: Apply session policy, establish context
    F-->>F: Handle HTTP response per configured mechanism
```

Because events can be processed before the calling mechanism finishes establishing the session, listeners must not log messages like "session issued and saved successfully" solely from `AuthenticationSuccessEvent`.

A branch can also still be rejected after credential verification succeeds, such as by session-concurrency limits or application continuation conditions. Name observations strictly after what is proven: `AUTHENTICATION_ACCEPTED` differs from `SESSION_ESTABLISHED`.

### 3.3. Interactive Success Is a Separate Event Type

`InteractiveAuthenticationSuccessEvent` does not extend `AuthenticationSuccessEvent`. Both belong to the authentication event family, yet they represent different emission points. A listener for `AuthenticationSuccessEvent` does not automatically receive interactive events via inheritance. See [InteractiveAuthenticationSuccessEvent API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/authentication/event/InteractiveAuthenticationSuccessEvent.html).

Registering listeners for both and incrementing the same "successful login" counter can double-count one interaction. Listening only to interactive events can miss mechanisms that do not emit that type. Define the metric first, then identify the matching emission point for each login mechanism.

## 4. Declaring the Publisher and Checking Wiring

### 4.1. Baseline Publisher

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationEventPublisher;
import org.springframework.security.authentication.DefaultAuthenticationEventPublisher;

@Configuration
class AuthenticationObservationConfiguration {

    @Bean
    AuthenticationEventPublisher authenticationEventPublisher(
            ApplicationEventPublisher applicationEvents) {
        return new DefaultAuthenticationEventPublisher(applicationEvents);
    }
}
```

This snippet describes the required component when the application does not already configure an equivalent. Before adding the bean in a Spring Boot or pre-configured security setup, inspect the effective configuration to avoid creating duplicate publishers or accidentally replacing an active component.

### 4.2. Manually Constructed Managers

If the application explicitly constructs a `ProviderManager`, wiring must be explicit:

```java
import java.util.List;
import org.springframework.security.authentication.AuthenticationEventPublisher;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.authentication.ProviderManager;

ProviderManager createManager(
        List<AuthenticationProvider> explicitlySelectedProviders,
        AuthenticationEventPublisher eventPublisher) {

    ProviderManager manager =
            new ProviderManager(explicitlySelectedProviders);
    manager.setAuthenticationEventPublisher(eventPublisher);
    return manager;
}
```

The provider list in the example is explicitly selected and ordered by the application, not a request to gather every provider bean automatically. This manager takes effect only if the authentication mechanism actually calls it. Declaring another manager bean does not guarantee custom filters or legacy login endpoints switch to using it.

In applications with multiple chains or login methods, inventory password, passkey, MFA, bearer token, and recovery proof separately. Each path may use different mechanisms and event emission points. Never assume one configuration covers every path simply because they share one process.

## 5. Mapping Failure Events and Custom Exceptions

### 5.1. Exception Classes Affect Which Event Is Emitted

The default publisher maps exceptions such as `BadCredentialsException` to `AuthenticationFailureBadCredentialsEvent`, `LockedException` to `AuthenticationFailureLockedEvent`, and `CredentialsExpiredException` to `AuthenticationFailureCredentialsExpiredEvent`. In the default setup, `UsernameNotFoundException` also maps to the bad-credentials event.

Note that mapping matches exact exception classes and does not automatically cover subclasses. A new application-defined exception may not emit the failure event you expect. Add explicit mappings or set a concrete fallback event. See [DefaultAuthenticationEventPublisher API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/authentication/DefaultAuthenticationEventPublisher.html).

A recovery system might define a custom exception when a provider rejects a recovery proof. Mapping makes sense only if that provider actually treats the proof as an authentication input through the manager. Do not convert every domain error in the recovery service into an `AuthenticationException` solely to reuse authentication listeners.

### 5.2. Defining Concrete Events

Each public class below belongs in its own Java file when implemented in an application. Exception messages are kept static, never interpolating proofs or client-submitted identifiers.

```java
import org.springframework.security.core.AuthenticationException;

public final class RecoveryProofAuthenticationException
        extends AuthenticationException {

    public RecoveryProofAuthenticationException() {
        super("Recovery proof was rejected");
    }
}
```

```java
import org.springframework.security.authentication.event.AbstractAuthenticationFailureEvent;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

public final class RecoveryProofRejectedEvent
        extends AbstractAuthenticationFailureEvent {

    public RecoveryProofRejectedEvent(
            Authentication authentication,
            AuthenticationException exception) {
        super(authentication, exception);
    }
}
```

The fallback event must also be an instantiable concrete class:

```java
import org.springframework.security.authentication.event.AbstractAuthenticationFailureEvent;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

public final class UnmappedAuthenticationFailureEvent
        extends AbstractAuthenticationFailureEvent {

    public UnmappedAuthenticationFailureEvent(
            Authentication authentication,
            AuthenticationException exception) {
        super(authentication, exception);
    }
}
```

Do not use `AbstractAuthenticationFailureEvent` itself as the target class to instantiate. It is abstract. Custom events require a public constructor accepting `(Authentication, AuthenticationException)` so the publisher can instantiate them per the mapping contract. See [AbstractAuthenticationFailureEvent API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/authentication/event/AbstractAuthenticationFailureEvent.html).

### 5.3. Configuring Mappings and Fallback

This replaces the baseline publisher bean from section 4, rather than adding a second publisher alongside it:

```java
@Bean
AuthenticationEventPublisher authenticationEventPublisher(
        ApplicationEventPublisher applicationEvents) {

    DefaultAuthenticationEventPublisher publisher =
            new DefaultAuthenticationEventPublisher(applicationEvents);

    publisher.setAdditionalExceptionMappings(Map.of(
            RecoveryProofAuthenticationException.class,
            RecoveryProofRejectedEvent.class));

    publisher.setDefaultAuthenticationFailureEvent(
            UnmappedAuthenticationFailureEvent.class);

    return publisher;
}
```

The fallback provides visibility into unclassified exceptions; it does not turn every unknown error into a user input mistake. A credential-store connection outage and an invalid recovery code have different operational meanings. Never feed both into the same account-lockout counter without an explicit classification policy.

## 6. Listeners Should Forward Only Essential Data to a Safe Snapshot

### 6.1. Never Forward the Raw Authentication Object to Other Systems

An authentication event carries an `Authentication` object. For failure events, this may be unauthenticated input containing a client-claimed principal and uncleared credentials. For success events, the principal, details, or a custom authentication implementation may still contain data unsuitable for serialization.

Therefore, never log `event`, `event.getAuthentication()`, or `event.getSource()` directly, and never push them verbatim onto queues. Just because a class implements serialization does not mean all data inside is safe to store or transmit.

An adapter should extract allowlisted fields, classify outcomes with fixed codes, and build a new object free of secrets. This is also the boundary separating observational data from privilege-granting data.

### 6.2. A Minimal Observation Schema

```java
import java.time.Instant;
import java.util.UUID;

enum AuthenticationObservationType {
    ACCEPTED,
    REJECTED
}

enum AuthenticationFailureReason {
    NONE,
    BAD_CREDENTIALS,
    LOCKED,
    CREDENTIALS_EXPIRED,
    RECOVERY_PROOF_REJECTED,
    OTHER
}

record VerifiedSubject(UUID accountId, UUID tenantId) {
}

record AuthenticationObservation(
        UUID observationId,
        Instant observedAt,
        AuthenticationObservationType type,
        VerifiedSubject subject,
        AuthenticationFailureReason reason) {
}
```

`VerifiedSubject` is constructed only from principals to which a trusted provider has attached internal identifiers. On the failure path, the example leaves subject null instead of treating a client-entered username as a verified account. If analysis by attempted identifier is needed, use a dedicated field labeled "claimed" with matching data-protection controls.

The snapshot's `observationId` identifies one observation creation. It is not a deduplication key for a login attempt: if two emission points produce two snapshots, each gets a new ID. To correlate by attempt, assign and propagate a trusted attempt ID at the appropriate authentication boundary.

### 6.3. Sample Listener

The interfaces below are application contracts. `ObservationBuffer.offer` is a time-bounded operation performing no synchronous network I/O and returning `false` when full. It serves loss-tolerant observation signals; mandatory audit records must travel through a separate durable path.

```java
interface VerifiedAccountPrincipal {
    UUID accountId();
    UUID tenantId();
}

interface ObservationBuffer {
    boolean offer(AuthenticationObservation observation);
}

interface ObservationLossMeter {
    void increment();
}
```

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.event.EventListener;
import org.springframework.security.authentication.event.AbstractAuthenticationFailureEvent;
import org.springframework.security.authentication.event.AuthenticationFailureBadCredentialsEvent;
import org.springframework.security.authentication.event.AuthenticationFailureCredentialsExpiredEvent;
import org.springframework.security.authentication.event.AuthenticationFailureLockedEvent;
import org.springframework.security.authentication.event.AuthenticationSuccessEvent;
import org.springframework.stereotype.Component;

@Component
final class AuthenticationObservationListener {

    private final ObservationBuffer observations;
    private final ObservationLossMeter lossMeter;
    private final Clock clock;

    AuthenticationObservationListener(
            ObservationBuffer observations,
            ObservationLossMeter lossMeter,
            Clock clock) {
        this.observations = observations;
        this.lossMeter = lossMeter;
        this.clock = clock;
    }

    @EventListener
    public void onSuccess(AuthenticationSuccessEvent event) {
        Object principal = event.getAuthentication().getPrincipal();

        VerifiedSubject subject =
                principal instanceof VerifiedAccountPrincipal account
                        ? new VerifiedSubject(
                                account.accountId(), account.tenantId())
                        : null;

        offer(new AuthenticationObservation(
                UUID.randomUUID(),
                Instant.now(clock),
                AuthenticationObservationType.ACCEPTED,
                subject,
                AuthenticationFailureReason.NONE));
    }

    @EventListener
    public void onFailure(AbstractAuthenticationFailureEvent event) {
        offer(new AuthenticationObservation(
                UUID.randomUUID(),
                Instant.now(clock),
                AuthenticationObservationType.REJECTED,
                null,
                reasonFor(event)));
    }

    private AuthenticationFailureReason reasonFor(
            AbstractAuthenticationFailureEvent event) {
        if (event instanceof RecoveryProofRejectedEvent) {
            return AuthenticationFailureReason.RECOVERY_PROOF_REJECTED;
        }
        if (event instanceof AuthenticationFailureBadCredentialsEvent) {
            return AuthenticationFailureReason.BAD_CREDENTIALS;
        }
        if (event instanceof AuthenticationFailureLockedEvent) {
            return AuthenticationFailureReason.LOCKED;
        }
        if (event instanceof AuthenticationFailureCredentialsExpiredEvent) {
            return AuthenticationFailureReason.CREDENTIALS_EXPIRED;
        }
        return AuthenticationFailureReason.OTHER;
    }

    private void offer(AuthenticationObservation observation) {
        if (!observations.offer(observation)) {
            lossMeter.increment();
        }
    }
}
```

The application must supply beans for the buffer, meter, and `Clock`. The principal marker interface is meaningful only when server-side providers control principal creation; never deserialize a principal from a request and treat it as a trusted identity merely because it implements that interface.

The example deliberately avoids reading username, exception message, credentials, details, tokens, or session ID. It also does not reset recovery flags, grant roles, or mark MFA completed. The `ACCEPTED` type describes the observed authentication result; method and assurance-level metadata require a trusted classifier if the product supports multiple mechanisms.

## 7. Do Not Pull Event Identity from SecurityContextHolder

A success event may be published while the manager has not yet returned to the filter or controller. When the listener executes, the holder may still be empty or hold a prior authentication.

Therefore, for the authentication being observed, use `event.getAuthentication()` and extract allowlisted fields. Never use `SecurityContextHolder.getContext().getAuthentication()` as a substitute simply because the listener runs on the request thread.

During recovery, the browser may also be logged into account A while the proof targets account B. A listener reading the holder to infer the recovery subject will easily associate the wrong account. The subject of a recovery transaction must come from that transaction's own verification outcome and business state.

Similarly, never call `setAuthentication` inside a listener just so other listeners can read the principal. That turns an observation path into a privilege-mutating path. The primary authentication component must remain responsible for setting, saving, and clearing the context across its lifecycle.

## 8. Synchronous, Asynchronous, and Listener Failure Policy

### 8.1. Default Listeners Can Sit on the Login Hot Path

`SimpleApplicationEventMulticaster` invokes listeners on the publishing thread by default. Without a custom error handler, an exception from a listener can propagate back to the publisher and halt the current multicast. See [SimpleApplicationEventMulticaster API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/context/event/SimpleApplicationEventMulticaster.html).

That turns tasks like calling an email provider, running multi-second analytics queries, or waiting on SIEM ingestion into login dependencies when placed directly inside synchronous listeners. An attack sending bursts of authentication requests can also exhaust worker threads through observation work itself.

Define failure policies by responsibility. Metric signals may tolerate sampling/drop with a loss counter. Mandatory audits require durable storage and explicit error handling on the business path. Neither wrap every listener in `catch (Exception)` to swallow errors silently, nor let an auxiliary notification service accidentally dictate system-wide login availability.

### 8.2. Async Is Not a Durable Work-Delivery Mechanism

`@Async` can run a listener on another thread when async support is configured. Thread-local contexts and transactions do not follow automatically just by adding the annotation; async listener exceptions also do not return to callers the same way synchronous listeners do. See [Asynchronous Listeners in Spring Framework](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events-annotation-async).

A sound pattern is having a synchronous listener build a tiny snapshot and hand that filtered snapshot to a worker or queue. Never pass the raw event to another thread, as it still references mutable authentications, request details, or data that may be wiped after the manager finishes.

When using an in-process executor, specify queue capacity, thread bounds, rejection policy, timeouts, and shutdown behavior. An unbounded queue can accumulate millions of failure events under attack. A caller-runs rejection policy pushes processing latency right back onto request threads.

Tasks accepted into an executor can still be lost if the process crashes. Notifications or audits that must not be lost need their intent persisted in a durable store rather than relying on an async method having been invoked.

### 8.3. Listener Ordering Does Not Replace Orchestration

`@Order` can help order synchronous listeners inside one application context. It does not create distributed transactions, does not guarantee one async task finishes before another, and does not coordinate ordering across nodes.

If operation B must execute only when A succeeds, express that relationship in a service or state machine. Never place "consume recovery code," "change password," and "revoke sessions" into three independent listeners and rely on annotation order to treat them as one recovery transaction.

## 9. Recovery Domain Events Need Their Own Contract

### 9.1. Name Events After Confirmed Facts

An authentication failure is not necessarily a recovery failure. An authentication success is not necessarily recovery completion. A system should have an event vocabulary matching the state transitions it actually implements.

| Example Application Event | Intended Semantics | Precondition Before Emitting |
|---|---|---|
| `RecoveryRequested` | Request accepted per policy | Public response must not confirm account existence |
| `RecoveryProofVerified` | Proof accepted for a specific scope | Purpose, expiration, and binding verified |
| `RecoveryCompleted` | Completion state persisted transactionally | Proof consumed and credential updated per invariants |
| `RecoveryEnrollmentRequired` | New factor registration required | Only restricted continuation privilege granted |
| `AccountAccessRevocationRequested` | Scoped revocation intent persisted | Enforcement mechanism and outcome tracking exist |
| `AccountAccessRevocationCompleted` | Scoped sources confirmed outcomes | Not inferred solely from sending a revocation request |

These names are design examples. Do not create every event if the workflow lacks the corresponding milestone. Each event must clarify whether it represents intent, processing outcome, or a committed fact.

### 9.2. Payloads Must Contain No Reusable Proofs

```java
import java.time.Instant;
import java.util.UUID;

public record RecoveryCompleted(
        UUID eventId,
        UUID operationId,
        UUID accountId,
        UUID tenantId,
        long securityVersion,
        Instant occurredAt) {
}
```

This payload contains no passwords, recovery codes, reset URLs, or bearer tokens. Nor does it carry `HttpServletRequest`, managed JPA entities, or full principals. Consumers needing extra data must query appropriate sources using the consumer's own service identity and policy.

`securityVersion` helps detect stale events relative to newer states of the same account. It does not revoke privileges automatically; session/token checking components must enforce the matching rule.

## 10. Transactional Event Listeners and the Post-Commit Gap

### 10.1. AFTER_COMMIT Differs from Standard @EventListener

`@TransactionalEventListener` can bind handling to a transaction phase. The default is `AFTER_COMMIT`; if no matching transaction is active, the listener is skipped unless `fallbackExecution` is enabled. See [Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

This fits triggering side effects only after recovery mutations commit. However, putting `@TransactionalEventListener` on an `AuthenticationSuccessEvent` listener does not turn an authentication event into a recovery completion event. If the manager runs outside a transaction, the listener might not even run when expected.

A transaction wrapping authentication also does not necessarily cover credential changes. Identify the exact transaction of the event being observed rather than merely checking that `@Transactional` exists somewhere.

### 10.2. Example Service Persisting Outbox in the Same Transaction

The snippet below illustrates domain logic. Repositories, command types, and policies are application components; data-access methods must implement appropriate locking or conditional updates. The service must be invoked through an effective transaction proxy.

```java
@Transactional
public RecoveryResult complete(RecoveryCommand command) {
    RecoveryGrant grant = grants.requireUsableForUpdate(command.proof());
    Account account = accounts.requireForUpdate(
            grant.accountId(), grant.tenantId());

    policy.requireCompletionAllowed(account, grant, command);

    grant.consume();
    credentialChanges.apply(account, grant, command);
    long version = account.advanceSecurityVersion();

    RecoveryCompleted event = new RecoveryCompleted(
            eventIds.next(),
            grant.operationId(),
            account.id(),
            account.tenantId(),
            version,
            clock.instant());

    // Same database and same transaction as the changes above.
    outbox.append(event);

    // Only helps wake up the dispatcher after commit.
    applicationEvents.publishEvent(event);

    return new RecoveryResult(grant.operationId(), "SIGN_IN_REQUIRED");
}
```

Here, the outbox record is the durable processing intent. When the transaction rolls back, credential changes, grant consumption, and the outbox record must all roll back within the designed transaction scope.

A post-commit listener can reduce dispatcher wake-up delay:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onRecoveryCompleted(RecoveryCompleted event) {
    outboxDispatcher.signalAvailable();
}
```

In this design, `signalAvailable` is solely a bounded wake-up signal with an appropriate failure policy. The dispatcher still polls the outbox periodically, so losing the signal does not lose work. Consumers read committed data inside their own separate transactions.

Do not send an email directly from a listener while also letting the outbox send the same email, unless an explicit deduplication design prevents duplicates. Having two side-effect paths commonly produces duplicate notifications even though each path appears to run once.

### 10.3. AFTER_COMMIT Does Not Guarantee Delivery

The process can crash after the database commits but before the listener sends a notification. In-memory Spring application events are not a durable broker. A listener invoked after commit guarantees only its relationship to the transaction phase per contract, not completion across restarts.

Also do not assume database writes inside an after-commit callback will commit with the original transaction. Resources may remain accessible while the original transaction has already ended; if new writes are needed, use an explicit transaction boundary, such as via another service opening a new transaction. See the warning in [TransactionalEventListener API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html).

An outbox closes the intent-persistence gap, but you still need a dispatcher, retries, failure monitoring, and idempotent consumers. Do not describe adding an outbox table as if complete delivery infrastructure already exists.

## 11. Using Events to Support Abuse Detection

### 11.1. Separate Failure Types Before Counting

A wrong recovery code, a locked account, a provider that does not support an authentication type, and a data-store outage should not automatically trigger the same action.

For example, if database failures count as bad passwords, the system could mass-lock accounts during an infrastructure outage. If every login success clears recovery counters, an attacker knowing a password without MFA could weaken retry limits on the second-factor recovery step.

Define counters by purpose: password attempts, proof attempts, recovery code attempts, MFA verification, or challenge-send requests. Each counter needs its own scope, time window, and reset conditions.

### 11.2. Do Not Base Every Decision on One IP or One Account

IP addresses can be shared via NAT or proxies. Client-supplied account identifiers can be used to attack and lock out victims. Tenants taken directly from unverified headers can also skew statistics across scopes.

An abuse-prevention policy may combine signals across safely resolved account, attempted identifier, device, network, and recovery transaction. When recording these dimensions, provenance and trust must be clear. Proxy-forwarded information is trusted only under the system's trusted-proxy configuration.

### 11.3. Enforcement Must Precede the Protected Operation

Listeners are helpful for enriching risk models or investigative data. However, mandatory limits such as "proof may be tried at most N times" must be checked and incremented atomically where the proof is verified.

With multiple nodes, an in-memory counter inside a listener on Node A does not constrain requests hitting Node B. When using a shared store, choose operations and consistency models appropriately. When handling risk asynchronously, acknowledge the propagation lag and never call it an immediate barrier for the current request.

## 12. Protecting Data in Logs, Metrics, and Notifications

### 12.1. Allowlist-Based Logging

Log event codes, outcomes, timestamps, processing sources, and necessary correlation identifiers. Never log passwords, OTPs, recovery codes, reset tokens, session cookies, or access tokens. Personal identifiers, network addresses, and device data require appropriate collection, access, and retention policies. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Exception messages are not safe by default: a custom exception might interpolate a username or token into its message. Use classified reason codes rather than serializing full exceptions in normal audit paths. When stack traces are needed for technical errors, ensure classes throwing exceptions do not embed secrets either.

Input containing newlines or control characters can corrupt log structure under naive string concatenation. Structured logging helps preserve field boundaries, yet length limits and schemas are still required; structured logging alone does not strip sensitive data.

### 12.2. Attempted Identifiers Differ from Verified Accounts

A failure event with principal `victim@example.test` only proves someone submitted that string in a request, not that the victim sent the request. Never send alert emails every time that string appears without throttling, because attackers can abuse alert emails to harass users.

If a correlation key for attempted identifiers is needed, design a pseudonym using HMAC with separately managed keys. This remains controlled data: never treat an unkeyed hash of an email as anonymous, and never use pseudonyms as proof of identity.

### 12.3. Metrics Should Have Bounded Label Cardinality

Labels such as outcome, classified method, and reason code have finite value sets suitable for aggregated metrics. Account IDs, emails, raw URLs, or operation IDs create high cardinality and risk leaking data.

Detailed data for investigating by operation or account belongs in an audit store with appropriate access control. Also monitor event drops, full queues, and processing latency; a dashboard showing zero failure events may indicate a disconnected publisher rather than zero attack attempts.

## 13. Correlation, Deduplication, and Ordering in Multi-Node Systems

### 13.1. Distinguish Three Types of IDs

Real systems typically need an `attemptId` for one authentication attempt, an `operationId` for a recovery transaction, and an `eventId` for one emitted event. They are not necessarily the same value.

One operation can contain multiple attempts. One attempt can emit multiple events at different milestones. One event can be redelivered multiple times. Generating a fresh UUID on every consumer retry prevents downstream systems from recognizing redelivery of the same event.

Client-supplied correlation IDs may assist tracing after syntax and length validation, but must never be the sole basis for business locks or access rights. An attacker must not be allowed to pick another person's operation ID to make their own events appear tied to that transaction.

### 13.2. Consumers Must Tolerate Redelivery

For example, a `RecoveryCompleted` event with ID E1 is processed, but the consumer crashes before recording its ack. The dispatcher redelivers E1. Consumers should maintain appropriate idempotency keys per side effect, such as `(consumer, eventId, action)`.

Recording "processed" only after an external side effect still leaves a duplicate-delivery window if the external effect is outside the transaction. Provider idempotency keys, delivery records, or stateful retry workflows may be needed. Never claim exactly-once semantics solely because an internal table has a unique constraint.

### 13.3. Stale Events Must Not Roll Back Newer State

Suppose recovery at version 8 completed, and later the account was revoked again to version 9. A consumer processing version 8's event late must never unlock the account or restore credentials based on stale data.

Consumers must distinguish independent side effects from security state updates. When updating state, check the version and allow only valid state transitions. Notifications must describe event timing accurately and avoid pointing users to an expired grant as if it were still usable.

## 14. Testing Mapping and Wiring in Isolation

### 14.1. Unit Testing the Publisher

A small test can prove custom exceptions map properly. This tests only the publisher, not whether the application's filters or managers actually use that publisher.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.DefaultAuthenticationEventPublisher;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;

import static org.assertj.core.api.Assertions.assertThat;

class AuthenticationEventMappingTest {

    @Test
    void mapsRecoveryProofFailure() {
        List<Object> emitted = new ArrayList<>();

        DefaultAuthenticationEventPublisher publisher =
                new DefaultAuthenticationEventPublisher(emitted::add);

        publisher.setAdditionalExceptionMappings(Map.of(
                RecoveryProofAuthenticationException.class,
                RecoveryProofRejectedEvent.class));

        Authentication request =
                UsernamePasswordAuthenticationToken.unauthenticated(
                        "unverified-identifier", "test-only-secret");

        publisher.publishAuthenticationFailure(
                new RecoveryProofAuthenticationException(), request);

        assertThat(emitted).hasSize(1);
        assertThat(emitted.get(0))
                .isInstanceOf(RecoveryProofRejectedEvent.class);
    }
}
```

The username/password token in the test is merely a data carrier to exercise the publisher; it does not illustrate a recovery proof authentication provider. Tests for the real provider must use that provider's authentication type and contract.

Add tests for unmapped exceptions to verify the fallback receives the event, and tests for related exception subclasses to avoid assuming mappings cover every subclass. Tests should also assert that output snapshots contain none of the secrets intentionally placed in the input authentication.

### 14.2. Integration Testing the Real Authentication Path

An integration test should run login or an authentication step through the application's actual mechanism and observe listeners. A test calling `applicationEventPublisher.publishEvent(new AuthenticationSuccessEvent(...))` only proves Spring invokes listeners for a manually created event.

Similarly, calling `listener.onFailure(event)` directly tests neither bean scanning, application context, publisher, nor manager wiring. Such small tests have value within their scope, but do not replace testing the real execution path.

| Scenario | Evidence to Verify |
|---|---|
| Password login succeeded | Correct milestone observed; does not automatically mark recovery complete |
| Invalid credentials | Classified failure event emitted; no credential leaked in snapshot |
| Custom manager | Publisher is attached to the manager requests actually use |
| Manager with parent | Event count matches design; observations are not duplicated |
| Intermediate auth mechanism | Not mistakenly recorded as completing all factors |
| Recovery service verifies directly | Corresponding domain event emitted; do not expect auth events automatically |
| Recovery transaction rollback | No committed outbox record or completion notification |
| Recovery transaction commit | Durable processing intent exists and right-phase listener runs if used |
| Event published outside transaction | Transactional listener behavior matches fallback configuration |
| Full buffer or rejected executor | Failure policy and loss metrics behave properly |
| Consumer receives duplicate event | Side effects adhere to deduplication strategy |
| Restart after commit | Unprocessed outbox records continue via dispatcher |
| Stale event processed after newer version | Does not revert security state |

Transaction tests must actually commit or roll back at the right boundaries. Framework tests that auto-roll back at the end of the test method do not create the same conditions as production commits for `AFTER_COMMIT`. With async execution, wait on an observable condition with a timeout rather than sleeping a fixed duration and assuming the listener ran.

## 15. End-to-End Example: Lost MFA and Re-Authentication

User U loses the phone holding their MFA app. The system permits using a pre-registered recovery code to start a restricted recovery workflow.

1. The user submits an incorrect recovery code. The verifier increments attempt counters atomically. If routed through a recovery authentication provider, the manager emits the mapped failure event; the listener builds a snapshot without the code.
2. The user submits a valid code. The outcome proves only the right to continue the recovery transaction. If a success event fires, the system records success of that mechanism, not "full login."
3. The recovery service consumes the proof per workflow, updates credential state, and increments the version upon satisfying all conditions. It writes `RecoveryCompleted` to the outbox inside the same transaction as the changes requiring atomicity.
4. After commit, the dispatcher is awakened or polls pending records. Consumers send policy-compliant notifications and track revocation across scoped access sources.
5. The browser is required to complete enrollment or sign in again. Recovery continuation privileges cannot access business areas requiring full MFA.
6. The user completes the current authentication method. Authentication events from this attempt tie to a new attempt; the application issues a session under login policy.
7. If an old session or token tries to access resources, enforcement points reject it per design. Observation events support investigation, while rejection decisions live on the access-checking path.

This chain lets you answer distinct questions with distinct evidence: which proof was rejected, which transaction committed, which side effects remain pending, and how the new session was created. A single generic "success" event cannot substitute for all of those milestones.

## 16. Pitfalls to Avoid When Implementing Listeners

- Reading the principal from the holder and attributing it to every event, even when the event's authentication has not been placed into the holder.
- Treating the principal in a failure event as a verified account instead of an attempted identifier.
- Sending email directly inside synchronous listeners, turning email provider latency into login latency.
- Adding `@Async` and assuming work is durably persisted or transactions carry across threads.
- Placing role-granting, recovery code consumption, or MFA reset logic inside observation listeners.
- Mapping only a parent exception and assuming all subclasses emit the same failure event.
- Counting both manager success and interactive success as two independent logins.
- Attaching `@TransactionalEventListener` to an event published outside a transaction and missing that the listener never runs.
- Logging raw authentications, details, exception messages, or reset URLs to logs and queues.
- Generating a fresh UUID on every redelivery and assuming consumers have deduplication keys.
- Maintaining only an in-memory counter on one node while claiming attempt limits apply system-wide.
- Using an after-commit listener to write new mutations without defining a new transaction and failure policy.

Authentication event listeners are valuable when event names, payloads, and execution timing accurately reflect proven milestones. In account recovery, keep security decisions on the verification and commit path, and use listeners to observe or connect side effects under explicit contracts for data, errors, and delivery.
