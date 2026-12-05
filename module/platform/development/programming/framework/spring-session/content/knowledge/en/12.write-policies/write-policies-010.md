# Saving Explicitly Before Handing Off Work to Another Component

When one component creates or updates a Spring Session and then hands work off to another component, the receiving component needs to know the session data has been saved and can be read back. If you only mutate a Session object in memory and send the session ID to a worker, message broker, or another service before calling save, the receiver may query the repository and fail to see the latest changes.

Spring Session provides SessionRepository with createSession(), findById(), save(), and deleteById(). When using the repository API directly, the application calls save(session) after completing the changes to be shared. Only after the save completes successfully should the session ID or reference information be handed off for another component to read back.

This lesson focuses on the importance of saving explicitly before handoff, the difference between the SessionRepository API and HttpSession integration, how to hand off safely to asynchronous workers, and limitations around transactions, TTL, and concurrent updates. Spring Session is commonly used indirectly via HttpSession in Servlet apps; use the repository directly only when there is a clear reason and ownership of saving is well defined.

## 1. Why Must You Save Before Handing Off?

Suppose a request creates payment workflow state in the session and then dispatches a job to a worker:

1. The web application creates a session.
2. The application sets workflow.id and workflow.status in the session.
3. The application sends a message containing the session ID to a queue.
4. The worker receives the message and calls findById(sessionId).
5. The worker reads workflow state from the repository.

If the message is sent before the session is saved, the worker may run immediately and either fail to find the session or read a stale version. This is a race condition between writing the session and handing off work.

Unsafe flow:

    Create Session in memory
             |
             v
    setAttribute("workflow.status", ...)
             |
             v
    Send message to worker
             |
             v
    Worker findById(sessionId)
             |
             v
    Session not saved yet or stale data

Clearer flow when using SessionRepository directly:

    Create Session
         |
         v
    Set attributes to share
         |
         v
    repository.save(session)
         |
         | Only when save succeeds
         v
    Send handoff information
         |
         v
    Receiver findById(sessionId)
         |
         v
    Read saved state

The handoff point should sit after a successful save boundary. However, saving a session and publishing a message are usually two operations across two different systems; calling save first prevents the consumer from reading prematurely, but does not automatically create an atomic transaction between the repository and the message broker.

## 2. SessionRepository and the save() Contract

SessionRepository is the foundational API for creating, finding, saving, and deleting a Session. Each repository manages its own Session type, so the application must preserve the matching generic type and use objects created or loaded by that same repository.

Contract example:

~~~java
public interface SessionRepository<S extends Session> {

    S createSession();

    S findById(String id);

    void save(S session);

    void deleteById(String id);
}
~~~

What the operations mean:

| Method | Purpose |
|---|---|
| createSession() | Creates a Session that can be saved by that repository |
| findById(id) | Loads a Session by session ID; returns null if not found or expired |
| save(session) | Ensures the Session is persisted per the repository contract |
| deleteById(id) | Deletes the Session by ID; no-op if not found |

save(session) is not merely a blind dump of the entire object. A repository may track changes and write only deltas. Some implementations write eagerly as the Session is updated, so calling save() may not need additional work. Even so, calling save() explicitly marks the completion boundary when code uses the repository API directly.

One critical requirement: the Session passed to save() must have been created with createSession() or loaded with findById() from the same repository. Never construct an arbitrary Session object yourself and expect the repository to understand its metadata and internal state.

## 3. Example: Creating and Saving a Session Before Handing Off

The following example creates a session, stores data needed for a workflow, calls save(), and only then returns the session ID to the handoff layer:

~~~java
@Service
public class WorkflowSessionService {

    private final SessionRepository<MapSession> sessions;

    public WorkflowSessionService(
            SessionRepository<MapSession> sessions) {
        this.sessions = sessions;
    }

