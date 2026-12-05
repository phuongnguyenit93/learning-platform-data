# Creating a Session Object vs. Saving a Session to the Store

In Spring Session, creating a session object and saving a session to the data store are two operations with distinct meanings. Creating a session allocates a Session object inside the running process. Saving a session writes that object's state to the repository so subsequent reads can find it, even when a request is handled by a different application instance.

This distinction matters when working directly with the SessionRepository API. In a typical Servlet application, SessionRepositoryFilter integrates Spring Session with HttpSession and automatically manages most of the session-saving lifecycle during request processing. When calling the repository directly, application code must explicitly call save after creating or modifying a session.

## 1. Three Concepts to Distinguish

Spring Session separates the session model, session access operations, and data storage into distinct parts:

- **Session:** describes the data and state of a session, including session ID, last accessed time, maximum inactive interval, and attributes such as userId or cartId. This is the object application code reads and updates.
- **SessionRepository<S extends Session>:** provides operations to create, find, save, and delete sessions. The repository is the boundary between the session object in the application and the storage mechanism.
- **Data store:** where the repository writes session data, such as Redis or relational database tables when using Spring Session JDBC.

A Session object existing in Instance A's heap does not automatically appear in Instance B's heap. Even when two instances share Redis, each instance still works with its own Java object. The repository transfers state through the data store; it does not share a single Java reference across processes.

| Component | Responsibility | Example |
| --- | --- | --- |
| Session object | Holds session state during the current processing | Session ID, userId, cartId |
| SessionRepository | Creates, finds, saves, and deletes session state | createSession(), findById(), save() |
| Data store | Persists data so subsequent requests can access it | Redis, JDBC |

## 2. Lifecycle of a Session

A repository-managed session typically goes through these steps: create the object, set attributes, save, read back, update, and finally delete or expire.

~~~mermaid
flowchart TD
    A["createSession()"] --> B["In-memory Session object"]
    B --> C["Set attributes and expiration"]
    C --> D["save(session)"]
    D --> E[("Session data store")]
    E --> F["findById(sessionId)"]
    F --> G["Session object loaded for next processing"]
    G --> H["Update attributes"]
    H --> D
    E --> I["deleteById(sessionId) or TTL expiration"]
~~~

The decisive point is the save step. Before saving, the new object is only in-memory state within the current process. After a successful save, the repository has written the session state to the data store according to the implementation in use. Another instance can then call findById with the same session ID to load the saved state.

A successful save does not mean every instance receives the same live Java object. Instance B reading the session receives a separate object constructed from data in the repository. Therefore, after modifying the object, the application still needs to save again so changes become visible to subsequent reads.

## 3. Core SessionRepository API

SessionRepository is the central API for working with sessions. The type S is the concrete type implementing Session; it may vary depending on the configured repository.

| Method | Meaning | Typical Outcome |
| --- | --- | --- |
| createSession() | Creates a new session object and prepares a session ID | Returns an S object |
| findById(id) | Finds a saved session by session ID | Returns S, or null if not found |
| save(session) | Saves a new session or updated state | Persists state through the repository |
| deleteById(id) | Deletes a session by ID | The session can no longer be retrieved as an existing session |

The names and parameter types of these APIs clearly express their responsibilities. createSession() creates the object; save() performs the persistence operation. Do not infer that calling createSession() means the repository already has a readable session record.

### Creating a Session Object

createSession() creates a new session object. The repository typically prepares a session ID and default values such as access time or inactivity interval. At this stage, the application can set attributes on the object:

~~~java
var session = repository.createSession();
session.setAttribute("userId", "user-42");
session.setAttribute("cartId", "cart-105");
~~~

The snippet above only creates and modifies the object in memory. If the application finishes processing without calling save, there is no guarantee that a subsequent findById call will find that session.

### Saving a Session

After preparing the data to store, call save(session):

~~~java
repository.save(session);
String sessionId = session.getId();
~~~

