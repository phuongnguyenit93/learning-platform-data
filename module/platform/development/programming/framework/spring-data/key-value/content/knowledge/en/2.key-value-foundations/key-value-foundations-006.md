# In-Process Storage Characteristics and Data Loss on Restart

Spring Data KeyValue provides an abstraction for working with entities under the keyspace–key–value model. When using the default `MapKeyValueAdapter`, data is held in a Map structure in the Java process's memory. This storage mode is very convenient for learning, prototyping, and testing, but it carries an important consequence: **data only exists for the lifetime of the Map region holding it**. When the application restarts and creates a new adapter/store, previous entries do not automatically reappear.

This directly affects application design. A successful `save()` call with the Map adapter means the object has been written to the current in-memory structure. It does not mean the data has been persisted to disk, backed up, or made recoverable after the process terminates.

## 1. What Does In-Process Storage Mean?

A Java process has its own memory space. Objects created by the application that remain referenced reside on the JVM heap. The Map adapter stores entries inside Map structures belonging to that process, allowing the application to read data back without sending requests to an external storage server.

With the KeyValue model, data can be pictured as follows:

```text
Java Process
└── Spring ApplicationContext
    └── KeyValueTemplate / Repository
        └── MapKeyValueAdapter
            └── In-memory store
                ├── keyspace "sessions"
                │   ├── "session-42" -> Session(...)
                │   └── "session-43" -> Session(...)
                └── keyspace "feature-flags"
                    └── "checkout-v2" -> FeatureFlag(...)
```

This is a conceptual diagram: each keyspace groups entries, and each key identifies a value in that region. `MapKeyValueAdapter` is the class connecting the KeyValue infrastructure to the Map structure. In a standard Map configuration, data stays in memory with no durable write step to disk.

Three concepts need to be distinguished:

- **In-process:** data is held by objects living inside the JVM process.
- **In-memory:** data is stored in RAM rather than written as a durable record on a storage device.
- **Durable:** data can be recovered after the process or machine stops, thanks to an appropriate persistence and recovery mechanism.

A system can keep data in RAM while still being durable if it has its own logging, snapshotting, or persistence mechanism. The default Map adapter does not provide those mechanisms on its own. Therefore, do not equate "in RAM" with "guaranteed lost on shutdown" for all systems; the data-loss conclusion here applies to a Map store without additional persistence.

## 2. Which Layers Does Data Pass Through?

In a Spring application, services typically call a repository or template. Those classes forward operations to the adapter, which then reads from or writes to the store:

```mermaid
flowchart LR
    SERVICE[Service] --> REPO[Repository]
    SERVICE --> TEMPLATE[KeyValueTemplate]
    REPO --> TEMPLATE
    TEMPLATE --> ADAPTER[MapKeyValueAdapter]
    ADAPTER --> STORE[In-JVM Map store]
    STORE --> ENTRY[Keyspace / Key / Value]
```

For example, an entity can declare its keyspace and ID as follows:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;

    protected Session() {
    }

    public Session(String id, String userId) {
        this.id = id;
        this.userId = userId;
    }

    public String getId() {
        return id;
    }

    public String getUserId() {
        return userId;
    }

    public void setId(String id) {
        this.id = id;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }
}
```

A repository can use standard CRUD operations:

```java
import org.springframework.data.repository.CrudRepository;

public interface SessionRepository extends CrudRepository<Session, String> {
}
```

For Map repositories, the application enables the corresponding configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
public class KeyValueConfiguration {
}
```

When the repository calls `save()`, the operation is forwarded to the KeyValue infrastructure, and the adapter writes the entry into the store in use. Subsequent `findById()` calls read from that same store. Within a single process and the same store configuration, read operations can observe the newly written data.

`@KeySpace("sessions")` designates the logical region for the entity; `@Id` designates each entity's key. These two annotations describe how data is mapped. They do not instruct Spring to create files, enable disk writes, or replicate data. The repository is an access abstraction; durability is still determined by the adapter and backend.

## 3. Why Does Restarting Cause Data to Disappear?

The typical lifecycle of an application using the Map adapter can be broken into steps:

1. The JVM starts and Spring creates the `ApplicationContext`.
2. KeyValue configuration creates the adapter along with an in-memory Map store.
3. The application writes entries into the Map via a repository or template.
4. Subsequent reads in the same store find the newly written entries.
5. When the process terminates, the operating system reclaims the process's memory. The in-memory store is not saved as a recoverable copy.
6. When the application starts again, the JVM and configuration create a new store. The new store starts empty until the application writes data to it.

This outcome can be illustrated by an example:

```java
// During the first run:
repository.save(new Session("session-42", "user-7"));

boolean existsBeforeRestart = repository.findById("session-42").isPresent();
// true: the entry is present in the current process's Map.
```