    public String createAndSave(WorkflowSnapshot snapshot) {
        MapSession session = this.sessions.createSession();

        session.setAttribute("workflow.id", snapshot.workflowId());
        session.setAttribute("workflow.status", snapshot.status());
        session.setAttribute("workflow.owner", snapshot.ownerId());

        session.setMaxInactiveInterval(Duration.ofMinutes(20));

        this.sessions.save(session);

        return session.getId();
    }
}
~~~

MapSession in this example represents a concrete Session type. In an application using Redis or JDBC, inject the exact generic type of the configured repository. Do not hardcode MapSession if the implementation returns a different Session subtype.

Once the method returns successfully, the caller can use the session ID as a handoff reference. If save() throws an exception, the method does not return an ID and the caller should not send a message to the worker as though the session were ready.

Orchestration layer example:

~~~java
public void submitWorkflow(WorkflowSnapshot snapshot) {
    String sessionId = workflowSessionService.createAndSave(snapshot);

    taskPublisher.publish(new WorkflowTask(
            snapshot.workflowId(),
            sessionId
    ));
}
~~~

In production, messages should usually carry the workflow ID and minimal task data. Include a session ID in a message only when the consumer genuinely needs to read the session and the handoff channel is protected as a credential-bearing channel.

## 4. The Receiver Reloads the Session from the Repository

The receiving component should use the session ID to load a fresh snapshot from the repository, rather than receiving an in-memory Session object from the sender.

~~~java
@Service
public class WorkflowWorker {

    private final SessionRepository<MapSession> sessions;

    public WorkflowWorker(SessionRepository<MapSession> sessions) {
        this.sessions = sessions;
    }

    public void handle(WorkflowTask task) {
        MapSession session = this.sessions.findById(task.sessionId());

        if (session == null) {
            throw new WorkflowSessionExpiredException(task.workflowId());
        }

        String status = session.getAttribute("workflow.status");
        String ownerId = session.getAttribute("workflow.owner");

        process(task.workflowId(), status, ownerId);
    }
}
~~~

This pattern has several benefits:

- The receiver reads state already persisted by the repository.
- Mutable objects are not shared across threads or processes.
- Workers can run on other instances if nodes share the repository and compatible configuration.
- The worker can detect whether the session has expired or been deleted.
- Reloading lets the repository apply expiration logic and deserialization per implementation.

Do not treat a successful findById() as proof that the current user is still authorized for every action. A session may hold stale state; the worker still needs to verify workflow ownership, account status, and business permissions against authoritative data.

## 5. Direct Session Saving vs. HttpSession in a Request

There are two distinct usage patterns:

**Using the SessionRepository API directly**

The application calls createSession(), setAttribute(), save(), and findById() explicitly. Code is responsible for calling save() at the right time before passing the ID to another component.

**Using HttpSession integration**

A Servlet application calls request.getSession(), session.setAttribute(), and lets SessionRepositoryFilter integrate HttpSession with Spring Session. The filter replaces the container's HttpSession with a repository-backed implementation and saves the session according to the request/response lifecycle.

Typical HttpSession example:

~~~java
@PostMapping("/workflow/start")
public ResponseEntity<Void> start(HttpServletRequest request) {
    HttpSession session = request.getSession();
    session.setAttribute("workflow.status", "STARTED");

    return ResponseEntity.accepted().build();
}
~~~

In this model, controller code does not call session.save() because Servlet HttpSession has no save() method. The Spring Session filter manages saving the session during request handling and when the response commits.

This raises an important caveat: if a controller dispatches a message to a worker immediately after setAttribute(), the worker may start before the filter finishes saving HttpSession at the end of the request. Never assume that merely because setAttribute() ran, the data is already in Redis/JDBC for another consumer.

When an immediate handoff before the request ends is required, choose a design with an explicit save boundary: use the SessionRepository API directly for a dedicated workflow session, pass the needed data snapshot directly in the message, or coordinate handoff after state is saved through a supported mechanism. Never cast the HttpSession wrapper to an internal Spring Session class to invoke non-public APIs.

## 6. Why You Should Not Pass a Session Object Across Threads or Processes

