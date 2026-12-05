# Boundaries of KeyValue Infrastructure Reuse in Spring Data Redis

Spring Data Redis builds on several shared Spring Data KeyValue abstractions to provide Repositories for key-value data. As a result, applications can keep a familiar workflow with Repositories, entity metadata, and templates, while the Redis adapter translates operations into Redis-appropriate commands. However, Redis also offers dedicated capabilities such as hashes, secondary indexes, TTLs, keyspace notifications, geospatial indexes, and native Redis data structures. These capabilities sit within the Redis module boundary and are not universal guarantees of every `KeyValueAdapter`.

In the `SPRING_DATA_KEY_VALUE` module, learning `KeyValueOperations`, `KeyValueTemplate`, `KeyValueAdapter`, and Repositories provides the foundation for understanding how Spring Data Redis reuses that infrastructure. The goal is to recognize which parts are portable across backends, which parts depend on Redis, and how to pick the right abstraction when integrating into a Spring Boot application.

## 1. Two Layers of Responsibility: Generic KeyValue vs. Redis-Specific

Spring Data KeyValue provides a common model for operating on entities by keyspace and key. Spring Data Redis adopts that model and adds a Redis-tailored adapter and mapping layer.

| Layer | Typical Components | Responsibility |
|---|---|---|
| Application | Services, Repository interfaces | Expresses business operations and accesses entities |
| Spring Data Repository | Repository proxy, CRUD/query infrastructure | Creates proxies, handles CRUD and query methods per module capabilities |
| KeyValue abstraction | `KeyValueOperations`, `KeyValueTemplate`, `KeyValueAdapter` | Standardizes the API for operating on keyspaces, keys, and values |
| Redis integration | `RedisKeyValueAdapter`, `RedisKeyValueTemplate`, Redis mapping/conversion | Translates KeyValue operations into Redis storage and queries |
| Redis client | `RedisOperations`, `RedisTemplate`, connection factory | Provides Redis commands and data structure operations |
| Redis server | Hash, Set, String, Sorted Set, GEO, and other structures | Stores data and executes operations on the backend |

```mermaid
flowchart TD
    A[Application service] --> B[PersonRepository]
    B --> C[Spring Data Repository proxy]
    C --> D[KeyValue repository infrastructure]
    D --> E[KeyValueOperations]
    E --> F[RedisKeyValueTemplate]
    F --> G[RedisKeyValueAdapter]
    G --> H[RedisOperations / RedisTemplate]
    H --> I[Redis server]
```

The diagram shows the architectural boundaries at a conceptual level. Details of target repositories, mapping converters, and bean factory wiring may vary across Spring Data Redis versions. The stable takeaway is that the entity-oriented Repository API connects to Redis through the KeyValue layer and a specialized adapter.

## 2. What Is Reused from Spring Data KeyValue

Common concepts and contracts that are typically reused include:

- **Repository abstraction:** the application declares an interface parameterized by entity and ID, and Spring Data generates a proxy.
- **CRUD semantics:** operations such as save, find by ID, count, and delete are expressed through the Repository/operations API.
- **Keyspace and ID:** data is organized by an entity type's namespace together with each value's identifier.
- **Template/adapter boundary:** the template coordinates operations; the adapter performs the work against the backend.
- **Metadata and conversion infrastructure:** the mapping layer identifies the entity, its ID, and property conversions per module configuration.
- **Query method infrastructure:** Repository method names can be parsed to construct queries if the module/backend supports those conditions.

Thanks to this abstraction, a service can depend on `PersonRepository` rather than issuing raw Redis commands for every CRUD operation. That reduces coupling to Redis data structures in business code.

Reusing an abstraction does not mean every backend shares identical semantics. `saveAll`, query methods, transactions, atomicity, durability, and concurrency remain governed by the adapter and backend.

## 3. Redis-Specific Extensions

Redis is not merely a Map shared across processes. It is a data structure server with its own commands, types, and operational mechanisms. Spring Data Redis leverages these capabilities to provide:

| Redis Capability | How Spring Data Redis Represents It | Notes |
|---|---|---|
| Hash | Stores entity properties as field/value pairs | Fits hash-based entity mapping |
| Secondary index | Uses Redis structures for lookups by indexed properties | Requires declaring/indexing appropriate properties |
| TTL | Sets time-to-live for keys or entities | Expiration depends on Redis clocks and eviction mechanisms |
| Keyspace notifications | Receives notifications when keys expire or matching events occur | Requires configuring notifications and listeners appropriately |
| Geospatial | Uses Redis GEO and corresponding metadata | Applies only to coordinate data and compatible queries |
| Redis data structures | String, List, Set, Sorted Set, Hash, Stream, etc. | Accessed via Redis operations when Repositories cannot express them |