After stopping and restarting the application, without reloading data from another source:

```java
// During a new run, with a new Map store:
boolean existsAfterRestart = repository.findById("session-42").isPresent();
// false: the previous entry is not restored from the earlier run.
```

This result is the expected behavior of an in-memory Map store, not a bug in `CrudRepository` or a sign that `save()` failed. A successful `save()` only confirms that the operation on the current store completed.

### ApplicationContext Restart vs. JVM Restart

These two events differ in scope:

| Event | What happens to the default Map store |
| --- | --- |
| Creating a new repository while using the same adapter/store | Data remains there because the store has not changed. |
| Recreating `ApplicationContext` and creating a new adapter/store in the same JVM | The new store is normally empty. If the application explicitly reuses the same Map object, data may remain while the JVM continues running. |
| Restarting the JVM process | The old process's memory is gone; the old Map store disappears with the process. |
| Starting a new container or machine | If only an in-container/in-process Map is used, the new store does not have the previous process's data. |

The deciding factor is the lifecycle of the store object and the process that owns it. With the default configuration, do not rely on preserving a Map object across restarts. Creating a new adapter usually also means creating a new store, unless the application explicitly supplies the adapter with a shared store that remains alive within the same JVM.

## 4. Situations That Can Cause Data Loss

An intentional restart is only one case. Any event that terminates or replaces the process can wipe out Map data:

- Deploying a new version and restarting the application.
- A container being stopped, replaced, or rescheduled onto another node.
- The process crashing due to a fatal error or being killed by the operating system.
- The JVM stopping due to running out of memory (`OutOfMemoryError`) or operational action.
- Server reboot, power loss, or node reclamation.
- Scaling instances up or down and routing requests to a different process.

In these cases, data that has not been written to a durable backend has no source from which to recover. Graceful shutdown can close resources in an orderly sequence, but a clean shutdown by itself does not automatically write the Map to disk.

## 5. Data Scope When Running Multiple Instances

Each JVM process has its own memory space. If two instances of the same application are deployed, each instance creates its own Map store:

```mermaid
flowchart TB
    CLIENT[Client / Load Balancer]
    CLIENT --> APP1[Instance A]
    CLIENT --> APP2[Instance B]
    APP1 --> MAP1[Map store A]
    APP2 --> MAP2[Map store B]
    MAP1 -. independent data .- MAP2
```

Suppose the first request is routed to instance A and saves `session-42`. The next request may be routed to instance B. Instance B looks in its own Map and does not find the entry A just saved. Results can vary depending on which instance handles the request, causing hard-to-reproduce bugs if the application assumes all instances share a single data store.

Sticky sessions on a load balancer can encourage a client to return to the same instance repeatedly, but they do not turn a Map into a shared store and do not protect data if that instance is replaced. Sticky sessions are merely a request-routing strategy; they provide neither persistence nor replication.

If data must be shared across multiple instances, use a backend accessed by all instances together, such as Redis or an appropriate database. Each instance then uses an adapter/connection to the same configured backend. You must also evaluate availability, consistency, recovery capabilities, and persistence configuration of that backend.

## 6. Concurrency Safety Does Not Equal Durability

The default Map adapter uses a Map structure that supports concurrent access, typically `ConcurrentHashMap`. This makes operations on the Map structure safer when accessed concurrently by multiple threads. However, there are three distinct concepts:

| Capability | Meaning | Does an in-memory Map provide it automatically? |
| --- | --- | --- |
| Thread safety | Multiple threads can access the data structure under the Map's concurrency guarantees. | Yes, at the level of the Map structure used. |
| Transactions | A group of operations executes with atomicity and rollback guarantees as requested. | Cannot be inferred merely from using `ConcurrentHashMap`. |
| Durability | Data remains recoverable after the process or machine stops. | No, for the default Map store. |

For example, a read-modify-write flow can consist of multiple steps. Thread safety of individual Map calls does not automatically turn the entire sequence into a transaction. Likewise, multiple threads observing a newly written entry does not mean that entry has been persisted to disk.

## 7. Memory Limits and Entry Lifecycle

A Map store consumes the process's RAM. As the number of entries or value sizes grow, heap usage increases as well. If the application does not remove entries that are no longer needed, the Map can retain references to them and prevent memory from being reclaimed as expected.

Several points to account for:

- **Capacity:** estimate the entry count, average value size, and object/Map overhead.
- **Lifecycle:** determine when an entry should be updated or deleted. Do not assume the Map automatically expires entries by TTL unless a specific expiration mechanism is implemented.
- **Process limits:** Map memory shares the heap with the rest of the application; growing data can increase GC pressure or lead to heap exhaustion.
- **Observability:** monitor entry counts, heap usage, data growth rate, and read/write operation ratios.
- **Cleanup:** remove entries when no longer needed and test creation, update, expiration, and deletion paths.

