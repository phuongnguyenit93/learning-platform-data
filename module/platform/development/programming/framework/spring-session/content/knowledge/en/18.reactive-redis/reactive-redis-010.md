# Verifying Actual Persistence Before Another Request Reads the Session

In a Spring WebFlux application using Spring Session Redis, session saving is asynchronous. Calling a method that returns a Reactor Publisher does not mean data has already been written to Redis. The application must ensure the save publisher is included in the reactive chain and that the chain advances to the subsequent read step only after the write completes.

This matters especially when a business flow updates a `WebSession` and then needs to read it back, when two sequential requests share a cookie, or when multiple Spring instances access the same Redis deployment. If code discards the publisher, calls `subscribe` standalone and returns a response, or reads the session from a replica that has not caught up yet, the next request can observe stale state.

This lesson explains read-after-write in reactive Redis, how to coordinate `Mono`/`Flux` to await save completion, the role of the WebFlux response lifecycle, the difference between write confirmation on a primary and replication to replicas, and how to test actual persistence without blocking the event loop.

## 1. Why Confirm That the Save Operation Has Completed?

Reactive APIs typically return a Publisher such as `Mono` or `Flux`. A Publisher describes work that will execute when subscribed to. It does not necessarily run at the exact moment the method is invoked.

Example:

```java
Mono<Void> saveResult = session.save();
```

This line only obtains a Publisher representing the save operation. If nothing subscribes to it or composes it into a subscribed chain, the operation may never run.

In a WebFlux application, the framework subscribes to the Publisher returned from a controller or handler. Therefore, return the chain representing all work that must finish. Do not create a detached subscription and return a response before knowing whether the write succeeded.

A read-after-write flow typically follows this order:

1. Load the session.
2. Update one or more attributes.
3. Save the session.
4. Wait for the save Publisher to complete.
5. Re-read the session from the repository or run the next step requiring the new data.

```mermaid
flowchart TD
    A[Read session] --> B[Update attributes]
    B --> C[Perform save]
    C --> D{Save Publisher complete?}
    D -->|No| E[Wait for completion signal]
    E --> D
    D -->|Yes| F[Read back or process next step]
    F --> G[Return result]
```

If the read step executes before the write completes, the application may read a stale version. In reactive flows, express this ordering using operators such as `flatMap`, `then`, or `concatMap`, depending on inputs and dependencies.

## 2. Reactive Redis Sessions and Repository

In WebFlux, Spring Session provides reactive abstractions so applications work with `WebSession`. The Redis integration stores sessions in Redis and returns Publishers for read, save, and delete operations.

At the repository level, the reactive contract typically provides operations like these:

| Operation | Meaning |
| --- | --- |
| `createSession()` | Creates a new session, returning a Publisher containing the session |
| `findById(id)` | Loads a session by session ID, returning a `Mono` that completes empty if not found or expired |
| `save(session)` | Saves session state and completes with `Mono<Void>` |
| `deleteById(id)` | Deletes a session and completes with `Mono<Void>` |

With the WebFlux API, controllers normally work with `WebSession` instead of calling the repository directly. `WebSession` is Spring WebFlux's abstraction; Spring Session integrates the repository to store state on the server side.

Controller example:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
public class PreferenceController {

    @PostMapping("/preferences/theme")
    public Mono<ResponseEntity<Void>> updateTheme(WebSession session) {
        session.getAttributes().put("theme", "dark");

        return session.save()
                .thenReturn(ResponseEntity.noContent().build());
    }
}
```

The Publisher from `session.save()` is chained with `thenReturn`. The response is emitted only after the save operation completes successfully. If save emits an error, the error continues along the reactive chain and the framework handles it via the application's error handling.

In standard applications, WebFlux/Spring Session already coordinates saving `WebSession` within the response lifecycle. Calling `save` explicitly is only necessary when code must wait for persistence at a specific point before moving to the next step. Avoid redundant saves.

## 3. A Reactor Publisher Is a Description of Work, Not an Immediate Result

Reactor Publishers are typically lazy: work starts upon subscription. Distinguish three situations:

```java
// 1. Creating a Publisher and discarding it: no guarantee the Redis command executes.
session.save();