A Session is a stateful object that may carry repository-specific change-tracking state. Passing that same object to another thread can cause two components to modify data simultaneously while the repository or request lifecycle is also managing it.

Risks include:

- Changes are never marked or never saved.
- Two threads overwrite each other's attributes.
- Objects are not thread-safe for concurrent access.
- The consumer holds a reference detached from the request lifecycle.
- Java objects cannot be passed directly across process boundaries or message brokers.
- Serialization of a Session object may depend on implementation and version.

A better handoff passes one of the following:

1. A session ID for the consumer to reload from the repository.
2. A workflow ID for the consumer to load business data from the database.
3. An immutable DTO containing the minimal snapshot needed for processing.
4. A time-bounded reference to a job record or resource.

Never push an entire HttpSession, SecurityContext, or internal object graph onto a message queue. Doing so bloats message size, tightly couples consumers to session internals, and can expose authentication data.

## 7. Save Must Finish Before Publish, Yet It Does Not Create a Distributed Transaction

Suppose the application saves the session in Redis and then publishes a message to RabbitMQ/Kafka. The two operations target two independent systems:

    Application
       |
       +--> SessionRepository.save(session) --> Redis
       |
       +--> publish(task) -------------------> Message broker

Calling save() before publish() ensures the consumer is not notified before saving completes. Still, failure windows remain:

- Redis save succeeds, publish fails: the session exists without a task.
- Redis save succeeds, application crashes before publish: the task is never sent.
- Publish succeeds, broker redelivers: the consumer may process the task multiple times.
- Session expires before the consumer runs: the consumer can no longer load the session.

Therefore, do not claim the two operations are atomic merely because they sit in the same Java method or the same @Transactional block. A transaction manager coordinates only the resources it manages; Redis and a message broker do not normally share a local transaction.

If a workflow requires high reliability, use a stateful job record in the business database and a transactional outbox:

1. In one database transaction, write the workflow state and an outbox event.
2. Commit the transaction.
3. A publisher reads the outbox and sends a message with an event ID.
4. The consumer processes idempotently and records the processed event.
5. The session holds only UI context or a short-lived reference, not the canonical workflow data source.

If the session repository uses the same database and transaction manager, coordination may be possible, but verify that the repository truly participates in that transaction rather than assuming so merely because both use JDBC. With Redis or a separate broker, design consistency explicitly.

## 8. Handling Errors When save Fails

SessionRepository.save() returns void in the synchronous API. When persistence fails, implementations typically throw a runtime or storage-layer exception. The caller must let the error propagate or handle it intentionally before handoff.

Handling pattern:

~~~java
public String createAndSave(WorkflowSnapshot snapshot) {
    MapSession session = sessions.createSession();

    session.setAttribute("workflow.id", snapshot.workflowId());
    session.setAttribute("workflow.status", snapshot.status());

    try {
        sessions.save(session);
    }
    catch (RuntimeException ex) {
        throw new WorkflowSessionPersistenceException(
                snapshot.workflowId(), ex);
    }

    return session.getId();
}
~~~

Never catch the exception and still return the session ID as if the data had been saved. If saving fails, the receiving component may not find the session or may read incomplete state.

Appropriate actions on failure:

- Do not publish tasks that depend on that session.
- Return a retryable error if the operation is safe to retry.
- Log a correlation ID and error category; never log the session ID or sensitive attributes.
- Distinguish transient connection errors from serialization/schema errors.
- If a secondary record was already created and execution cannot proceed, clean up via compensation.
- Emit metrics for save failures and handoff failures.

If retrying save(), verify whether the repository operation is idempotent and whether it could create duplicate records. With the same Session and ID, many implementations overwrite the same record, yet you should not assume every custom repository shares identical semantics.

## 9. Handling Publish Failure After a Successful Save

When save succeeds but publish fails, an orphaned session remains. With a reasonable session TTL, the repository expires and cleans it up according to its implementation. However, if the session holds large data or auxiliary resources, define a cleanup policy.

Simple handling pattern:

~~~java
String sessionId = createAndSave(snapshot);