The Map adapter is a sensible choice for small, short-lived, recreatable data. It is not suitable as the primary data source for shopping carts, orders, sessions, or business state that must survive deployments, unless the application explicitly accepts data loss and provides a corresponding recreation mechanism.

## 8. When Is the Map Adapter the Right Choice?

The Map adapter is valuable in situations where simplicity and development speed matter more than durability:

- Hands-on exercises to understand entities, keyspaces, IDs, repositories, and `KeyValueTemplate`.
- Prototypes or demos whose sample data is regenerated on every startup.
- Temporary in-process caches when the application can refetch data from the primary source.
- Testing services or repositories without setting up an external database.
- Internal tools whose data only needs to live for a single run.

Even with caches, define clearly how cache misses will be handled. The application must have an authoritative source of data or a regeneration workflow; the Map should not become the sole holder of critical data if that data needs to outlive the process.

## 9. When Data Must Survive Restarts

If data must survive deployments, crashes, or instance replacements, choose a backend with durable storage capabilities. Spring Data KeyValue provides the abstraction and extension points; the module itself does not turn an in-RAM Map into a durable store.

Several design directions:

| Need | Approach |
| --- | --- |
| Business data requiring long-term retention, querying, and relational constraints | Use a relational database with Spring Data JPA or JDBC. |
| Document data requiring document-structure querying | Use MongoDB with Spring Data MongoDB. |
| Key-value data shared over the network, needing TTL or Redis structures | Use Spring Data Redis and configure Redis for persistence, replication, and recovery needs. |
| Continuing with the KeyValue model on another backend | Provide an adapter/store suited to the backend and verify read, write, delete, query, and durability semantics. |
| Transient, recreatable data needed only within one process | Continue using the Map adapter. |

A backend that supports persistence also requires proper configuration. For instance, Redis persistence and replication mechanisms come with their own policies and trade-offs. Switching to Redis alone is not enough to conclude every write is protected against every failure. Define maximum acceptable data loss, snapshot/AOF policies, backups, replication, and recovery procedures.

If implementing a custom adapter, verify at least the following behaviors:

1. Where are entries written, and does data survive restarts?
2. Can multiple instances access the same data?
3. When is a write acknowledged as successful: in memory, after writing to a log, or after the backend confirms durability?
4. What happens if the backend loses connectivity mid-operation or the process stops during a write?
5. Are there mechanisms for backup, restore, migration, and error observability?

## 10. Verifying Data Loss Behavior with a Small Experiment

You can verify the Map adapter's limitation with a manual experiment:

1. Start the application with Map repositories and a `SessionRepository`.
2. Save an entity with a fixed ID, such as `session-42`.
3. Read the entity back in the same run and confirm the repository finds the data.
4. Stop the application process completely.
5. Start the application again without seeding data and without connecting an external backend.
6. Look up `session-42` again; the repository will not find the entry from the previous process.

The code snippet illustrates the two checks across runs:

```java
// After saving during the first run:
repository.save(new Session("session-42", "user-7"));
boolean foundInFirstRun = repository.findById("session-42").isPresent();
// true

// During the next run, without running save/seed before the check:
boolean foundInSecondRun = repository.findById("session-42").isPresent();
// false
```

The two checks belong to two separate runs. If placed consecutively in the same process and the same store, the second value remains `true` because the entry is still in the Map. When testing, ensure the old process has stopped and the new run does not reload data from fixtures, files, or another backend.

A common demo mistake is having the application auto-generate sample data on every startup. After a restart, the data reappears, leading learners to believe the Map preserved it. In reality, the application created a new entry with the same ID. To tell them apart, inspect seeding logs, entity creation timestamps, or disable sample data initialization during the second run.

## 11. Design Principles to Remember

- Treat the Map store as transient data tied to the lifetime of the store object and its owning process.
- Do not interpret the result of `save()` as a guarantee of durable persistence.
- Do not use the default Map as the sole data source for business data that must be recovered after a restart.
- Do not assume application instances share the same Map or automatically synchronize data.
- Distinguish thread safety, transactions, and durability; one property does not automatically confer the other two.
- Define capacity limits, deletion policies, and data recreation strategies.
- When persistence is needed, select a backend and configure recovery mechanisms based on the data loss tolerance accepted by the business.

Understanding the lifecycle of in-process data helps you use the Map adapter for its intended purpose. It is a great tool for learning and experimenting with the KeyValue abstraction, while requirements for long-term storage, multi-instance sharing, and failure recovery must be solved with a backend offering appropriate durability.