// 2. Subscribing independently: work may run, but it is not coordinated
// with response emission or subsequent request steps.
session.save().subscribe();

// 3. Chaining into the pipeline: the framework manages subscription and completion order.
return session.save().thenReturn("saved");
```

The third approach is appropriate in reactive controllers or handlers. Avoid calling `subscribe()` manually in request-handling code because:

- The request may finish before saving completes.
- Errors from the save operation no longer flow through the Publisher returned by the controller.
- Request cancellation and timeouts are not coordinated with the detached subscription.
- Ordering becomes hard to guarantee when the next request needs to read the new state.
- Unintended duplicate subscriptions may occur if the method is invoked multiple times.

Never use `block()` to wait for a save in WebFlux. Blocking can occupy an event-loop thread, reducing request throughput and causing stalls under higher load. Express dependencies with reactive operators instead.

## 4. Use `then` to Wait for a Write Before Reading

When a save Publisher only signals completion without emitting a value, `then` is the right operator to start another operation after the save completes.

Example using the reactive repository:

```java
public Mono<Session> updateAndReload(String sessionId) {
    return sessionRepository.findById(sessionId)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Session not found")))
            .flatMap(session -> {
                session.setAttribute("workflowStep", "confirmed");

                return sessionRepository.save(session)
                        .then(sessionRepository.findById(sessionId));
            });
}
```

This flow calls `findById` the second time only after `save` finishes. If save fails, the re-read step does not run and the error propagates downstream to the subscriber.

With `WebSession`:

```java
public Mono<String> updateThenRead(WebSession session) {
    session.getAttributes().put("workflowStep", "confirmed");

    return session.save()
            .then(Mono.defer(() ->
                    Mono.just((String) session.getAttribute("workflowStep"))));
}
```

In this example, reading the attribute from the same `WebSession` object does not verify that Redis persisted the data. It only reads the object already in request memory. To verify actual persisted state, reload through the repository or issue a new request via the session store after save completes.

This distinction is critical: reading back from an object held in the heap proves only that code mutated the object; it does not prove Redis received the data.

## 5. Use `flatMap` When the Next Step Needs a Value from the Previous Step

`flatMap` fits when the next step depends on a value emitted by the preceding Publisher. For instance, creating a new session, setting an attribute, saving, and then emitting the session ID:

```java
public Mono<String> createWorkflowSession() {
    return sessionRepository.createSession()
            .flatMap(session -> {
                session.setAttribute("workflow", "checkout");
                String id = session.getId();

                return sessionRepository.save(session)
                        .thenReturn(id);
            });
}
```

The ID is emitted only after `save` completes. If you need to read the data back, chain another step:

```java
public Mono<Session> createAndVerify() {
    return sessionRepository.createSession()
            .flatMap(session -> {
                session.setAttribute("workflow", "checkout");
                String id = session.getId();

                return sessionRepository.save(session)
                        .then(sessionRepository.findById(id));
            });
}
```

Do not replace this with `map` if the inner lambda returns a Publisher. `map` produces a nested Publisher such as `Mono<Mono<Session>>` instead of flattening and sequencing the operations. Use `flatMap` to chain an asynchronous operation that depends on a prior value.

## 6. Sequence Multiple Ordered Operations with `concatMap`

When saving multiple sessions sequentially or executing dependent write steps in order, `concatMap` preserves sequential ordering. For example, an admin task updating a list of sessions by ID:

```java
public Mono<Void> updateSessions(Flux<String> sessionIds) {
    return sessionIds.concatMap(id ->
            sessionRepository.findById(id)
                    .flatMap(session -> {
                        session.setAttribute("reviewed", true);
                        return sessionRepository.save(session);
                    })
    ).then();
}
```

`concatMap` waits for the current element's Publisher to finish before processing the next element. This helps when bounding concurrency or preserving order.

By contrast, `flatMap` on a `Flux` can run multiple Publishers concurrently. When operations are independent, that can boost throughput; when they touch the same session or depend on order, concurrency can introduce race conditions. Never use `Mono.when` or concurrent `flatMap` for a read-save-read sequence where a later step must observe an earlier step's result.

## 7. Response Lifecycle in WebFlux

With Spring Session WebFlux, sessions are saved during the reactive response lifecycle. When a request finishes, WebFlux coordinates saving the session and updating the session cookie before committing the response per the integration mechanism.

This means a typical controller just mutates `WebSession` and returns the response Publisher:

```java
@PostMapping("/cart/select")
public Mono<ResponseEntity<Void>> selectCart(WebSession session) {
    session.getAttributes().put("selectedCart", "cart-42");
    return Mono.just(ResponseEntity.noContent().build());
}
```

The framework takes care of saving the session during the request lifecycle. However, if code launches background tasks or emits responses from a detached chain, you cannot assume the session is already saved. Include the save operation in the chain that the response depends on.

Example handler needing confirmation of save before returning a response:

```java
public Mono<ServerResponse> confirm(ServerRequest request) {
    return request.session()
            .flatMap(session -> {
                session.getAttributes().put("confirmed", true);
                return session.save()
                        .then(ServerResponse.ok().bodyValue("confirmed"));
            });
}
```

Do not call `save` manually if the framework already performs the same save in its lifecycle and there is no specific need to control an earlier completion boundary. Duplicate saves add extra Redis commands and increase latency.

## 8. Read-After-Write When Multiple Requests Share a Session

Once the save Publisher completes, a subsequent read from the same Redis primary can normally observe changes acknowledged by the primary. However, several scenarios must be distinguished:

### 8.1. The Next Request Starts After the Response Completes

If the first request sends its response only after session saving finishes, the next request carrying the new cookie starts after the write. When reading from the same primary, the repository can read the newly saved state.

### 8.2. Two Requests Run Concurrently

A browser can send multiple requests in parallel, such as two tabs updating the session at the same time. Request B may load the session before request A finishes saving. Request A's subsequent save completion does not alter the object B already loaded earlier.

Example:

1. A and B both read the older version of the session.
2. A sets the `step` attribute to `paid`.
3. B sets the same attribute to `cancelled`.
4. A finishes saving.
5. B saves afterward from its stale snapshot.

The final value may become `cancelled`. Waiting for A's save completion does not stop B from writing an older snapshot afterward. Read-after-write does not serialize all requests or solve lost updates.

If business logic requires serialized updates, use per-user/per-session coordination, version checks, atomic operations, or an appropriate transactional data store. Do not assume requests sharing a session ID are automatically processed one at a time.

### 8.3. Reads Routed Through Another Instance

Multiple Spring instances can share the same Redis deployment. When request B hits another instance, both instances must share the same Redis deployment, namespace, serializer, and session configuration. If instance B reads from a replica, replication lag must be considered.

## 9. Primary, Replicas, and Limits of Read-After-Write

Redis replication is typically asynchronous. A write acknowledged by the primary does not mean every replica has received that data yet. If an application is configured to read from replicas, a read immediately following a save can observe stale state for a period of time.

Distinguish three checkpoints:

| Checkpoint | What Is Confirmed | What Is Not Guaranteed |
| --- | --- | --- |
| Save Publisher completes | Operations awaited by the repository finished per the repository/connection contract | Replicas received the data; data is durably flushed to disk |
| Primary re-reads after save | Primary returns state reflecting command execution order | Other replicas hold the exact same state immediately |
| Replica re-reads | Replica returns its state as of read time | Replica has caught up to the latest write if replication lags |

If read-your-writes is required for sessions, ensure reads after saves route to the primary or use a consistency policy compatible with your Redis client/topology. Do not enable replica reads for sessions without evaluating stale-read risks.

Even when reading from the primary, save completion confirmation is not an absolute durability guarantee. RDB/AOF persistence, replication acknowledgments, failover policies, and Redis configuration determine crash recovery. If the primary fails right after acknowledging a write but before a replica receives it, some configurations can lose the most recent write on failover.

For sessions, that risk level is usually acceptable under a re-login policy. If business data must never be lost, do not use sessions as the sole storage source.

## 10. Do Not Read Back from an In-Memory Object to Conclude Redis Saved It

The following example does not verify persistence:

```java
session.getAttributes().put("status", "ready");
String status = (String) session.getAttribute("status");
```

The returned value reflects only the current `WebSession` object. It does not prove:

- Redis received the write.
- The server acknowledged the write.
- Another application instance can read the value.
- Replicas received the change.
- The session is still valid under its TTL.

To verify persisted data, use the repository or an independent request loading the session from the store after save completes. In integration tests, read using the same session ID via another client/repository or call a GET endpoint on a different application instance.

Example verifying via the repository:

```java
public Mono<String> saveAndReadStatus(String id) {
    return sessionRepository.findById(id)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Session not found")))
            .flatMap(session -> {
                session.setAttribute("status", "ready");

                return sessionRepository.save(session)
                        .then(sessionRepository.findById(id));
            })
            .map(session -> (String) session.getAttribute("status"));
}
```

This example verifies the repository returns the new value after save along the same read path. To verify read-after-write across two instances or primary/replica, configure the corresponding test topology rather than relying on a single mocked repository.

## 11. Handling Save Errors and Retries

When Redis is unavailable, the save Publisher can terminate with a connection, timeout, or serialization error. If the response depends on the updated session state, do not ignore the error and return success.

Example:

```java
return session.save()
        .then(ServerResponse.ok().bodyValue("saved"))
        .onErrorResume(error -> {
            log.warn("Could not persist session update, requestId={}", requestId);
            return ServerResponse.status(503).bodyValue("Session store unavailable");
        });