Once the save call completes successfully, the repository has performed the write operation according to its implementation. If the operation encounters a connection failure, serialization error, or database error, the application must handle the exception appropriately. Do not treat a session ID as a ready-to-use session if the save operation has not succeeded.

### Finding and Updating a Session

To continue working with a saved session, use findById:

~~~java
var session = repository.findById(sessionId);
if (session == null) {
    throw new IllegalStateException("Session not found");
}

session.setAttribute("lastAction", "ADD_ITEM");
repository.save(session);
~~~

findById loads session state from the repository into an object used by the current processing. Modifying attributes on the loaded object does not automatically mean the data store has changed. Call save after updating to persist the new state.

### Deleting a Session

When the session is no longer needed, it can be removed with deleteById:

~~~java
repository.deleteById(sessionId);
~~~

In a Servlet application, logout is typically expressed with HttpSession.invalidate(). When using the Spring Session filter, this operation is translated into deleting the session through the repository and handling the cookie accordingly. If interacting directly with the repository, the application itself is responsible for the session identification protocol and informing the client that the session is no longer valid.

## 4. Example of Using SessionRepository Directly

The following example illustrates a generic helper that can work with different SessionRepository implementations. S is inferred from the actual repository type passed in:

~~~java
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;

public final class CartSessionOperations {

    private CartSessionOperations() {
    }

    public static <S extends Session> String create(
            SessionRepository<S> repository,
            String userId,
            String cartId) {

        S session = repository.createSession();
        session.setAttribute("userId", userId);
        session.setAttribute("cartId", cartId);

        // Persist the session to the store before using the session ID elsewhere.
        repository.save(session);
        return session.getId();
    }

    public static <S extends Session> boolean updateCart(
            SessionRepository<S> repository,
            String sessionId,
            String newCartId) {

        S session = repository.findById(sessionId);
        if (session == null) {
            return false;
        }

        session.setAttribute("cartId", newCartId);
        repository.save(session);
        return true;
    }

    public static <S extends Session> void remove(
            SessionRepository<S> repository,
            String sessionId) {

        repository.deleteById(sessionId);
    }
}
~~~

This is a repository-API-level example. The application must provide a configured repository bean and an S type matching that implementation. With Redis, the concrete session type is provided by the Redis repository; with JDBC, the session type is provided by the JDBC repository. Do not cast every implementation to MapSession if the actual type is not MapSession.

The sequence inside create is intentional: create the object, set the required attributes, save successfully, and only then return the session ID. Similarly, updateCart reads the existing session, checks the not-found case, updates it, and saves again. The remove method only interacts with the repository; if the application uses cookies or a custom token mechanism, the HTTP handling layer must coordinate so the client stops using a deleted session ID.

## 5. How Does Spring Session Integrate with HttpSession?

Most Spring MVC or Spring Boot Servlet applications do not need to call SessionRepository directly. Spring Session provides SessionRepositoryFilter, a Servlet filter that wraps the request and response to integrate the repository with the HttpSession API.

Controllers can use the familiar Servlet API:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CartController {

    @PostMapping("/cart/select")
    String selectCart(HttpServletRequest request) {
        HttpSession session = request.getSession();
        session.setAttribute("cartId", "cart-105");
        return "Cart selected";
    }
}
~~~

When SessionRepositoryFilter is in the filter chain and configured with a repository, the request wrapper delegates HttpSession operations to the Session object managed by Spring Session. Conceptually, the flow works as follows:

1. The browser sends a cookie containing the session ID if a session already exists.
2. The filter reads the session ID and uses the repository to find the corresponding session.
3. If application code calls request.getSession() without an existing session, the wrapper asks the repository to create a new session object.
4. The controller reads or modifies attributes through HttpSession.
5. The filter saves the session state according to the configured flush mechanism and handles the session cookie in the response.

Therefore, request.getSession() can make a session object available during the current processing without meaning that the controller immediately wrote data to Redis on that exact line. The filter is responsible for managing session persistence across the request/response lifecycle.

### getSession() and getSession(false)

These two calls have different meanings:

- request.getSession() returns the current session; if no valid session exists yet, the container or wrapper may create a new one.
- request.getSession(false) returns only an existing session; if none exists, it returns null without creating a new session.

When you only want to check login status or read an optional attribute, getSession(false) helps avoid creating unnecessary sessions. If every status-reading request accidentally creates a session, the application can generate many empty sessions and increase load on the data store.

### Logging Out via HttpSession

With the Servlet API, logout typically calls:

~~~java
void logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
}
~~~

When Spring Session manages HttpSession, the filter translates invalidation into deleting the session via the repository. The session cookie in the response must also be handled so the browser does not keep sending the old ID. In applications using Spring Security, integrate with Spring Security's logout mechanism so clearing the authentication context, invalidating the session, and handling cookies happen together.

## 6. Save Timing: Flush Mode and Save Mode

When using the repository directly, the write timing is explicit: right when code calls save(session). When using HttpSession through SessionRepositoryFilter, the filter decides when to call the repository based on the save configuration.

Two frequently mentioned configurations are FlushMode and SaveMode. They answer two different questions:

| Configuration | Question | Meaning |
| --- | --- | --- |
| FlushMode | When are changes pushed to the repository? | ON_SAVE batches changes until save time; IMMEDIATE tries to save changes as soon as possible |
| SaveMode | Which attributes need to be saved? | Controls how session attributes are detected and written, such as ON_SET_ATTRIBUTE, ALWAYS, or ON_GET_ATTRIBUTE |

With ON_SAVE, changes can remain on the session object throughout request processing and be written when the filter persists the session, usually tied to when the response is committed. IMMEDIATE narrows the window where changes are unsaved but can increase data-store round-trips. Detailed behavior still depends on the repository and how the filter manages the request.

SaveMode does not replace FlushMode. Choosing ON_SET_ATTRIBUTE means Spring Session tracks calls to setAttribute to determine which attributes to save; it does not mean data is automatically written immediately. Conversely, choosing IMMEDIATE does not turn multi-step read-modify-write operations into atomic transactions.

If application code mutates a mutable object already inside the session without calling setAttribute again, the repository may fail to detect the change under certain save modes. For example, retrieving a List, appending an element directly, and not reassigning the attribute may not be recognized as an attribute update. A clearer approach is to create a new value and call session.setAttribute("items", updatedItems), while choosing an appropriate save mode.

## 7. Different Repositories, Same API Boundary

Spring Session provides repository implementations for storing sessions across different systems. Application code works with the SessionRepository abstraction, while the implementation handles mapping session data to a specific store.

| Repository / store | General storage approach | Things to note |
| --- | --- | --- |
| Map or in-memory repository | Keeps sessions in process data structures | Suitable for testing or simple cases; does not automatically share data across multiple processes |
| Redis | Stores session data in Redis data structures and applies corresponding expiration | Instances must share the same Redis, namespace, and compatible settings |
| JDBC | Stores session data in relational database tables | Instances must share the same database/schema; watch query load and expired data cleanup |

The creation and save APIs may look identical, but operational characteristics are not the same. In-memory repositories typically lose state when a process stops, and each instance has its own storage region. Redis can offer fast access and store-level TTLs, though it depends on connectivity and Redis availability settings. JDBC leverages a relational database management system, though session traffic increases database load.

A shared data store only works when instances actually connect to the same storage target with compatible configurations. If Instance A saves to Redis namespace app-a while Instance B looks in namespace app-b, B cannot find the session even though both use the same Redis server.

### TTL and Expiration

A session typically has a maximum inactivity interval. The repository can use this value to determine when a session expires and, depending on the implementation, configure store TTLs or cleanup mechanisms. Note the distinctions:

- **Session expiration value:** the rule determining whether a session is still valid.
- **Record TTL in the store:** how long data is kept before the store automatically removes or marks it expired.
- **Physical data cleanup:** the job that removes expired records from tables or storage structures.

These mechanisms do not necessarily happen at the same instant. With JDBC, an expired record may physically remain until a cleanup task runs; that does not mean the application is allowed to treat an expired session as valid. With Redis, TTL can expire keys automatically, yet the application still needs to handle the session-not-found case.

