# ReactiveSessionRepository and the Asynchronous Contract

Spring Session provides an abstraction for applications to manage user sessions via a repository. In Servlet applications, application code typically interacts with `HttpSession` and a synchronous `SessionRepository`. In reactive applications using Spring WebFlux, the corresponding layer is `WebSession` and the repository has an asynchronous contract: `ReactiveSessionRepository`.

`ReactiveSessionRepository` describes how to create, find, save, and delete a session using Reactor `Mono`. This contract lets WebFlux compose session operations with other I/O operations without blocking the event loop while waiting on the data store. When running multiple instances, all instances can share a reactive repository backed by a shared store, such as Redis accessed through a reactive client.

Crucially, `ReactiveSessionRepository` only defines how the application communicates with the session store. It does not magically turn a synchronous data store into a reactive one, nor does it provide business transactions or serialize all concurrent session updates on its own.

## 1. Distinguishing Servlet API and Reactive API

Both models share the same goal but belong to two different web stacks:

| Component | Servlet Application | WebFlux Reactive Application |
|---|---|---|
| Web-layer session API | `HttpSession` | `WebSession` |
| Repository | `SessionRepository<S>` | `ReactiveSessionRepository<S>` |
| Repository operation return type | Direct value or `void` | `Mono<S>` or `Mono<Void>` |
| I/O model | Typically synchronous, may use a thread per request | Publisher composition, avoids blocking the event loop |
| Integration mechanism | Spring Session Servlet filter | WebFlux `WebSessionManager` and session store |

Do not treat `HttpSession` as a WebFlux controller API. Reactive controllers typically accept `WebSession`; the framework manages finding the session, starting a session, saving changes, and ending the session across the request lifecycle. `ReactiveSessionRepository` sits beneath that integration layer, responsible for persisting session objects.

High-level diagram:

```mermaid
flowchart TD
    C[Browser and session cookie] --> W[WebFlux WebSessionManager]
    W --> S[WebSession]
    S --> R[ReactiveSessionRepository]
    R --> D[(Shared reactive data store)]
    D --> R
    R --> S
    S --> W
    W --> C
```

When a request arrives, the session management layer extracts the session ID from the cookie, asks the repository to look up data, and builds a `WebSession` for the request. When the request completes, changes needing persistence are translated into repository operations. Cookie name, security flags, and cookie issuance are configured at the appropriate web/session layer; the repository is not where HTTP cookies are created.

## 2. The ReactiveSessionRepository Contract

The core interface has the following generic shape:

```java
public interface ReactiveSessionRepository<S extends Session> {

    Mono<S> createSession();

    Mono<Void> save(S session);

    Mono<S> findById(String id);

    Mono<Void> deleteById(String id);
}
```

`S` is the concrete session type implementing the `Session` contract. `Mono` represents a result that can emit at most one item, complete without emitting an item, or terminate with an error. The four methods have distinct responsibilities:

| Method | Meaning | How to Interpret the Result |
|---|---|---|
| `createSession()` | Creates a new session object with an identifier and initial lifecycle info | `Mono<S>` emits the new session; creating the object does not mean it is durably saved yet |
| `save(session)` | Writes session state to the store or updates existing state | `Mono<Void>` completes when the save finishes according to the repository's guarantees |
| `findById(id)` | Looks up a session by identifier | Emits the session if found and valid; `Mono.empty()` if no matching session exists |
| `deleteById(id)` | Deletes a session by identifier | `Mono<Void>` signals when deletion completes or emits an error if the operation fails |

Normally, `createSession()` constructs the object in memory and returns it; the application or integration layer then sets attributes and calls `save`. Therefore, never assume a newly created session exists in the store until the save pipeline completes.

When `findById` does not find a session, it is represented by `Mono.empty()`, not by emitting a `null` element. If the data store is unreachable, data cannot be deserialized, or an I/O error occurs, the publisher should terminate with `onError`. These two cases have different meanings: a non-existent session is an expected business state; a store failure is an operational incident that must be handled and observed separately.