try {
    taskPublisher.publish(new WorkflowTask(snapshot.workflowId(), sessionId));
}
catch (RuntimeException ex) {
    sessionRepository.deleteById(sessionId);
    throw ex;
}
~~~

This is only illustrative compensation. Do not delete the session if another component has already started using it or if a publish retry might succeed later. In distributed systems, compensation should rely on workflow state and idempotency keys rather than exception catching alone.

For critical work, a transactional outbox is usually more reliable than publishing directly and deleting the session inside a catch block. Sessions should carry a bounded TTL so auxiliary data never lingers indefinitely.

## 10. How SaveMode and FlushMode Affect Write Timing

On repositories supporting these policies, understand the relationship between save() and flush behavior.

- FlushMode controls when changes are pushed to the store.
- SaveMode controls which attributes are written during a save.
- For Redis session repositories, the default typically writes when SessionRepository.save() is called; FlushMode.IMMEDIATE pushes changes earlier.
- Some repositories may save immediately when attributes change, meaning save() does not always generate extra I/O.

If the application relies on explicit save as a handoff boundary, confirm the repository's actual FlushMode. Never assume every change is written right as setAttribute() executes.

SaveMode must also be accounted for. If only marked attributes are written, mutating a mutable object inside an attribute without calling setAttribute() can omit the change from that save under the active policy. Update attributes in a way the repository tracks, or choose an appropriate policy.

Do not use IMMEDIATE as a substitute for designing handoff properly. It may write earlier, yet code must still define when data is ready, handle failures, and ensure consumers are notified only after the required save boundary.

## 11. save Can Update lastAccessedTime and Affect TTL

Under the SessionRepository contract and standard implementations, calling save can update lastAccessedTime. Because expiration is calculated from last accessed time and maxInactiveInterval, saving can refresh the session's idle window.

This has two consequences:

- Saving before handoff can mark the session as recently active.
- A background worker saving the session merely to record a technical update can inadvertently extend the user session's lifetime.

Do not use periodic save() calls as an arbitrary heartbeat to keep user sessions alive forever. Separate real user activity from background work. If a worker needs state that outlives the session timeout, store workflow state in a business store with its own retention.

Consumers must also handle findById() returning null because the session expired or was deleted. Never automatically recreate a session using the old ID; if business logic must continue, restore from the authoritative workflow record.

## 12. Handoffs Using Session IDs Must Protect Them Like Credentials

A Session ID is a bearer credential. Anyone holding a valid ID may be able to access the session. When passing IDs over queues, event buses, or internal APIs, apply credential-grade controls:

- Send only to consumers that genuinely need the session.
- Use authenticated and encrypted transport.
- Restrict read permissions on queues/topics.
- Keep session IDs out of logs, traces, dead-letter messages, and dashboards.
- Set short retention on messages carrying IDs.
- Verify the consumer is authorized to process the corresponding workflow.
- Do not use a session ID in place of a user ID or workflow ID.

If a worker only needs the workflow owner and status, it is better to send a workflow ID or an immutable DTO without session credentials. The worker loads business data using service-to-service credentials and enforces ownership per business rules.

Never send a full SecurityContext or Authentication across a queue so a worker can "borrow" user privileges. Workers should run under a service identity and pass a verified actor ID as audit context; authorization must be enforced in the business layer under explicit policies.

## 13. Avoid Using Sessions as the Canonical Source for Background Jobs

HttpSession is designed for short-lived client interaction state. Background jobs can run seconds, minutes, or longer—exceeding session TTL. Users can also log out or have their session revoked while a job is running.

Do not store all long-running job progress in the session and expect workers to read it at any time. Separate concerns:

| Data | Appropriate store |
|---|---|
| Session ID and short-lived UI state | Spring Session |
| Workflow ID, job status, retry count | Database/job store |
| Job payload to process | Message broker or object storage/database |
| Principal/actor that initiated the job | Workflow record or verified message metadata |
| User authentication credentials | Spring Security/session store per policy |
| Job results and processing history | Business database |

