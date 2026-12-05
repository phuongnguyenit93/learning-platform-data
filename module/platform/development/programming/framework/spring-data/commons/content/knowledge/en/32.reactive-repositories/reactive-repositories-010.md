# Reactor Context, Security, and Store-Provided Transaction Boundaries

## 1. Goals and Scope

In the **Reactive Repositories** chapter of the **Spring Data Commons** module, this lesson explains how subscriber context, user identity, and transaction resources coordinate when calling reactive repositories.

After this lesson, you should be able to:

- Read and write Reactor Context at the proper subscription scope.
- Retrieve user identity via compatible reactive security infrastructure.
- Distinguish having an identity from being authorized to access data.
- Select the transaction manager matching the store.
- Compose operations requiring atomicity within a single reactive path.
- Verify commit, rollback, and context isolation across subscribers.

The primary example uses R2DBC: an owner updates a note's body and the system records a history entry within the same transaction. MongoDB is used to contrast transaction manager responsibilities per store.

## 2. Division of Responsibilities Across Layers

| Layer | Primary Responsibility | What Cannot Be Inferred Automatically from That Layer |
| --- | --- | --- |
| Spring Data Commons | Repository contracts and shared abstractions | Every store having identical transactions or isolation |
| Reactor | Composing publishers, propagating Context per subscriber | A value in Context has been authenticated |
| Spring Security reactive | Managing security context and enforcing configured security rules | Every query already includes owner or tenant predicates |
| Reactive transaction manager | Managing transactions and corresponding resources | Automatically spanning multiple databases or HTTP calls |
| Module, driver, and database | Executing storage operations | Having every capability just because return types are Mono or Flux |

A `ReactiveCrudRepository` does not automatically create a business transaction contract for a chain of multiple repository calls. Actual guarantees must be determined at the store, manager, and execution path.

Three questions should be answered independently:

1. Which context is present when the subscriber executes?
2. Which identity is accepted and what is it permitted to do?
3. Which resources genuinely participate in the transaction?

## 3. Reactor Context Belongs to the Subscriber, Not the Thread

In a reactive flow, the same thread can serve multiple subscribers; a single subscriber can also hop across multiple schedulers. Therefore, thread names or a custom `ThreadLocal` are insufficient to identify the current request.

Reactor Context is attached to the subscriber. `contextWrite` makes data visible to the corresponding upstream portion; `deferContextual` reads Context when subscribed. Context is immutable: `put` produces a new Context.

See [Reactor: Adding a Context to a Reactive Sequence](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html).

A value used strictly for request tracing:

~~~java
package com.example.contextnotes;

import java.util.Objects;

public record RequestTrace(String correlationId) {

    public RequestTrace {
        Objects.requireNonNull(
                correlationId,
                "correlationId");

        if (correlationId.isBlank()) {
            throw new IllegalArgumentException(
                    "correlationId must not be blank");
        }
    }
}
~~~

A publisher reading it:

~~~java
import reactor.core.publisher.Mono;

Mono<String> readTrace = Mono.deferContextual(context ->
        Mono.justOrEmpty(
                context.<RequestTrace>getOrEmpty(
                        RequestTrace.class))
            .map(RequestTrace::correlationId));
~~~

Attaching the trace to the read:

~~~java
Mono<String> traced = readTrace
        .contextWrite(context ->
                context.put(
                        RequestTrace.class,
                        new RequestTrace("trace-a")));
~~~

When subscribing to `traced`, the read observes `trace-a`. If subscribing to `readTrace` without an enclosing Context, it completes empty under this implementation.

Objects stored inside Context still need appropriate design. An immutable Context does not automatically make a mutable `ArrayList` placed inside it immutable.

## 4. Operator Placement and Preserving Context

### 4.1. Enclosing the Right Portion of Work

Without an external Context supplied from outside, the following snippet does not supply the trace to the read after `flatMap`:

~~~java
Mono<String> wrongScope = Mono.just("start")
        .contextWrite(context ->
                context.put(
                        RequestTrace.class,
                        new RequestTrace("trace-a")))
        .flatMap(ignored -> readTrace);
~~~

Place the context write downstream of the work that needs to read it:

~~~java
Mono<String> covered = Mono.just("start")
        .flatMap(ignored -> readTrace)
        .contextWrite(context ->
                context.put(
                        RequestTrace.class,
                        new RequestTrace("trace-a")));
~~~

Context flows in the direction of subscription, from downstream to upstream. Looking solely at the order of emitted data values makes it easy to misunderstand this scope.

### 4.2. Adding Data Instead of Replacing the Entire Context

A pattern that easily drops information:

~~~java
.contextWrite(ignored ->
        reactor.util.context.Context.of(
                RequestTrace.class,
                trace))
~~~

At the replaced scope, this can discard entries from other infrastructure, including security or transaction information already present downstream.

How to add the trace while preserving remaining entries:

~~~java
.contextWrite(context ->
        context.put(RequestTrace.class, trace))
~~~

Do not inspect, copy, or overwrite internal transaction keys yourself. That is the responsibility of the transaction infrastructure.

### 4.3. Switching Schedulers and Creating New Subscriptions Are Two Different Things

A `publishOn` inside a properly composed Reactor pipeline does not automatically lose Context. Conversely, calling `subscribe()` manually to detach work creates a separate execution boundary.

When Context is missing, check operator scope, detached subscriptions, and integration boundaries before blaming schedulers.

## 5. Security Context Is Managed by Security Infrastructure

Spring Security reactive provides `ReactiveSecurityContextHolder` to read `Mono<SecurityContext>` from Reactor Context. It differs from the imperative mechanism typically bound to `SecurityContextHolder` and threads.

See [ReactiveSecurityContextHolder API](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/core/context/ReactiveSecurityContextHolder.html).

A component retrieving the actor:

~~~java
package com.example.contextnotes;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component
public class CurrentActor {

    public Mono<String> requireActorId() {
        return ReactiveSecurityContextHolder.getContext()
                .flatMap(securityContext ->
                        Mono.justOrEmpty(
                                securityContext.getAuthentication()))
                .filter(Authentication::isAuthenticated)
                .filter(authentication ->
                        !(authentication
                                instanceof AnonymousAuthenticationToken))
                .map(Authentication::getName)
                .filter(name -> !name.isBlank())
                .switchIfEmpty(Mono.error(
                        new AccessDeniedException(
                                "Authenticated actor required")));
    }
}
~~~

The example assumes the application chooses `Authentication.getName()` as a suitable actor identifier. If usernames can change or are not account IDs, map the principal to a stable identifier per system contract.

Do not infer from `isAuthenticated()` that every token represents an authorized business user. The example explicitly excludes anonymous tokens; the actual authentication model must still be configured properly.

In HTTP applications, an appropriate security filter chain handles authentication and establishes the security context. Manually placing a `userId` string from a request into Context does not perform those steps.

## 6. Having an Identity Is Not Enough for Data Access Authorization

The security requirements of the example can be split into two layers:

| Rule | How It Is Expressed in the Example |
| --- | --- |
| Actor has permission to edit notes | Method security checks authority `note:write` |
| Actor is allowed to edit this specific note | Query includes the actor's `ownerId` predicate |

`@EnableReactiveMethodSecurity` enables reactive method security infrastructure. Protected methods return `Mono` or `Flux` so they integrate with Context.

See [Spring Security: Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html).

A query with only `findById(id)` does not automatically know about tenant or owner merely because Context holds those values. A concrete component must apply them to query predicates or authorization checks.

Similarly, `@CreatedBy` or `@LastModifiedBy` recording audit identity does not replace authorization.

If using a tenant context, resolve both the verified tenant source and data isolation enforcement. A tenant ID in a header is insufficient to conclude the caller belongs to that tenant.

Correlation ID serves tracing, actor ID serves identity, and tenant ID serves data partitioning. Never use one value to serve all three roles.