`save` and `deleteById` return `Mono<Void>` because the primary outcome is operation completion. Neither publisher emits a session object. To pass along data already present in the chain, use operators such as `thenReturn` or `then`.

## 3. Lifecycle and Data Inside a Session

A `Session` object carries the data needed to maintain a session, including:

- Session identifier.
- Creation timestamp and last accessed timestamp.
- Maximum inactivity interval (`maxInactiveInterval`).
- Attributes as name–value pairs.
- Expiration status and attribute-modification operations.

For example, a session might store `app.user.context`, `app.cart.id`, or the state of a multi-step workflow. Data should be small, stably typed, and compatible with the repository's serializer. For large business data or data that must outlive the session, store it in a business repository and keep only a reference ID in the session.

The repository must coordinate with the session lifecycle:

1. On creation, assign a suitable identifier and set initial timestamp metadata.
2. On save, persist attributes together with expiration metadata according to session policy.
3. On lookup, never return an expired session as though it were still valid.
4. On deletion, remove session data and any auxiliary data managed by the implementation.
5. On extension, update storage expiration according to `maxInactiveInterval` and access-time refresh policy.

Session-layer expiration time and physical data cleanup time in the store may not coincide. For example, Redis may automatically evict keys by TTL after a period; other repositories may rely on cleanup jobs. Applications should not rely on physical data disappearing at the exact moment of expiration to make access control decisions. The repository and session management layer must validate eligibility before using a session.

## 4. Composing Repository Operations with Reactor

With the reactive API, each operation is expressed inside a publisher chain. The example below demonstrates a service creating a new session, saving a cart ID, and returning the ID once saved successfully:

```java
import org.springframework.session.MapSession;
import org.springframework.session.ReactiveSessionRepository;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveCartSessionService {

    private static final String CART_ID = "app.cart.id";

    private final ReactiveSessionRepository<MapSession> sessions;

    public ReactiveCartSessionService(
            ReactiveSessionRepository<MapSession> sessions) {
        this.sessions = sessions;
    }

    public Mono<String> createCartSession(String cartId) {
        return sessions.createSession()
                .flatMap(session -> {
                    session.setAttribute(CART_ID, cartId);
                    return sessions.save(session)
                            .thenReturn(session.getId());
                });
    }

    public Mono<String> updateCartSession(
            String sessionId, String cartId) {
        return sessions.findById(sessionId)
                .switchIfEmpty(Mono.error(
                        new IllegalArgumentException("Session does not exist")))
                .flatMap(session -> {
                    session.setAttribute(CART_ID, cartId);
                    return sessions.save(session)
                            .thenReturn(session.getId());
                });
    }

    public Mono<Void> deleteSession(String sessionId) {
        return sessions.deleteById(sessionId);
    }
}
```

This example uses `MapSession` to illustrate the session type; application configuration must provide a `ReactiveSessionRepository` bean with the matching generic type. `MapSession` and map-backed repositories suit testing or simple in-memory environments. To share sessions across multiple instances, use an implementation connecting to a shared store.

In `createCartSession`, `flatMap` receives the session emitted by `createSession`, adds an attribute, and chains `save`. `thenReturn` emits the ID only after the save publisher completes. If saving fails, the publisher terminates with an error and the ID is not emitted as though session creation succeeded.

In `updateCartSession`, `switchIfEmpty` turns the session-not-found case into a business error. When the repository emits a connection or deserialization error, that error propagates through the chain instead of being mistaken for a missing session.

## 5. Mono Is an Asynchronous Contract, Not an Available Value

When a method returns `Mono<S>`, the caller receives a description of a future result, not a synchronously fetched session. This shapes how code is written:

- Use `map` to transform an emitted value without creating a new publisher.
- Use `flatMap` when the next step also returns a `Mono` or another publisher.
- Use `then` when you only care that the previous operation completed before running the next one.
- Use `thenReturn(value)` when you want to emit a fixed value after the prior operation completes.
- Use `switchIfEmpty` to define behavior when a publisher completes without emitting an item.
- Use `onErrorResume` or `onErrorMap` to handle or translate errors by specific error type.