These capabilities are extensions of the Redis module. Do not expect `MapKeyValueAdapter` or an arbitrary custom adapter to provide Redis-style TTLs, geo queries, or secondary indexes.

## 4. Configuring Repositories for Redis

With Spring Data Redis, `@EnableRedisRepositories` enables repository scanning for Redis. In a Spring Boot application, `RedisConnectionFactory` is typically supplied by auto-configuration once the matching dependencies and connection properties are present.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.repository.configuration.EnableRedisRepositories;

@Configuration
@EnableRedisRepositories(basePackages = "com.example.people.repository")
public class RedisRepositoryConfiguration {
}
```

The specified package should contain the Repository interfaces to register. If the application uses multiple backends or multiple Repository groups, separate scan packages and explicitly configure matching templates/connections to avoid binding a repository to the wrong backend.

Repository example:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByFirstname(String firstname);
}
```

`findById` is already inherited from `CrudRepository`, so it does not need to be redeclared in the interface. `findByFirstname` is a derived query method; for Redis to execute lookups by this property, a matching index must be configured on the entity.

## 5. Redis Entities with `@RedisHash`

Spring Data Redis provides `@RedisHash` to mark an entity stored as an aggregate in Redis and specify its keyspace. `@Id` marks the identifier property.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.redis.core.RedisHash;
import org.springframework.data.redis.core.index.Indexed;

@RedisHash("people")
public class Person {

    @Id
    private String id;

    @Indexed
    private String firstname;

    private String lastname;

    protected Person() {
    }

    public Person(String id, String firstname, String lastname) {
        this.id = id;
        this.firstname = firstname;
        this.lastname = lastname;
    }

    public String getId() {
        return id;
    }

    public String getFirstname() {
        return firstname;
    }

    public String getLastname() {
        return lastname;
    }
}
```

In this example:

- `@RedisHash("people")` defines the aggregate's keyspace.
- `@Id` defines the entity's ID.
- `@Indexed` instructs Spring Data Redis to maintain a secondary index for the `firstname` property.
- `lastname` is not indexed in this example.

The Redis Repository can save the entity and query by indexed properties. Do not assume every property on an object is efficiently searchable merely because the entity is stored as a hash.

## 6. Query Methods Rely on Secondary Indexes

For `PersonRepository.findByFirstname(...)`, Spring Data Redis needs an index structure for the `firstname` property. The `@Indexed` annotation enables the Redis module to maintain the index for lookups.

```java
Person person = new Person("P-100", "An", "Nguyen");
personRepository.save(person);

List<Person> people = personRepository.findByFirstname("An");
```

When saving an entity, the Redis integration updates entity data and associated indexes according to the module's mechanism. When querying, the adapter uses the index to locate matching IDs and then reads the corresponding entities.

This has several consequences:

- Properties used in queries must be indexed as required by the query.
- Adding or changing index annotations may require handling pre-existing data/indexes.
- Deleting an entity must clean up related indexes.
- Write overhead increases when maintaining many secondary indexes.
- Indexes may need rebuilding or reconciliation if data is modified directly outside Spring Data Redis.

The query method parser can understand the name `findByFirstname`, but execution capability comes from Redis-specific query/index support. This is not a general guarantee of `KeyValueOperations`.

## 7. TTL and Entity Lifecycle in Redis

Redis supports time-to-live (TTL) on keys. Spring Data Redis provides ways to configure TTL at the entity or property level.

You can set a default TTL for an entity using `@RedisHash`:

```java
@RedisHash(value = "sessions", timeToLive = 1800)
public class UserSession {

    @Id
    private String id;

    private String userId;
}
```

The `timeToLive` value in `@RedisHash` is expressed in seconds. For per-entity dynamic TTLs, you can place `@TimeToLive` on a property or method:

```java
import java.util.concurrent.TimeUnit;

import org.springframework.data.redis.core.TimeToLive;