If work must continue even after a session expires, workers must rely on the workflow record rather than the session. The session can hold the workflow ID so the UI can look up status, without serving as the sole source of truth.

## 14. Updating Sessions Before Handoff in Servlet Applications

With HttpSession integration, the Spring Session filter manages saving and may save multiple times during a request lifecycle to ensure session IDs and attribute changes persist at the right moments. Applications should not invoke internal wrapper APIs to force a flush.

When a request needs to launch background work, consider these design options:

**Option A: Pass a data snapshot to the worker.**

The controller/service builds an immutable DTO from the required data and sends the DTO or workflow ID. The worker never needs to read the session. This is usually the best choice for independent jobs.

**Option B: Use the repository API directly for a separate workflow session.**

A service creates a Session via SessionRepository, sets attributes, calls save(), and publishes the session ID only after save succeeds. This fits when a dedicated session record is genuinely needed for the handoff flow.

**Option C: Coordinate with a supported commit point.**

If architecture requires a consumer to read HttpSession after the request ends, design an orchestration mechanism that runs after the filter/repository persists data, and test actual ordering. Do not assume `@TransactionalEventListener(AFTER_COMMIT)` automatically runs after the Spring Session filter has finished saving; transaction commit and filter response commit can be two different points.

Never add an extra save by casting HttpSession to a concrete implementation class. That relies on internals, breaks easily on upgrades, and can cause double writes.

## 15. Reactive Repositories and Asynchronous Handoffs

In WebFlux, ReactiveSessionRepository exposes a reactive contract. The save operation usually returns a Publisher, such as `Mono<Void>`, so handoff must be chained after the publisher completes.

Conceptual pattern:

~~~java
Mono<String> saveBeforeHandoff(ReactiveSessionRepository<MySession> repository,
                               MySession session) {
    return repository.save(session)
            .thenReturn(session.getId());
}
~~~

Then chain publish into the reactive pipeline:

~~~java
return saveBeforeHandoff(repository, session)
        .flatMap(sessionId -> taskPublisher.publish(sessionId));
~~~

Do not call subscribe() in isolation and then publish on the next line; that does not guarantee save finishes before handoff. Compose publishers so ordering is expressed in the pipeline.

Never invoke a synchronous/blocking SessionRepository on a WebFlux event-loop thread. JDBC SessionRepository is a blocking API and cannot directly substitute for ReactiveSessionRepository. For reactive handoffs, use a supported reactive repository and non-blocking driver.

## 16. Verifying a Saved Session Before Handing Off

In high-reliability environments, you can verify by reloading the session after saving:

~~~java
repository.save(session);

S persisted = repository.findById(session.getId());
if (persisted == null) {
    throw new IllegalStateException("Session was not found after save");
}
~~~

This is an extra verification step, not a mandatory requirement for every request. It adds an extra read and can increase latency. For standard repositories, save() is the persistence contract; use read-after-write verification when diagnosing abnormal configuration or implementation behavior.

When verifying, compare the actual attributes needed for handoff rather than checking record existence alone. Also check expiration: a session can be saved successfully yet expire before the consumer runs.

If the repository uses replicas or caches with eventual consistency, understand read-after-write guarantees. Never assume querying an arbitrary replica right after save will see the latest data if the topology allows stale reads.

## 17. Designing Idempotency and Retries for Consumers

Message brokers can redeliver the same message. Workers must handle receiving the same session ID or workflow ID multiple times.

Principles:

- Use an event ID or workflow ID as the idempotency key.
- Record processing state and outcomes inside a business transaction.
- Never repeat side effects merely because a message was redelivered.
- Handle a missing session with a clear business error.
- Distinguish transient repository failures from expired sessions.
- Configure retry limits and a dead-letter policy.
- Never retry infinitely on a revoked or expired session ID.

A session ID is not an appropriate idempotency key for every job. A user may start multiple jobs within the same session, and a single job may be retried multiple times. Use a dedicated workflow ID/event ID.

## 18. Testing Save and Handoff Ordering

