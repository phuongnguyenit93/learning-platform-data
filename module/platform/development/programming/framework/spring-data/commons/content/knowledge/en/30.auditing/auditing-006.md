# ReactiveAuditorAware and Data in the Reactor Context

## 1. Goal and scope

In the **Auditing** chapter of the **Spring Data Commons** module, this lesson explains how to supply the identity of the creator or modifier in a reactive flow.

After this lesson, you should be able to:

- Implement `ReactiveAuditorAware<T>` to return the current subscriber's auditor.
- Read data with `Mono.deferContextual` rather than relying on the current thread.
- Place `contextWrite` in the right position so the persistence operation sees the identity.
- Choose a policy when no auditor is present.
- Integrate reactive auditing per store and verify persisted data.

The primary example uses reactive Spring Data MongoDB. The final section shows how to apply the same abstraction to R2DBC. Configuring one store does not automatically enable auditing for another store.

## 2. What data does ReactiveAuditorAware provide?

`ReactiveAuditorAware<T>` is the Spring Data Commons SPI for providing the person or system performing an operation:

```java
public interface ReactiveAuditorAware<T> {

    Mono<T> getCurrentAuditor();
}
```

Per the [ReactiveAuditorAware API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/ReactiveAuditorAware.html), the publisher may emit the current auditor or complete empty if the auditor is considered unknown.

If the implementation is `ReactiveAuditorAware<String>`, the corresponding `@CreatedBy` and `@LastModifiedBy` properties must have a type compatible with `String`.

| Metadata | Meaning |
| --- | --- |
| `@CreatedBy` | Identity associated with creating the entity |
| `@LastModifiedBy` | Identity associated with a modification |
| `@CreatedDate` | Creation timestamp |
| `@LastModifiedDate` | Modification timestamp |

The auditor answers **who performed it**. Timestamp fields have a separate time-provider mechanism. See [Spring Data Commons Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html).

Auditing does not perform authentication or authorization itself. Having an auditor does not mean the operation was authorized; having no auditor does not automatically cause every save operation to fail.

## 3. Why not resolve identity from the thread?

In synchronous applications, some mechanisms store identity in a `ThreadLocal`. In Reactor, an execution flow can switch schedulers, and the same thread can serve multiple asynchronous sequences.

Therefore, you should not build a reactive auditor around the assumption:

```text
currently executing thread
    -> must be the original request's thread
    -> must hold that exact request's user
```

`Reactor Context` is attached to the subscriber in an operator chain. It allows infrastructure components to read contextual data without passing identity into every business method signature.

Distinguish clearly:

| Component | What data does it carry? |
| --- | --- |
| Values inside `Mono<T>` or `Flux<T>` | Business data emitted through the pipeline |
| Reactor Context | Subscriber-scoped contextual data |
| `ThreadLocal` | Thread-bound state |
| Singleton bean field | Shared instance state |

Do not use a `currentUser` field on a singleton in place of per-subscriber context.

Nor does context appear automatically merely because the application receives an HTTP request. An appropriate component must supply the data, such as reactive Spring Security infrastructure or application code setting a verified identity.

## 4. Building an auditor that reads from Reactor Context

The example stores the actor identifier as a string. Context data is wrapped in a record for a clear contract.

### 4.1. Identity and context key

```java
package com.example.reactiveaudit;

import java.util.Objects;

public record AuditIdentity(String actorId) {

    public AuditIdentity {
        Objects.requireNonNull(actorId, "actorId must not be null");

        if (actorId.isBlank()) {
            throw new IllegalArgumentException(
                    "actorId must not be blank");
        }
    }
}
```

The chosen context key is `AuditIdentity.class`; the associated value must be an `AuditIdentity`. Writers and readers must use the exact same key and type contract.

This identity should be constructed from an application-controlled source. Do not take an arbitrary request parameter and treat it as an authenticated actor.

### 4.2. Implementation

```java
package com.example.reactiveaudit;

import org.springframework.data.domain.ReactiveAuditorAware;
import reactor.core.publisher.Mono;

public final class ReactorContextAuditorAware
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return Mono.deferContextual(contextView ->
                Mono.justOrEmpty(
                        contextView.<AuditIdentity>getOrEmpty(
                                AuditIdentity.class))
                    .map(AuditIdentity::actorId));
    }
}
```