@TimeToLive(unit = TimeUnit.SECONDS)
private Long expiration;
```

TTL fits sessions, cache entries, temporary tokens, or expiring data. Define clearly what happens when TTL is unset, zero, or modified during an entity update.

TTL is a Redis capability, not a property of the generic KeyValue abstraction. `MapKeyValueAdapter` does not automatically expire data based on Redis annotations.

## 8. Keyspace Notifications and Expiration Events

Redis can emit keyspace notifications when keys expire. Spring Data Redis can use these notifications to publish application events such as entity expiration events.

To receive notifications reliably, pay attention to the following:

1. The Redis server must enable the required keyspace notification types.
2. Spring Data Redis must be configured to listen for the corresponding events.
3. The application must register appropriate listeners and handle the event payload.
4. Understand that notifications may arrive after TTL reaches 0 due to how the Redis server processes expirations.

Spring Data Redis can retain a temporary phantom copy of the entity to supply entity contents in expiration events after the primary key is deleted. This mechanism consumes extra memory and has a lifecycle tied to TTL. Check expiration event configuration and your module version's behavior before relying on event payloads.

Do not treat expiration notifications as a millisecond-accurate execution scheduler. If business logic requires strict deadlines or guaranteed delivery, use an appropriate persistent scheduler or queue.

## 9. Geospatial and Other Redis-Specific Indexes

Spring Data Redis supports geospatial indexing via `@GeoIndexed` on an appropriate location property. This capability builds on Redis GEO, distinct from ordinary property indexes.

Conceptual example:

```java
import org.springframework.data.redis.core.index.GeoIndexed;
import org.springframework.data.geo.Point;

@GeoIndexed
private Point location;
```

Geo indexes are useful when an application needs to find locations near coordinates or within a region. Data types, query construction, and distance bounds must follow Spring Data Redis's geospatial API.

Indexes such as `@Indexed` and `@GeoIndexed` are Redis-specific utilities. They are not part of `KeyValueOperations`'s general CRUD contract and cannot be ported directly to the Map adapter without implementing equivalent logic yourself.

## 10. When to Use Repository/KeyValueTemplate vs. RedisOperations?

Spring Data Redis provides both entity-oriented Repositories and direct Redis manipulation APIs. Choose the API by workload:

| Need | Abstraction to Consider | Reason |
|---|---|---|
| Entity CRUD by ID | Redis Repository | Business code works with domain objects |
| Storing entities by keyspace and mapping metadata | Redis KeyValue template/repository | Reuses mapping and KeyValue abstractions |
| Searching by properties with secondary indexes | Redis Repository with matching indexes | The module manages indexes and entity mapping |
| Setting per-entity TTLs | `@RedisHash` or `@TimeToLive` | Expresses entity lifecycle in the mapping layer |
| Manipulating Redis List/Set/Sorted Set/Stream | `RedisOperations` or `RedisTemplate` | Accesses specialized Redis structures |
| Pipelines, Lua scripts, or custom Redis commands | Redis client operations | Requires direct control over Redis commands and semantics |
| Atomic multi-key updates via script | Redis scripting/transaction API | Requires atomicity mechanisms provided by Redis |

Example service using a Repository for entities:

```java
public Person register(Person person) {
    return personRepository.save(person);
}
```

Meanwhile, an operation on a Redis Set may require `RedisOperations`:

```java
public void addOnlineUser(String userId) {
    redisTemplate.opsForSet().add("online-users", userId);
}
```

`redisTemplate` must be configured with serializers suitable for keys and values. The second snippet operates directly on a Redis Set rather than an entity Repository. Avoid forcing every Redis operation into a Repository when the business logic fundamentally relies on Redis data structures or commands.

## 11. What Not to Infer from the KeyValue Abstraction

The fact that Spring Data Redis reuses KeyValue infrastructure does not guarantee the following properties universally:

- **Transactions:** `KeyValueOperations` does not create transactions automatically. Redis transactions require configuring connections/templates and an appropriate transaction manager; verify whether Repository operations participate in the same transaction.
- **Batch atomicity:** `saveAll` does not automatically mean all entities are written all-or-nothing.
- **Query support:** the parser understanding a query method does not mean the backend can query every property. Redis requires explicit indexes or dedicated mechanisms.
- **Durability:** Redis has RDB/AOF and distinct persistence policies; actual durability depends on server configuration, replication, and operations.
- **Expiration events:** TTL does not guarantee the application will receive notifications if keyspace notifications are not configured.
- **Concurrency:** individual Redis commands have their own semantics; a sequence of multiple commands is not automatically atomic without appropriate transactions or scripts.
- **Portability:** a Repository may switch backends if it uses only the shared contract, while queries, indexes, TTLs, and specialized structures may require redesign.

Treat `KeyValueOperations` as a shared API boundary, while deriving concrete guarantees from the adapter and backend.

## 12. Integrating in Spring Boot

In a Spring Boot application, the Spring Data Redis dependency together with connection properties usually lets auto-configuration provide `RedisConnectionFactory` and client beans. The application only needs to enable Redis Repositories on the appropriate package if not relying on project auto-enablement mechanisms.

Simple configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.repository.configuration.EnableRedisRepositories;

@Configuration
@EnableRedisRepositories(basePackages = "com.example.people.repository")
public class RedisConfiguration {
}
```