```

In this example, an error response is emitted if saving fails. The log records only an independent request ID; never log session IDs, cookies, or session attributes.

Retries should apply only to recoverable transient errors, with bounded attempts and backoff. Example:

```java
return session.save()
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                .filter(this::isTransientRedisFailure));
```

Implement helper names and exception classification according to your actual client/driver. Do not retry every exception; serialization errors, malformed data, or invalid configurations are rarely solved by retrying.

If Redis executed a write but the client lost the connection before receiving the acknowledgment, the application may not know whether the operation succeeded. When retrying, consider idempotency. Overwriting the same attribute value is generally safer to retry than an increment or side-effect-producing action. Never rely on retries as an exactly-once guarantee.

## 12. TTL and Re-Reading Sessions

A session can be saved successfully yet expire before the next request reads it if the idle timeout is too short or a test waits too long. When debugging read-after-write failures, isolate the cause:

- The write did not complete or errored.
- The write completed, but the session already expired.
- Wrong session ID or cookie was not sent.
- Request read from the wrong namespace or Redis deployment.
- Read routed to a lagging replica.
- Incompatible serialization prevented the repository from restoring attributes.

Do not use an internal key's TTL as your sole check. Spring Session may manage multiple keys and expiration metadata depending on repository/version. Use repository APIs to verify the session exists and holds expected attributes.

In tests, set timeouts long enough to complete write/read chains; use short timeouts only when testing expiration itself. Never run Redis commands scanning the entire keyspace in production to locate a session.

## 13. Testing with `StepVerifier`

With reactive repositories, `StepVerifier` lets you assert that Publishers emit values or complete in the expected order.

```java
StepVerifier.create(saveAndReadStatus(sessionId))
        .expectNext("ready")
        .verifyComplete();