Example:

```java
public Mono<SessionView> getSessionView(String id) {
    return sessions.findById(id)
            .map(session -> new SessionView(
                    session.getId(),
                    session.getLastAccessedTime(),
                    session.getMaxInactiveInterval()));
}
```

The code above does not execute the read at the moment the method is invoked. With cold publishers common in reactive data access APIs, the operation begins upon subscription. However, cold vs. hot semantics are properties of a specific publisher; do not assume an implementation's behavior unless its documentation guarantees it.

In a WebFlux controller, return the publisher to the framework so it manages subscription and writes the response. Do not manually call `subscribe()` inside a controller or service to fire off an operation and return immediately. Doing so detaches persistence from the request lifecycle, hides errors from the caller, and risks returning a response before data is saved.

Do not call `block()` on the WebFlux event loop to wait on the repository. `block()` turns the reactive pipeline into a synchronous wait, risking stalling threads serving many requests. If you must integrate a blocking API, isolate that call off the event loop and treat it as a blocking boundary with explicit operational cost.

## 6. Integrating with WebSession in WebFlux

At the controller layer, applications typically work with `WebSession` instead of calling the repository directly. Example:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
public class CartController {

    private static final String CART_ID = "app.cart.id";

    @PostMapping("/cart/session")
    public Mono<String> rememberCart(
            @RequestParam String cartId,
            WebSession session) {
        session.getAttributes().put(CART_ID, cartId);
        return Mono.just(session.getId());
    }
}
```

This example illustrates working with `WebSession` attributes; the application still needs to validate cart ownership and input values. WebFlux's session management layer coordinates with the session store to save changes across the request lifecycle. You do not need to call `ReactiveSessionRepository.save` directly in controllers if the application uses standard `WebSession` integration.

When configuring a repository manually, register the reactive implementation and enable the Spring Session integration configuration matching your Spring Session version. `WebSessionManager` uses the session store to load and save `WebSession`. Configuration must be consistent across all instances: same data store, compatible serializer, cookie name, and appropriate expiration policy.

Do not confuse `WebSession` with `HttpSession`: these two types belong to two different web APIs. If an application needs to call a synchronous service or Servlet library from WebFlux, evaluate the blocking boundary and never pass `HttpSession` directly into a reactive pipeline.

## 7. Choosing an Implementation and Data Store

`ReactiveSessionRepository` is the contract; the implementation determines where data is stored and whether I/O is genuinely non-blocking.

| Option | Characteristics | When Suitable |
|---|---|---|
| In-memory map repository | Data stays inside the process, is lost on shutdown, and is not shared across instances | Testing, demos, or simple environments |
| Reactive Redis repository | Can use a shared Redis store and reactive client; supports sharing sessions across multiple instances | WebFlux applications needing distributed session storage and reactive I/O |
| Custom repository implementation | Defines custom mapping from session to store and upholds the `Mono` contract | When using another reactive data store or custom persistence requirements |

Standard Spring Session JDBC provides a synchronous repository for the Servlet stack. Do not assume simply wrapping JDBC calls in a `Mono` creates a non-blocking repository. If you are forced to invoke blocking JDBC from a reactive application, you can isolate the call on a scheduler meant for blocking work, yet the I/O remains blocking and requires load limits, timeouts, connection pool sizing, and backpressure at that boundary. When end-to-end reactive behavior is required, choose a genuinely reactive store and driver, or implement the repository on a truly reactive storage API.

When choosing an implementation, check at least the following:

- Does the repository use a non-blocking client and driver for I/O operations?
- How are session IDs generated and protected?
- Can the serializer read data written by every running instance?
- How are `maxInactiveInterval`, TTL renewal, and expired session cleanup applied?
- How are connection errors, timeouts, serialization errors, and temporary store unavailability handled?
- How are metrics, logs, and lifecycle events emitted if the application needs session observability?
- How are rolling updates handled while older sessions remain in the store?

## 8. Implementing a Custom ReactiveSessionRepository

When writing a custom repository, keep the contract consistent across all four methods. An implementation must never emit `null`, block threads waiting for I/O, or swallow errors such that the caller mistakenly believes an operation succeeded.

Implementation guidelines:

1. **Create session:** generate a unique ID, initialize creation time and inactivity interval per configuration, and return a publisher emitting the new session.
2. **Save session:** serialize attributes in a stable format, write data, and apply the corresponding TTL. The publisher completes only when the save reaches the durability/completion level promised by the implementation.
3. **Find session:** read by ID, deserialize, check expiration, and emit `Mono.empty()` if the session no longer exists or is invalid.
4. **Delete session:** remove session data and related index entries if any; emit an error if the store fails to execute the deletion.
5. **Error management:** translate I/O, serializer, and configuration errors into clear `onError` signals; do not convert all errors into `Mono.empty()`.
6. **Expiration management:** ensure store TTL aligns with `maxInactiveInterval`, while also handling data that has expired logically before physical cleanup occurs.
7. **Multi-instance safety:** use store data structures and operations that allow instances to read the same format and observe updates according to the store's guarantees.

For Redis, consider how writing the session and setting its TTL are executed together. If writing the payload succeeds while updating the TTL fails, or vice versa, data may linger longer than intended or vanish early. Depending on requirements, use atomic operations or transactions supported by Redis and the implementation.

## 9. Errors, Timeouts, and Subscription Cancellation

Reactive publishers have three common outcomes:

| Signal | Meaning in Session Operations | Application Behavior to Consider |
|---|---|---|
| `onNext` then `onComplete` | Session found or operation completed | Continue processing flow |
| `onComplete` without `onNext` | Session not found or no result | Handle as non-existent session if appropriate |
| `onError` | Connection, timeout, serializer, configuration, or implementation error | Categorize error, log/observe, and return an appropriate response |

For example, do not write `onErrorResume(error -> Mono.empty())` for all errors when looking up a session. Doing so can turn a Redis outage into a message saying the user has no session, masking operational incidents and triggering unintended new session creation. Convert errors to empty or fallback only for explicitly identified error types with safe fallback semantics.

You can attach a timeout to a repository operation in the reactive chain:

```java
public Mono<MapSession> findSession(String id) {
    return sessions.findById(id)
            .timeout(Duration.ofSeconds(2));
}
```

A Reactor-level timeout bounds how long the publisher waits at that operator. It does not automatically guarantee that a command already dispatched to the data store is canceled or had no side effects. Configure timeouts at both the connection client and driver according to their capabilities.

When a caller cancels a subscription, the publisher can receive a cancellation signal and stop work if the implementation supports it. However, if a write operation has already reached the data store, application-side cancellation does not guarantee nothing was written. Therefore, never assume a dropped request means a save was rolled back. For operations requiring consistency, design transactions, idempotency, or state verification at the data/business layer.

## 10. Concurrency and Consistency

Reactive describes how I/O is expressed and composed. It does not mean operations on the same session automatically run sequentially or hold exclusive locks.

Suppose two nearly simultaneous requests both call `findById("S1")`. Both receive an initial state with `cartCount = 1`. Request A increments to `2` and saves; request B also increments its copy to `2` and saves afterward. The final value may remain `2`, even though the user sent two increment requests. This is a lost update bug.

To handle this:

- Move critical state changes such as cart item quantities, quotas, or order statuses into a business store with transactions, optimistic locking, or atomic operations.
- If the repository supports versioning or compare-and-set, use versions to detect conflicts and define safe retry behavior.
- Avoid mutating shared mutable objects across concurrent publisher branches. Create clean updates and save deliberately.
- Never blindly retry an operation with side effects without knowing whether the store already applied the prior attempt. Design idempotency keys or check state before retrying.
- For UI-only data where last-write-wins is acceptable, document that policy explicitly and test real behavior.

If two instances share Redis, both being able to access the session does not mean a read–modify–write across the whole session is atomic. Check the concrete guarantees of the repository and data store, and enforce consistency where needed.

## 11. Testing the Reactive Contract

Tests must verify both emitted values and completion or error signals. Reactor provides `StepVerifier` to assert publishers without calling `block()` in tests:

```java
StepVerifier.create(service.createCartSession("CART-42"))
        .assertNext(id -> assertThat(id).isNotBlank())
        .verifyComplete();