Processing flow:

```text
Subscriber begins execution
    -> deferContextual receives ContextView
    -> reads AuditIdentity using the agreed key
    -> emits actorId
    -> auditing infrastructure receives the auditor
```

`deferContextual` reads the context when the publisher is subscribed to, instead of attempting to capture identity when building the pipeline.

When the key is absent, the implementation above returns `Mono.empty()`. That is an "unknown auditor" policy, not a strict policy that rejects write operations.

## 5. contextWrite must wrap the right work

### 5.1. An effective placement

Given a publisher that reads the auditor:

```java
ReactiveAuditorAware<String> auditorAware =
        new ReactorContextAuditorAware();

Mono<String> currentAuditor = auditorAware.getCurrentAuditor()
        .contextWrite(context ->
                context.put(
                        AuditIdentity.class,
                        new AuditIdentity("user-42")));
```

Upon subscription, the expected result is `user-42`.

Reactor Context propagates along the subscription direction from downstream to upstream. Thus, `contextWrite` usually sits after the pipeline segment that needs to read the context in fluent method chaining.

[Adding a Context to a Reactive Sequence](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html) explains immutability, subscriber scope, and the effect of operator placement.

### 5.2. A placement that does not cover the read

```java
Mono<String> missingAuditor = Mono.just("start")
        .contextWrite(context ->
                context.put(
                        AuditIdentity.class,
                        new AuditIdentity("user-42")))
        .flatMap(ignored -> auditorAware.getCurrentAuditor());
```

Without additional context from outside, the auditor lookup inside the subsequent `flatMap` does not see the identity written only for the earlier upstream segment.

With the implementation in section 4, this publisher is expected to complete empty.

One fix is to write the context for the entire work segment:

```java
Mono<String> resolvedAuditor = Mono.just("start")
        .flatMap(ignored -> auditorAware.getCurrentAuditor())
        .contextWrite(context ->
                context.put(
                        AuditIdentity.class,
                        new AuditIdentity("user-42")));
```

### 5.3. One branch's context does not automatically change other branches

Inside `flatMap`, `contextWrite` on an inner publisher is scoped to that branch. This is useful when individual tasks require distinct identities.

Do not assume setting identity for one save automatically updates the context for all subsequent writes in the chain. Wrap the exact operation or workflow segment that should share that identity.

Additionally, `Context.put` returns a new context. When using a lambda, return the new result; calling `put` and returning the old context will not apply the change as intended.

## 6. Integrating with reactive MongoDB auditing

### 6.1. Infrastructure configuration

```java
package com.example.reactiveaudit;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.data.mongodb.config.EnableReactiveMongoAuditing;

@Configuration
@EnableReactiveMongoAuditing(
        auditorAwareRef = "reactorAuditorAware",
        modifyOnCreate = true)
public class ReactiveAuditConfiguration {

    @Bean
    public ReactiveAuditorAware<String> reactorAuditorAware() {
        return new ReactorContextAuditorAware();
    }
}
```

The example assumes the application already has reactive MongoDB connection settings, repository scanning, and matching dependencies configured. Illustrative classes target Java 17 or newer.

`auditorAwareRef` explicitly selects the bean providing the auditor. `modifyOnCreate=true` indicates that new entities are also marked modified upon creation. See [EnableReactiveMongoAuditing API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/config/EnableReactiveMongoAuditing.html).