Redis connection settings can be placed in `application.yml` under the Spring Boot property prefix in use. Never hard-code passwords or credentials in source code.

If the application needs multiple Redis connection factories, multiple databases, or different clusters, configure template/repository groups explicitly and verify which bean is injected into each Repository group. Do not rely on default beans when multiple backends are present.

## 13. Testing the KeyValue and Redis Boundary

Split tests by layer so it is clear what is reused and what must be verified against Redis:

1. **Service unit tests:** mock the Repository or `KeyValueOperations` to verify business logic independent of Redis commands.
2. **Repository integration tests:** run `@EnableRedisRepositories` against a Redis test instance to test proxies, mapping, and CRUD.
3. **Index tests:** save entities with `@Indexed`, query by property, and verify results/indexes update on modification or deletion.
4. **TTL tests:** configure a short TTL and verify keys expire according to Redis semantics; avoid tests sensitive to overly tight timing windows.
5. **Expiration event tests:** enable keyspace notifications, confirm listeners receive events, and understand phantom copy behavior if enabled.
6. **Redis operations tests:** test List/Set/Sorted Set structures or scripts when the application uses the Redis API directly.
7. **Transaction/concurrency tests:** test against a real Redis backend and real transaction configuration rather than inferring from mocks or the Map adapter.
8. **Serialization tests:** verify key/value serializers, mapping converters, and compatibility reading data written by previous versions.

Testing with `MapKeyValueAdapter` works well for verifying general KeyValue repository logic in memory. It does not replace Redis integration tests for indexes, TTLs, keyspace notifications, Redis commands, transactions, or durability.

## 14. Decision Path for Choosing Abstractions in an Application

When integrating Spring Data Redis into an application after learning Spring Data KeyValue, you can make decisions in this order:

1. **Identify whether the data is an entity or a Redis structure:** if it is an aggregate/domain entity, start with a Redis Repository; if it is a counter, leaderboard, set membership, or stream, look at Redis operations.
2. **Identify query patterns:** if lookups by property are needed, design `@Indexed` or suitable indexes before writing query methods.
3. **Identify lifecycle rules:** if data has a TTL, choose `@RedisHash(timeToLive=...)` or `@TimeToLive`; if expiration callbacks are needed, configure notifications explicitly.
4. **Identify atomicity requirements:** if multiple commands must succeed together, choose Redis transactions or Lua scripts and test them on the backend.
5. **Identify persistence requirements:** inspect RDB/AOF, replication, backup, and recovery of the Redis deployment.
6. **Keep services at the right abstraction:** use Repositories for entity CRUD; use `RedisOperations` when Redis-specific structures or commands are needed.

## 15. Takeaways

- Spring Data Redis reuses Repository/KeyValue concepts and infrastructure while providing Redis-specific adapters, templates, and mappings.
- `KeyValueOperations`, `KeyValueTemplate`, and `KeyValueAdapter` form the shared boundary; Redis-specific implementations translate operations into Redis commands and structures.
- `@EnableRedisRepositories` enables repository scanning; `@RedisHash` defines the keyspace and `@Id` defines the ID.
- Property queries require appropriate indexes such as `@Indexed`; parsing a method name does not automatically enable arbitrary querying on Redis.
- `@TimeToLive` and `@RedisHash(timeToLive=...)` leverage Redis expiration; keyspace notifications require separate configuration.
- `@GeoIndexed`, secondary indexes, expiration events, and Redis data structures are capabilities specific to the Redis module/backend.
- Use Repositories for entity CRUD; use `RedisOperations`/`RedisTemplate` for Redis Lists, Sets, Streams, scripts, pipelines, or specialized commands.
- Do not infer shared transactions, batch atomicity, durability, concurrency, or general query support from the KeyValue abstraction.
- Map adapter tests do not replace real Redis integration tests for indexes, TTLs, notifications, transactions, and serialization.