```

This test must use a repository configured against real test Redis if the goal is to verify Redis persistence. With a mocked repository, the test verifies only how code composes Publishers, not that Redis commands actually ran.

An integration test should:

1. Start an isolated Redis instance for testing, e.g., using Testcontainers.
2. Initialize the reactive application/repository with the proper Redis connection factory.
3. Create a session and save a marker.
4. Await save Publisher completion via `StepVerifier`.
5. Perform an independent `find` to re-read the session.
6. Confirm the marker matches and TTL is positive via appropriate APIs/diagnostics.
7. Repeat through another application instance if verifying session sharing.
8. If production uses replica reads, test with a primary/replica topology and determine acceptable lag.

Avoid long `Thread.sleep` calls in unit tests. For eventual consistency on replicas, use bounded polling with an explicit overall timeout. Never turn a test into an unbounded loop waiting for replica synchronization.

## 14. Testing Sequential and Concurrent Requests

A realistic HTTP test can expose two endpoints:

- `POST` updates a session attribute and returns a response only after lifecycle saving finishes.
- `GET` reads that attribute using the same session cookie.

Workflow:

1. Send `POST` to instance A.
2. Wait for the response to complete and capture the session cookie if it is a new session.
3. Send `GET` to instance B with that cookie.
4. Confirm B reads the new value from Redis.
5. Repeat with sticky sessions disabled to verify requests actually reach different instances.

Then write a separate test for two concurrent requests:

1. A and B both load the session before either saves.
2. Each request updates the same attribute or two different attributes.
3. Coordinate save order using a latch/test hook.
4. Confirm the application handles lost updates according to design.

Do not conclude read-after-write holds for all concurrent flows just because sequential tests pass. Sequential tests and concurrent tests validate two different properties.

## 15. Observing Performance and Write State

To diagnose session read-after-write behavior, monitor:

- Save Publisher completion time.
- Session read latency and session miss rate.
- Redis command latency, timeouts, and connection errors.
- Retry counts and retry success rates.
- Stale-read rates if the application has business metrics capable of detecting them.
- Replication lag when reading from replicas.
- Session size and serialized attribute counts.

Attach correlation IDs to requests and spans to link events across instance A, instance B, and Redis. Never place session IDs, cookies, or session attributes in logs, trace baggage, or metric labels.

If save latency climbs, inspect the Redis network, connection pool, command queue, serialization, and server load. Do not add detached `subscribe` or `block` calls to “make sure” writes finish; that usually masks root causes and stalls the reactive runtime.

## 16. Common Mistakes

- **Creating a Publisher and discarding it:** the save operation may never be subscribed to and thus never run.
- **Calling `subscribe` separately and returning a response:** the response does not wait for save and errors escape the request chain.
- **Calling `block` in WebFlux:** can block the event loop and degrade throughput.
- **Using `map` instead of `flatMap` for nested Publishers:** read/write steps fail to flatten in the intended order.
- **Re-reading the same `WebSession` object:** checks only current heap memory, not data saved in Redis.
- **Using `Mono.when` for dependent read-after-write:** both operations may run concurrently rather than read-after-write.
- **Assuming save completion means replicas are updated:** Redis replication is usually asynchronous.
- **Assuming save completion prevents stale overwrites:** concurrent requests can still overwrite with older snapshots afterward.
- **Swallowing save errors and returning success:** clients believe updates were saved even though the repository failed.
- **Infinite retries or retrying non-transient errors:** increases load and can repeat side effects.
- **Testing only with mocks:** fails to verify serialization, Redis commands, TTLs, or real read paths.

## 17. Implementation Checklist

Before releasing, verify:

- [ ] Session save Publishers are composed into reactive chains subscribed to by the framework.
- [ ] No detached `subscribe` or `block` calls exist in WebFlux controllers/services.
- [ ] Dependent read steps are chained after saves with `then`/`flatMap`/`concatMap` as appropriate.
- [ ] In-memory object reads are clearly distinguished from repository re-reads.
- [ ] The response lifecycle completes only after required session persistence finishes per integration.
- [ ] Instances share the same Redis deployment, namespace, and serialization config.
- [ ] Read-after-write queries route to the primary when immediate write visibility is required.
- [ ] Replication lag and Redis durability limits are understood.
- [ ] Both sequential requests and concurrent requests are tested.
- [ ] Retries are bounded, limited to transient errors, and never mask save failures.
- [ ] Logs/traces contain no session IDs, cookies, or session attributes.

## 18. Knowledge Self-Check

You have mastered this material if you can explain:

- Why calling `session.save()` does not guarantee the operation has already executed?
- Why detached `subscribe` and `block` do not fit WebFlux request flows?
- When to use `then`, `flatMap`, and `concatMap` to guarantee ordering?
- Why reading back from the same `WebSession` object does not prove Redis persisted the data?
- How WebFlux's response lifecycle coordinates saving `WebSession`?
- Why a request reading from a Redis replica can see stale data even after the save Publisher completed?
- Why save completion does not prevent concurrent requests from overwriting newer state?
- Which tests are needed to verify read-after-write across multiple instances?

Read-after-write in reactive applications starts with accurately expressing dependencies in Publisher chains. Wait for save operations to complete before reading again, use the repository or independent requests to verify real persistence, and define primary/replica read routing clearly. That guarantees ordering within a single reactive flow; it does not automatically create transactions, lock sessions, or resolve conflicts when multiple concurrent requests update the same session.