## 7. Reactive Transactions Are Tied to Store Resources

### 7.1. R2DBC

`R2dbcTransactionManager` manages transactions for a `ConnectionFactory` and binds the connection to subscriber context. Spring components such as `DatabaseClient` acquire connections through transaction-aware mechanisms.

Calling `ConnectionFactory.create()` directly does not normally obtain a connection participating in Spring's active transaction.

See [R2dbcTransactionManager API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/r2dbc/connection/R2dbcTransactionManager.html).

Therefore, the manager and data operations must share the same matching `ConnectionFactory` infrastructure. Two repositories with identical return types pointing to different resources do not automatically share a transaction.

### 7.2. Reactive MongoDB

`ReactiveMongoTransactionManager` binds a transactional session to Reactor Context. The corresponding template must use the same `ReactiveMongoDatabaseFactory` to participate in that resource.

Using `ClientSession` directly via template APIs versus using the transaction manager have distinct contracts to read carefully; do not assume every driver call automatically joins the session.

See [Spring Data MongoDB: Sessions & Transactions](https://docs.spring.io/spring-data/mongodb/reference/mongodb/client-session-transactions.html).

Beyond Java configuration, the database deployment must support transactions accordingly. Adding a transaction manager does not add a capability the server or topology lacks.

### 7.3. Resource Boundaries

A local R2DBC transaction does not automatically cover MongoDB writes, HTTP calls, or sending emails. Reactor Context may be present throughout the entire workflow, yet atomicity remains bounded by the transaction manager and participating resources.

If business rules require coordinating multiple systems, design an appropriate mechanism such as persisting an outbox intent, compensation, or dedicated orchestration. Do not treat an annotation as a default distributed transaction.

## 8. R2DBC Example: Updating a Note and Writing History

Public types in the example reside in separate Java files when placed in a project. The example assumes Java 17 or higher and pre-configured R2DBC `ConnectionFactory`, repository scanning, schema, and driver.

The schema must support both corresponding tables, ID generation for history rows, a version column, and compatible temporal types.

### 8.1. Model and Repositories

~~~java
package com.example.contextnotes;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("notes")
public record Note(
        @Id Long id,
        @Column("owner_id") String ownerId,
        String body,
        @Version Long version) {

    public Note withBody(String nextBody) {
        return new Note(id, ownerId, nextBody, version);
    }
}
~~~

History rows are written explicitly:

~~~java
package com.example.contextnotes;

import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("note_changes")
public record NoteChange(
        @Id Long id,
        @Column("note_id") Long noteId,
        @Column("actor_id") String actorId,
        @Column("correlation_id") String correlationId,
        @Column("changed_at") Instant changedAt) {
}
~~~

~~~java
package com.example.contextnotes;

import org.springframework.data.repository.reactive.ReactiveCrudRepository;

import reactor.core.publisher.Mono;

public interface NoteRepository
        extends ReactiveCrudRepository<Note, Long> {

    Mono<Note> findByIdAndOwnerId(
            Long id,
            String ownerId);
}
~~~

~~~java
package com.example.contextnotes;

import org.springframework.data.repository.reactive.ReactiveCrudRepository;

public interface NoteChangeRepository
        extends ReactiveCrudRepository<NoteChange, Long> {
}
~~~

`@Version` provides optimistic locking on supported entity save paths. It is a separate concurrency control layer; transactions do not automatically prevent every form of lost update merely because multiple statements share a transaction.

### 8.2. Configuring Manager, Operator, and Method Security

~~~java
package com.example.contextnotes;

import java.time.Clock;

import io.r2dbc.spi.ConnectionFactory;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.r2dbc.connection.R2dbcTransactionManager;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;

@Configuration
@EnableReactiveMethodSecurity
public class NoteInfrastructureConfiguration {

    @Bean("noteTransactionManager")
    public ReactiveTransactionManager noteTransactionManager(
            ConnectionFactory connectionFactory) {

        return new R2dbcTransactionManager(
                connectionFactory);
    }

    @Bean("noteTx")
    public TransactionalOperator noteTx(
            @Qualifier("noteTransactionManager")
            ReactiveTransactionManager manager) {

        return TransactionalOperator.create(manager);
    }

    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }
}
~~~