A test suite must prove the consumer is invoked only after data is ready and handle failure cases properly.

Cases to test:

1. Create a session via SessionRepository, set attributes, and call save().
2. Confirm repository.findById() loads the saved attributes.
3. Confirm the task publisher is invoked only after save() completes.
4. Simulate save() throwing an exception and confirm no task is published.
5. Simulate publish failing after save and confirm compensation/outbox policy applies.
6. Consumer receives a valid session ID and loads the data.
7. Consumer receives a nonexistent ID or expired session and handles it per policy.
8. Test two consumers processing the same event to verify idempotency.
9. Test a session ID revoked before the consumer runs.
10. Test save updating lastAccessedTime and its effect on TTL.
11. Test SaveMode when mutating mutable objects inside attributes.
12. Test against a real Redis/JDBC repository or compatible environment.
13. With HttpSession integration, check request filter commit vs. when the background consumer reads the session.
14. With WebFlux, confirm the save publisher completes before the handoff publisher runs.
15. Verify messages, logs, and traces contain no raw credentials.

Mocking SessionRepository is useful for checking call ordering, but does not prove Redis/JDBC persisted data durably. Write integration tests against a real repository.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Publishing message before repository.save() | Consumer fails to find session or sees stale data | Save successfully before handing off |
| Assuming setAttribute() always means persisted | Another component may read before request filter saves | Distinguish HttpSession lifecycle from direct repository API |
| Passing a mutable Session object to a worker | Race conditions and implementation coupling | Pass session ID or an immutable DTO |
| Catching save failure and publishing anyway | Worker processes unsaved data | Abort handoff when save fails |
| Assuming save and broker publish share a transaction | Lost messages or orphaned sessions | Use outbox/idempotency/compensation |
| Using session as a long-term job store | Jobs fail when session expires | Store workflows in a database/job store |
| Using session ID as workflow ID | Mixes credentials with business identifiers | Generate a separate workflow ID |
| Worker using session to grant permissions | Permissions may be stale or session revoked | Verify permissions in the business layer |
| Calling subscribe() loosely in WebFlux | Handoff may run before save | Compose reactive pipeline with then/flatMap |
| Calling blocking JDBC inside a reactive event loop | Blocks the event loop | Use ReactiveSessionRepository and non-blocking driver |

## 20. Recommended Implementation Workflow

Before handing off work to another component based on session data, follow these steps:

1. Determine which data the consumer actually needs and whether it belongs in the session or a workflow store.
2. Choose direct SessionRepository API or HttpSession integration appropriately.
3. If using the direct API, create/load the Session from the same repository, update attributes, and call save().
4. Send the session ID or reference to the consumer only after save succeeds.
5. Prefer sending a workflow ID and minimal snapshot instead of session credentials.
6. If using HttpSession, do not assume setAttribute() has persisted before the request filter commits.
7. If saving and publishing span two systems, design an outbox or compensation and idempotency.
8. Set an appropriate TTL and handle sessions expiring before the consumer runs.
9. Protect session IDs and keep them out of unnecessary logs/messages.
10. Test ordering of save, publish, retries, logout, expiration, and multiple instances.

## Conclusion

Explicit saving is the critical boundary when code uses SessionRepository directly and hands a session off for another component to read. Create or load the Session from the right repository, update attributes, call save(), and hand off only after save completes successfully. With HttpSession integration, the Spring Session filter manages saving across the request lifecycle; HttpSession has no public save() method, so never assume setAttribute() is already visible in the repository before the request ends. When handing off across queues or other services, prefer workflow IDs/DTOs, protect session IDs like credentials, handle TTL and failures, and never assume save and publish form an atomic transaction.

## References

- Spring Session API Documentation: https://docs.spring.io/spring-session/reference/api.html
- SessionRepository Javadoc: https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/SessionRepository.html
- HttpSession Integration: https://docs.spring.io/spring-session/reference/http-session.html
- Redis Session Storage and FlushMode: https://docs.spring.io/spring-session/reference/api.html#api-redis-session-repository