```

For the session-not-found case:

```java
when(repository.findById("missing"))
        .thenReturn(Mono.empty());

StepVerifier.create(service.updateCartSession("missing", "CART-42"))
        .expectError(IllegalArgumentException.class)
        .verify();
```

The second example assumes the repository is a mock configured in the test. You should also verify that `save` is not called when the session does not exist.

Scenarios to include in a test suite:

| Scenario | What to Verify |
|---|---|
| Create session | Valid ID and expected initial state |
| Save then retrieve | Attributes remain intact after round-trip through the repository |
| Look up non-existent ID | Returns `Mono.empty()` per contract |
| Store emits error | Error propagates to caller and is not converted to not-found |
| Delete session | Subsequent lookups no longer return the session |
| Expiration | Expired sessions are not reused; TTL is applied properly |
| Serializer changes | Older data is read or handled according to migration strategy |
| Multiple instances | Session created on instance A can be read on instance B |
| Concurrency | Update conflicts are handled according to the chosen policy |
| Cancellation or timeout | Application does not assume store side effects were rolled back |

Mock repositories work well for testing service logic and signal handling. To verify true reactivity and cross-instance sharing, write integration tests against the deployed data store and driver, such as reactive Redis in a test environment. Also measure timeouts, connection pools, concurrent load, and behavior during transient store disconnections.

## 12. Common Mistakes When Using ReactiveSessionRepository

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `block()` on the event loop | Blocks threads serving many requests, hurting scalability | Compose publishers with `flatMap`, `map`, `then` |
| Calling `subscribe()` inside a service and returning immediately | Detaches errors and completion from the request lifecycle | Return `Mono` for the caller or framework to manage |
| Assuming `createSession()` already saved the session | Another request may fail to find the session | Call and await `save` completion within the same chain |
| Confusing `Mono.empty()` with a store error | Mishandles session state and hides outages | Distinguish empty `onComplete` from `onError` |
| Wrapping blocking JDBC in `Mono` and calling it reactive | Event loop can still be blocked if not isolated properly | Use a reactive driver or isolate blocking on a suitable scheduler |
| Assuming reactive equals atomic updates | Multiple requests can overwrite each other | Use transactions, versioning, or atomic operations in a business store |
| Swallowing all errors with an empty fallback | Loses visibility into datastore outages | Fall back only on explicitly classified errors |
| Skipping TTL and serializer tests | Sessions may expire wrongly or fail to deserialize after deployment | Run integration tests against a real datastore and check data compatibility |

## 13. Process for Selecting and Integrating a Repository

When designing sessions for a WebFlux application, proceed step by step:

1. Confirm the application genuinely uses WebFlux and `WebSession`; identify where sessions are created, read, and ended.
2. Select a `ReactiveSessionRepository` matching your datastore and driver. Verify whether I/O is truly non-blocking.
3. Define the `Session` type, serializer, attribute names, and schema version supported by all instances.
4. Establish timeout, TTL, cookie, and session ID security policies.
5. Write services composing `Mono` without manually subscribing or blocking on the event loop.
6. Define how missing sessions, store errors, timeouts, and cancellations are handled.
7. Separate data allowed to be updated in the session from business data requiring its own transactions.
8. Test the contract with `StepVerifier`, then run integration tests against the datastore and across multiple instances.

A well-designed reactive repository delivers session operations with clear completion and error signals, uses non-blocking I/O, manages expiration properly, and keeps data formats compatible across instances. When combined cleanly with `WebSession` and Reactor, a Spring WebFlux application can preserve user state across requests without blocking the event loop while waiting on the session store.