Registering a `ReactiveAuditorAware` bean does not replace enabling auditing for the store. See also [MongoDB Auditing](https://docs.spring.io/spring-data/mongodb/reference/mongodb/auditing.html).

### 6.2. Entity and repository

```java
package com.example.reactiveaudit;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("audited_notes")
public class AuditedNote {

    @Id
    private String id;

    private String title;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    public AuditedNote() {
    }

    public AuditedNote(String title) {
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public String getLastModifiedBy() {
        return lastModifiedBy;
    }
}
```

```java
package com.example.reactiveaudit;

import org.springframework.data.mongodb.repository.ReactiveMongoRepository;

public interface AuditedNoteRepository
        extends ReactiveMongoRepository<AuditedNote, String> {
}
```

Both auditor fields have type `String`, matching `ReactiveAuditorAware<String>`. There is no need to accept `createdBy` and `lastModifiedBy` from user input in this example.

### 6.3. Created by A, modified by B

The snippet below assumes a `repository` bean is available:

```java
Mono<AuditedNote> workflow =
        Mono.defer(() ->
                repository.save(
                        new AuditedNote("Draft")))
            .contextWrite(context ->
                    context.put(
                            AuditIdentity.class,
                            new AuditIdentity("user-a")))
            .flatMap(note -> {
                note.setTitle("Updated");

                return repository.save(note)
                        .contextWrite(context ->
                                context.put(
                                        AuditIdentity.class,
                                        new AuditIdentity("user-b")));
            });

Mono<AuditedNote> readback = workflow.flatMap(note ->
        repository.findById(note.getId()));
```

`Mono.defer` instantiates a fresh entity for each subscription to the workflow. This avoids accidentally reusing the same mutable object already populated with an ID or audit metadata from a previous subscription.

When subscribed once and all operations succeed, final expectations are:

| Property | Value |
| --- | --- |
| `title` | `Updated` |
| `createdBy` | `user-a` |
| `lastModifiedBy` | `user-b` |

Reading the entity back does not change the modifier to the reader's identity. A write operation's auditor and the data reader are two different concepts.

Expectations also depend on the store accurately distinguishing new vs. existing entities. If you assign IDs manually or customize `isNew`, verify creation vs. modification detection separately.

## 7. When already using reactive Spring Security

If the identity already resides in the reactive security context, you can read directly via `ReactiveSecurityContextHolder` rather than adding another identity key solely to duplicate data.

An alternative implementation:

```java
package com.example.reactiveaudit;

import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

public final class SecurityReactiveAuditorAware
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return ReactiveSecurityContextHolder.getContext()
                .flatMap(securityContext ->
                        Mono.justOrEmpty(
                                securityContext.getAuthentication()))
                .filter(Authentication::isAuthenticated)
                .filter(authentication ->
                        !(authentication
                                instanceof AnonymousAuthenticationToken))
                .map(Authentication::getName)
                .filter(name -> !name.isBlank());
    }
}
```

This is an alternative to the provider in section 4. If you register multiple providers, specify the chosen bean explicitly in the auditing configuration.

Key points to understand:

- `ReactiveSecurityContextHolder` reads the security context from the Reactor Context.
- Do not replace it with imperative calls to `SecurityContextHolder` and expect to always receive the pipeline's identity.
- `isAuthenticated` status must be interpreted alongside your application's authentication model; the example explicitly excludes anonymous tokens.
- `Authentication.getName()` is only appropriate if the application has chosen that value as its audit identifier.

If you need an immutable account ID, map the principal to that ID per your system's contract. Do not assume the principal is always a specific domain class or always a `UserDetails`.

See [ReactiveSecurityContextHolder API](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/core/context/ReactiveSecurityContextHolder.html) and the reactive auditor example in [Commons Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html).

## 8. Choosing a policy when no auditor is present

### 8.1. Accepting the unknown state

The implementation in section 4 completes empty when the context lacks an identity. Under the SPI contract, that is a valid result.

Do not assume every audit field will automatically be set to `null`. For an entity that already has metadata, update behavior still depends on the auditing handler, entity state, and mapping.

In the `ReactiveAuditingHandler` implementation on the 3.5.x branch, an empty auditor is converted into an absent-auditor state so processing continues. See [ReactiveAuditingHandler 3.5.x](https://github.com/spring-projects/spring-data-commons/blob/3.5.x/src/main/java/org/springframework/data/auditing/ReactiveAuditingHandler.java).

If an operation strictly requires an actor, returning `Mono.empty()` alone does not enforce that policy.

### 8.2. Requiring an identity

You can define a provider enforcing a required-auditor policy:

```java
ReactiveAuditorAware<String> requiredAuditor =
        () -> new ReactorContextAuditorAware()
                .getCurrentAuditor()
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                                "Auditor is required")));
```

This is an example of creating an alternative provider, not registering an extra bean without choosing which provider is used.

The error enters the reactive pipeline. Do not swallow it with `onErrorResume` and continue treating the operation as properly audited.

Auditing still does not replace authorization. Permission to perform the operation must be enforced according to application design.

### 8.3. Background jobs use an explicit system identity

A job without an HTTP request can explicitly supply one:

```java
Mono<AuditedNote> jobWrite =
        Mono.defer(() ->
                repository.save(
                        new AuditedNote("Periodic summary")))
            .contextWrite(context ->
                    context.put(
                            AuditIdentity.class,
                            new AuditIdentity("system:scheduled-job")));
```

This differs from automatically defaulting to `system` for every request missing context.

| Situation | Policy decision required |
| --- | --- |
| Authenticated user | Identity from the application's authentication source |
| System-initiated job | Explicitly granted system identity |
| Context lost unexpectedly | Fail fast or handle according to the chosen contract |
| Operation allowed without an actor | Intentionally empty auditor |

Do not use a fallback to mask context-propagation bugs without distinguishing these situations.

## 9. Practices that cause wrong identities

### 9.1. Capturing identity too early

```text
Singleton initialization
    -> reads current user once
    -> retains it for every subsequent write
```

This approach does not reflect the current subscriber's identity.

Even `Mono.defer` does not turn the wrong data source into the right one: deferring a `ThreadLocal` read does not automatically create an identity-propagation contract across schedulers.

### 9.2. Caching the auditor result on a shared publisher

A pattern to avoid:

```java
private final Mono<String> sharedAuditor =
        new ReactorContextAuditorAware()
                .getCurrentAuditor()
                .cache();
```

If this publisher is shared across multiple requests, the result of the first subscription may be replayed to later subscribers. The auditor is no longer read per subscriber context.

The issue here is the scope of caching the result on a shared publisher. Do not generalize that every local cache within a single workflow behaves the same; data scope must be explicitly defined.

### 9.3. Decoupling the write subscription

```java
repository.save(note).subscribe();
```

Such a call inside a service used by another pipeline creates a separate subscription. You cannot assume it inherits the caller's context and error lifecycle.

Return the publisher and compose work with `flatMap`, `then`, or an appropriate operator so the caller manages a single pipeline.

### 9.4. Assuming scheduler switches always lose Reactor Context

Switching schedulers does not automatically lose context in a properly composed Reactor pipeline. That is where it differs from relying on `ThreadLocal`.

When an auditor is missing, first inspect `contextWrite` placement, detached subscriptions, and integration boundaries. Do not simply add `publishOn` or `subscribeOn` trying to work around identity bugs.

## 10. Testing the provider and persistence path separately

### 10.1. Testing the auditor publisher

The following test examples use JUnit Jupiter and `reactor-test`. They test context behavior without needing a database.

```java
package com.example.reactiveaudit;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorContextAuditorAwareTest {

    private final ReactorContextAuditorAware auditorAware =
            new ReactorContextAuditorAware();

    @Test
    void resolvesIdentityForEachSubscription() {
        Mono<String> source = auditorAware.getCurrentAuditor();

        StepVerifier.create(
                source.contextWrite(context ->
                        context.put(
                                AuditIdentity.class,
                                new AuditIdentity("user-a"))))
                .expectNext("user-a")
                .verifyComplete();

        StepVerifier.create(
                source.contextWrite(context ->
                        context.put(
                                AuditIdentity.class,
                                new AuditIdentity("user-b"))))
                .expectNext("user-b")
                .verifyComplete();

        StepVerifier.create(source)
                .verifyComplete();
    }

    @Test
    void contextMustCoverTheOperationThatReadsIt() {
        Mono<String> wrongScope = Mono.just("start")
                .contextWrite(context ->
                        context.put(
                                AuditIdentity.class,
                                new AuditIdentity("user-a")))
                .flatMap(ignored ->
                        auditorAware.getCurrentAuditor());

        StepVerifier.create(wrongScope)
                .verifyComplete();

        Mono<String> correctScope = Mono.just("start")
                .flatMap(ignored ->
                        auditorAware.getCurrentAuditor())
                .contextWrite(context ->
                        context.put(
                                AuditIdentity.class,
                                new AuditIdentity("user-a")));

        StepVerifier.create(correctScope)
                .expectNext("user-a")
                .verifyComplete();
    }
}
```

The same `source` publisher in the first test is subscribed to with different contexts. Because it reads context per subscription and does not cache a shared result, each subscriber receives its own result.

`StepVerifier` executes the test when terminal methods such as `verifyComplete` are called. See [Reactor Testing](https://projectreactor.io/docs/core/release/reference/testing.html).

### 10.2. Testing store auditing integration

A properly working provider does not prove entities are persisted with audit metadata.

For the workflow in section 6, verify:

1. Create a new entity with `user-a`.
2. Verify creation and modification metadata align with `modifyOnCreate`.
3. Modify the entity that already has an ID with `user-b`.
4. Read back from the store.
5. Verify `createdBy` remains `user-a` and `lastModifiedBy` is `user-b`.
6. Test the missing-context case according to your chosen policy.
7. Run independent workflows with distinct identities and verify auditors do not leak across them.

Do not share a single mutable entity across multiple concurrent subscriptions in tests. Doing so introduces shared-object bugs unrelated to Reactor Context.

## 11. Applying to R2DBC and write-path limits

For R2DBC, the module provides its own annotation to enable auditing:

```java
import org.springframework.data.r2dbc.config.EnableR2dbcAuditing;

@EnableR2dbcAuditing(auditorAwareRef = "reactorAuditorAware")
```

This is an illustrative annotation/import for the corresponding R2DBC configuration. Do not drop this annotation into a MongoDB-only application and expect auditing for a relational database as well.

The `ReactiveAuditorAware<String>` provider can be reused if the audit fields and identity source share the same contract. Models, mappings, schemas, and store infrastructure still must be configured separately. See [R2DBC Auditing](https://docs.spring.io/spring-data/relational/reference/r2dbc/auditing.html).

Reactor Context supplies data only to processing paths that consult it. It does not make a modifying query, native SQL, or direct driver API participate in entity auditing callbacks.

If an update path bypasses store auditing, handle metadata explicitly in that path's design. Do not blame the context just because an API never triggers auditing in the first place.

Additionally, actor ID, tenant ID, and correlation ID serve different roles. Storing the modifier does not establish tenant scoping; storing a correlation ID does not create a complete change history.

## 12. Link-by-link troubleshooting

| Symptom | What to check |
| --- | --- |
| `getCurrentAuditor` completes empty | Context key, `contextWrite` placement, and identity policy |
| Auditor passes unit tests, but fields remain empty | Auditing configuration, selected bean, annotations, and mapping |
| `createdBy` is not populated as expected | Whether the store accurately detects the entity as new |
| Later request gets the earlier request's auditor | Shared field, cached publisher, or shared mutable object |
| Only reactive APIs lack auditing | Whether `ReactiveAuditorAware` and reactive store configuration are used |
| Context exists in controller, missing at write time | Detached subscription or context scope does not cover the operation |
| Background job lacks a user | Whether the job was given an explicit system identity |
| Reading back does not change `lastModifiedBy` | This may be expected: reading is not modifying |
| Auditor lookup recurses infinitely | Whether the provider triggers an audited save on the entity being audited |

If you must look up the auditor from a service or database, keep the lookup inside a non-blocking publisher. Avoid calling an audited save operation from inside the provider itself while resolving the auditor, as that can create an infinite dependency loop.

In most cases, return an appropriate identifier already present in the context rather than loading an entire user entity solely to record the actor ID.

## 13. Hands-on exercise

Practice with a chosen reactive store:

1. Create an immutable identity type and agree on a context key.
2. Implement a provider using `deferContextual`.
3. Enable auditing for the right module and select the bean explicitly.
4. Create as A, modify as B, and read back the audit data.
5. Test both correct and misplaced `contextWrite` scopes.
6. Test two subscribers with different identities sharing one context-reading publisher.
7. Choose explicit policies for requests missing identity and for system jobs.
8. If using reactive Spring Security, compare reading the security context directly versus using a custom application identity.

The exercise succeeds when you can trace **the identity source**, **subscriber scope**, **when context is read**, **which provider auditing uses**, and **the metadata actually persisted**, while also explaining behavior when the context contains no auditor.