The configuration assumes one matching `ConnectionFactory` for both repositories. If multiple factories exist, specify each store's factory and repository scope explicitly.

Method security configuration does not replace the application's HTTP authentication configuration.

### 8.3. Service Composing Both Writes

~~~java
package com.example.contextnotes;

import java.time.Clock;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.reactive.TransactionalOperator;

import reactor.core.publisher.Mono;

@Service
public class NoteService {

    private final NoteRepository notes;
    private final NoteChangeRepository changes;
    private final CurrentActor currentActor;
    private final TransactionalOperator tx;
    private final Clock clock;

    public NoteService(
            NoteRepository notes,
            NoteChangeRepository changes,
            CurrentActor currentActor,
            @Qualifier("noteTx") TransactionalOperator tx,
            Clock clock) {

        this.notes = notes;
        this.changes = changes;
        this.currentActor = currentActor;
        this.tx = tx;
        this.clock = clock;
    }

    @PreAuthorize("hasAuthority('note:write')")
    public Mono<Note> changeBody(
            Long noteId,
            String nextBody) {

        return Mono.deferContextual(context -> {
            if (noteId == null
                    || nextBody == null
                    || nextBody.isBlank()) {

                return Mono.error(
                        new IllegalArgumentException(
                                "noteId and body are required"));
            }

            RequestTrace trace = context.getOrDefault(
                    RequestTrace.class,
                    new RequestTrace("untracked"));

            return currentActor.requireActorId()
                    .flatMap(actorId -> {
                        Mono<Note> work = notes
                                .findByIdAndOwnerId(
                                        noteId,
                                        actorId)
                                .switchIfEmpty(Mono.error(
                                        new AccessDeniedException(
                                                "Note unavailable")))
                                .flatMap(note ->
                                        notes.save(
                                                note.withBody(nextBody)))
                                .flatMap(saved ->
                                        changes.save(
                                                new NoteChange(
                                                        null,
                                                        saved.id(),
                                                        actorId,
                                                        trace.correlationId(),
                                                        clock.instant()))
                                            .thenReturn(saved));

                        return tx.transactional(work);
                    });
        });
    }
}
~~~

The service must be invoked through a Spring bean/proxy for method security to take effect. Do not instantiate the service with `new` in production flows and expect annotations to apply.

Decisions in the example:

- Actor is obtained from the security context, not from a client-supplied `actorId` field.
- The query scopes notes by actor in addition to checking the authority.
- Both missing notes and unowned notes share the `Note unavailable` message.
- Trace has a fallback for tracing; actor is mandatory.
- Reading, saving the note, and saving history sit inside the publisher wrapped by the operator.
- Failure while saving history fails the workflow so the transaction can roll back.

`NoteChange` is history explicitly saved by the example. It is not automatically generated by Commons auditing or merely by having `RequestTrace`.

## 9. Scope of TransactionalOperator and @Transactional

### 9.1. Which Publisher Does the Operator Wrap?

In the example, `work` includes both writes before being passed to `tx.transactional(work)`. That is the boundary to observe.

An under-scoped placement:

~~~java
notes.save(note)
        .as(tx::transactional)
        .flatMap(saved ->
                changes.save(change)
                        .thenReturn(saved));
~~~

Without an enclosing outer transaction, the trailing history save is not covered by that same operator. Statements sitting in a single chain are not enough to conclude they share a transaction.

`TransactionalOperator` manages lifecycle per subscription; the stream must be consumed to a proper terminal signal to complete the transaction. Cancellation also affects transaction outcomes per Spring infrastructure.

See [Spring Framework: Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html).

### 9.2. Using Annotations Is Another Option

A service could be designed using:

~~~java
@Transactional(
        transactionManager = "noteTransactionManager")
public Mono<Note> changeBody(
        Long noteId,
        String nextBody) {
    // Return a publisher containing all the work requiring a transaction.
}
~~~

This shows the shape of the alternative approach, not a full implementation or an annotation to add on top of the operator example.

It requires declarative transaction infrastructure to be enabled, the right manager, and calls passing through the proxy. Standard self-invocation does not trigger a new interception.

When using `ReactiveTransactionManager`, participating work must remain inside the same compatible reactive pipeline; do not pick an imperative manager merely because it is also named a transaction manager.

See [Transactional API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/annotation/Transactional.html) and [Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

A `void` method that calls `subscribe()` internally does not describe the same lifecycle contract as a method returning a publisher to the caller.

## 10. Boundaries That Break Semantics

### 10.1. Detached Subscriptions

~~~java
notes.save(note).subscribe();
return changes.save(change).then();
~~~

The note save has its own subscription and is not composed into the returned publisher. Do not assume it inherits the caller's security context, transaction, or error propagation.

Compose with `flatMap`, `then`, or an appropriate operator and return the entire workflow.

### 10.2. Swallowing Errors Inside a Transaction

~~~java
work.onErrorResume(error -> Mono.empty())
        .as(tx::transactional);
~~~

The operator may observe normal completion instead of the original application error. Depending on the error and database state, prior work might commit or the transaction might already be marked rollback-only.

Do not use fallbacks as a default trick to "keep the transaction going". If an alternative response is needed after rollback, place error mapping at an appropriate boundary outside the transactional publisher and keep the policy explicit.

### 10.3. Cancellation, Timeout, and Partial Consumption

Operators such as `take`, `next`, or `timeout` can emit cancellation upstream. In modern Spring reactive transactions, cancellation triggers rollback.

If a transactional `Flux` is only partially read and then cancelled by the caller, do not conclude that already-observed elements mean the transaction committed.

Choose transaction boundaries per unit of work; avoid keeping a database transaction open solely to stream data over a slow client.

### 10.4. Concurrency Over Limited Resources

`Mono.zip` or concurrent `flatMap` does not add transactions. They can also schedule concurrent tasks over the same connection or session when the driver does not support that mode.

The note-editing example uses sequential steps. If parallelization is desired, check resource capabilities and consistency goals first.

### 10.5. Caching or Reusing Data Across Users

Caching the result of a shared publisher can replay data fetched under a previous subscriber's identity. Per-subscriber context does not automatically turn a shared result cache into a per-user isolated cache.

Cache scope, keys, and data access permissions must be designed explicitly.

## 11. Placing Trace at the Workflow Boundary

In a component that already holds a valid request trace, you can wrap the service call:

~~~java
return noteService.changeBody(noteId, nextBody)
        .contextWrite(context ->
                context.put(
                        RequestTrace.class,
                        trace));
~~~

You do not need to add correlation IDs to every repository signature just for tracing. However, if it must be persisted as data, like the history row in the example, code must explicitly place that value into the persisted entity.

In background jobs, there is no default HTTP request or security context. Jobs must be given a system identity according to a designed mechanism rather than falling back to an arbitrary actor when identity is absent.

If the workflow crosses into HTTP, a message broker, `CompletableFuture`, or another reactive library, do not assume Reactor Context propagates automatically across every boundary. Build an explicit bridge with a clear contract for data allowed to cross.

Do not log the entire Context for diagnostics. Select only the tracing fields needed; security contexts may contain information unsuitable for logs.

## 12. Testing Each Layer Before Concluding the Workflow Is Correct

### 12.1. Same Publisher, Two Different Contexts

With `readTrace` from section 3, using `reactor-test`:

~~~java
import reactor.test.StepVerifier;

StepVerifier.create(
        readTrace.contextWrite(context ->
                context.put(
                        RequestTrace.class,
                        new RequestTrace("trace-a"))))
        .expectNext("trace-a")
        .verifyComplete();

StepVerifier.create(
        readTrace.contextWrite(context ->
                context.put(
                        RequestTrace.class,
                        new RequestTrace("trace-b"))))
        .expectNext("trace-b")
        .verifyComplete();

StepVerifier.create(readTrace)
        .verifyComplete();
~~~

These tests verify data is read per subscription, not captured once for all callers.

### 12.2. Testing Actor Retrieval with a Simulated Security Context

~~~java
import java.util.List;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

Authentication authentication =
        new UsernamePasswordAuthenticationToken(
                "user-a",
                "unused",
                List.of(new SimpleGrantedAuthority(
                        "note:write")));

CurrentActor currentActor = new CurrentActor();

StepVerifier.create(
        currentActor.requireActorId()
                .contextWrite(
                        ReactiveSecurityContextHolder
                                .withAuthentication(authentication)))
        .expectNext("user-a")
        .verifyComplete();
~~~

This token serves to test Context reading. It does not test password authentication, JWT verification, or a real filter chain.

Also test missing security context, anonymous users, and actors lacking required authorities. Testing `CurrentActor` in isolation does not prove method annotations on the service are enforced by a proxy.

### 12.3. Testing Transactions Against a Real Database

| Case | Outcome to Verify After Workflow Finishes |
| --- | --- |
| Actor has authority and owns the note | New body and one history row are persisted |
| Actor does not own the note | Neither note nor history is modified |
| Missing authority | Method security denies per configuration |
| Saving history raises an error | Note body does not retain changes from the failed transaction |
| Two requests edit the same version | Optimistic locking behaves per store policy |
| Two subscribers with different actors and traces | Identities or correlation IDs are never mixed |
| Caller cancels an active transactional workflow | Observe rollback and complete resource cleanup |
| Repository uses a different resource than the manager | Misconfiguration is detected rather than assumed transactional |

To verify rollback, read back in a fresh access operation after rollback completes. Inspecting an in-memory entity or an `onNext` signal inside the workflow does not prove commit.

Mocking repositories does not prove real connections or sessions were enlisted in a transaction. Context tests and authorization tests must be paired with resource integration tests at the appropriate level.

## 13. Diagnosing by Symptom

| Symptom | Where to Check |
| --- | --- |
| Data is in Context yet query reads wrong user's rows | Does the query include owner/tenant predicates and is the data source trustworthy? |
| Cannot read authentication | Reactive security context, filter chain, subscription placement |
| Trace missing after an operator | `contextWrite` scope or Context replaced wholesale |
| Switched scheduler and think security context disappeared | Check subscriptions and bridges before blaming threads |
| One write rolls back while the other persists | Does the operator enclose both, using the same factory and access path? |
| `@Transactional` has no expected effect | Bean/proxy, manager, return type, and transaction infrastructure |
| Service returns success before saving completes | Self-subscribing and returning a different publisher? |
| Missing permissions yet edit still succeeds | Is method security enabled and did the call pass through the proxy? |
| Next request sees previous user's data | Shared result cache or mutable field holding context |
| HTTP response sent yet database fails | External side effects and commit timing are not under the same guarantee |

Correlation IDs and actor IDs help trace operations. They do not replace proof of query predicates, transaction resources, and final outcomes.

## 14. Practice Exercise

Complete the note-editing flow on a chosen reactive store:

1. Define an immutable trace and standardize Context keys.
2. Retrieve the actor via the application's reactive security infrastructure.
3. Enforce both operation permissions and owner- or tenant-based data scoping.
4. Configure the store's proper transaction manager.
5. Compose the business update with a history record inside the same matching transaction.
6. Verify that an error in the second write rolls back the first write.
7. Test two subscribers with distinct actors and traces.
8. Explain the boundaries when the workflow also calls another external system.

The exercise is complete when you can identify **who sets Context**, **who authenticates and authorizes**, **which predicates scope data**, **which manager owns the resources**, and **which operations truly commit or roll back together**.