## 8. Common Mistakes When Confusing Session Creation with Saving

### Creating a Session Without Saving

Code calls createSession, sets attributes, and returns the ID to the client while skipping save. The client sends the ID on the next request, but the repository has no session to load. The fix is to save successfully before exposing the ID or use SessionRepositoryFilter to manage the lifecycle via HttpSession.

### Saving First, Then Modifying Again Without Saving

The application calls save, then modifies more attributes on the same object without calling save again. Subsequent reads may see only the state saved the previous time. You must save after each group of changes that needs to be persisted.

### Assuming Objects Are Shared Between Instances

Two instances sharing a repository does not mean they share a Java reference. Instance B must load state through the repository. If A modifies an object in memory without saving, B cannot see that change.

### Assuming save Guarantees All Concurrent Updates

Two requests may load the same session, modify the same attribute, and save in different orders. The final outcome may depend on write order and how the repository handles updates. save is an operation that persists session state; it does not automatically turn a read-modify-write sequence into an atomic operation. For data requiring correctness under concurrent updates, use transactions, atomic store commands, or an appropriate data design.

### Using an In-Memory Repository to Conclude Multi-Instance Systems Work

A test with an in-memory repository only validates API logic inside a single process. It does not prove two instances can share sessions. Integration testing must use the same kind of shared store the system plans to run, or an equivalent setup.

### Ignoring Save Failures

When Redis or the database is unavailable, save can fail. If the application still sends the session ID as though the session were saved, subsequent requests may fail to find state. Save failures must be handled per application policy, logged cleanly, and alerted on. Do not write session IDs or sensitive session data into logs.

## 9. Testing the Difference Between Creating and Saving

A repository test should verify each stage separately:

1. Call createSession() and set an attribute.
2. Verify application code has not called save at this stage.
3. Call save(session).
4. Use findById(session.getId()) to load the session.
5. Verify the attribute was saved.
6. Modify the attribute, call save again, and reload to verify the new value.
7. Call deleteById, then verify subsequent lookups no longer return the session.

For an in-memory repository, this test can verify the API contract and how application code uses save. To confirm sharing across instances, run two applications or two processes connected to the same data store:

~~~mermaid
sequenceDiagram
    participant A as Instance A
    participant R as SessionRepository / shared store
    participant B as Instance B
    A->>R: createSession()
    R-->>A: New Session in A's memory
    A->>A: setAttribute(userId)
    A->>R: save(session)
    R-->>A: Save succeeded
    B->>R: findById(sessionId)
    R-->>B: Stored session data
    B->>B: Read userId on its own object
~~~

Another test should intentionally omit save to prove that a newly created object does not automatically become shared data. When testing a real repository, clean up data after each test, use a dedicated test namespace or database, and avoid letting tests share session IDs that could interfere with one another.

## 10. Design Principles When Using the API

- Use HttpSession and SessionRepositoryFilter for most Servlet web flows; let the filter manage creation, loading, saving, deletion, and cookies.
- Use SessionRepository directly only when you genuinely need repository-level operations, such as an infrastructure component or session administration task. In that case, explicitly manage saving after creation and after updates.
- Expose a session ID only after the session has been saved successfully and appropriate authentication, cookie protection, or token mechanisms are in place.
- Keep session traffic and data small, with a stable structure compatible with the repository's serialization mechanism. This helps prevent errors when multiple application versions run simultaneously during rolling deployments.
- Set a TTL aligned with security and business requirements; do not keep sessions forever to avoid handling expiration.
- Treat save as a persistence boundary, not a Java reference synchronization mechanism or a transaction lock for all concurrent operations.
- Test creating without saving, updating without saving, expiration, session deletion, and store connection failures.

Once this boundary is clear, using Spring Session becomes much more predictable: the session object represents state during the current execution, the repository manages the persistence lifecycle, and Redis or JDBC stores data so other instances can load it back. Creating a session is the start of the lifecycle; saving the session makes that state retrievable through the data store.
