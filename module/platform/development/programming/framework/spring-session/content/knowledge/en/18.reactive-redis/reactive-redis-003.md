# ReactiveRedisConnectionFactory, ReactiveRedisOperations, and Serializers

In a Spring WebFlux application, Redis access should preserve the reactive model from the connection layer through the business layer. `ReactiveRedisConnectionFactory` provides non-blocking Redis connections; `ReactiveRedisOperations` defines data operations returning `Mono` or `Flux`; `ReactiveRedisTemplate` is the standard implementation of this interface and performs serialization/deserialization according to a `RedisSerializationContext`.

The three components have distinct responsibilities:

- `ReactiveRedisConnectionFactory` manages creating reactive connections to Redis, typically implemented by Lettuce.
- `ReactiveRedisOperations` provides a high-level API for values, hashes, lists, sets, sorted sets, and other Redis data structures.
- Serializers define how keys, values, and hash fields are converted to bytes for storage in Redis and restored when read.

Spring Session can use this same reactive infrastructure to store `WebSession` via `ReactiveRedisSessionRepository`. When configured this way, the WebFlux application continues working with `WebSession`, while the repository uses `ReactiveRedisOperations` to persist session data in a shared Redis store. Serializer configuration for business caches and serializer configuration for Spring Session should be understood separately to avoid unintended data format changes.

## 1. Reactive Redis Access Architecture

### 1.1. Data Flow

```mermaid
flowchart TD
    App[WebFlux Service or Controller]
    Ops[ReactiveRedisOperations]
    Template[ReactiveRedisTemplate]
    Context[RedisSerializationContext]
    Factory[ReactiveRedisConnectionFactory]
    Lettuce[Lettuce reactive driver]
    Redis[(Redis server / cluster)]
    App --> Ops
    Ops --> Template
    Template --> Context
    Template --> Factory
    Factory --> Lettuce
    Lettuce --> Redis
```

The application calls the high-level API on `ReactiveRedisOperations`. `ReactiveRedisTemplate` converts keys/values into Redis data representation according to the serialization context, acquires a connection from the factory, executes the command, and converts the result back into Java types. Results are represented as `Mono<T>` for zero or one element and `Flux<T>` for a sequence of elements.

Do not pass a synchronous `RedisConnection` into a WebFlux flow and invoke blocking commands. A single blocking command can hold an event-loop thread, slowing down many other requests handled on that thread. Use the reactive driver and reactive APIs throughout the processing path.

### 1.2. Distinguishing Truly Reactive from Merely Returning `Mono`

A method returning `Mono` does not automatically guarantee that everything inside it is non-blocking. If a service calls blocking JDBC, `Thread.sleep`, synchronous `RedisTemplate`, or `.block()` before returning a `Mono`, the flow can still block a thread.

Reactiveness must be maintained from the I/O source to the response:

1. Use `ReactiveRedisConnectionFactory` and `ReactiveRedisOperations`.
2. Compose results with Reactor operators such as `map`, `flatMap`, `then`, and `zip`.
3. Return `Mono`/`Flux` to the WebFlux controller.
4. Let the framework subscribe to the pipeline during request processing.
5. Do not call `subscribe()` manually in business services and do not call `.block()` on the request path.

## 2. `ReactiveRedisConnectionFactory`

### 2.1. Contract and Role

`org.springframework.data.redis.connection.ReactiveRedisConnectionFactory` is the factory interface for reactive Redis connections. It provides methods such as `getReactiveConnection()` and `getReactiveClusterConnection()` to obtain the corresponding connection. This interface has been available since Spring Data Redis 2.0 and is a thread-safe abstraction.

The common implementation is `LettuceConnectionFactory`. Lettuce is built on Netty and provides a reactive Redis API suitable for WebFlux. The factory is managed as a Spring bean so the application and templates can share it.

The factory is not a session repository, does not define application data types, and does not choose serializers by itself. It only provides connections to Redis. Key/value encoding responsibilities belong to `RedisSerializationContext` or repository configuration.

### 2.2. Configuring with Spring Boot

In a Spring Boot application, the simplest approach is to add the appropriate Redis dependency and configure the connection:

```yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      # username: app-user
      # password: ${REDIS_PASSWORD}
      # connect-timeout: 2s
```

Spring Boot auto-configuration can create a `RedisConnectionFactory` backed by Lettuce; this factory also provides reactive connections for WebFlux. You do not need to declare a second `LettuceConnectionFactory` manually if auto-configuration already provides a suitable factory.

In production environments, credentials should come from a secret manager or environment variables. Configure TLS, ACLs, database index, cluster/sentinel, and timeouts according to the actual infrastructure. Do not log passwords or URIs containing credentials.

### 2.3. Declaring the Factory Manually

If not using auto-configuration, you can declare a Lettuce factory:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class ReactiveRedisConfiguration {

    @Bean
    ReactiveRedisConnectionFactory reactiveRedisConnectionFactory() {
        return new LettuceConnectionFactory("localhost", 6379);
    }
}
```

`LettuceConnectionFactory` implements `ReactiveRedisConnectionFactory`. The factory lifecycle must be managed by Spring; do not create a new factory per request or per service call. When an application needs both synchronous and reactive operations, consider sharing the same properly configured factory instead of opening unnecessary extra connection groups.

### 2.4. Standalone, Cluster, and Topology Connections

`getReactiveConnection()` provides a reactive connection to Redis; `getReactiveClusterConnection()` is for Redis Cluster when the driver and topology are configured to support it. Using a cluster is not just changing a host: you must configure seed nodes, hash-slot routing, redirect policies, timeouts, and behavior when nodes or shards disconnect.

In most applications, you do not need to call these two methods directly. `ReactiveRedisTemplate` uses the factory and manages connection operations. Use the low-level connection API only when you need a command or command group not yet supported by the high-level abstraction. When using a callback through a template, let the template manage the connection lifecycle; do not close the connection manually inside the callback.

## 3. `ReactiveRedisOperations` and `ReactiveRedisTemplate`

### 3.1. Interface and Implementation

`ReactiveRedisOperations<K, V>` is the reactive Redis access interface. `ReactiveRedisTemplate<K, V>` implements this interface. The two generic parameters represent the key and value types the template expects at the Java layer; serializers are responsible for converting them to the corresponding byte representation in Redis.

The template performs serialization/deserialization automatically while managing connection usage. It is thread-safe once configured and can be injected and reused by multiple services.

Example creating a string template:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;

@Configuration
public class ReactiveRedisTemplateConfiguration {

    @Bean
    ReactiveStringRedisTemplate reactiveStringRedisTemplate(
            ReactiveRedisConnectionFactory connectionFactory) {
        return new ReactiveStringRedisTemplate(connectionFactory);
    }
}
```

`ReactiveStringRedisTemplate` is a convenience template using string serialization for keys and values. It is well suited for simple caches, string counters, or data the application has already converted to text.

### 3.2. Operation Groups

`ReactiveRedisOperations` provides views by Redis data type:

| API | Redis Structure | Use Case |
|---|---|---|
| `opsForValue()` | String/value | Caching a single value, counters, reference tokens |
| `opsForHash()` | Hash | A record with multiple fields |
| `opsForList()` | List | Ordered lists, simple queues |
| `opsForSet()` | Set | Collection of unique elements |
| `opsForZSet()` | Sorted set | Rankings or scored data |
| `opsForStream()` | Stream | Event streams and consumer groups when configured appropriately |

There are also key operations, expiration, transactions, and low-level callbacks. Choose the structure based on the queries you need to perform; do not use a single Redis hash for every kind of data if independent value storage or TTLs are important requirements.

### 3.3. Reactive Service Example

Suppose the application stores a small shopping cart snapshot in Redis for 15 minutes:

```java
import java.time.Duration;

import org.springframework.data.redis.core.ReactiveRedisOperations;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class CartCacheService {

    private final ReactiveRedisOperations<String, CartSnapshot> redis;

    public CartCacheService(ReactiveRedisOperations<String, CartSnapshot> redis) {
        this.redis = redis;
    }

    public Mono<Boolean> save(String cartId, CartSnapshot snapshot) {
        String key = "portal:cart:" + cartId;
        return this.redis.opsForValue()
            .set(key, snapshot, Duration.ofMinutes(15));
    }

    public Mono<CartSnapshot> find(String cartId) {
        String key = "portal:cart:" + cartId;
        return this.redis.opsForValue().get(key);
    }

    public Mono<Boolean> delete(String cartId) {
        String key = "portal:cart:" + cartId;
        return this.redis.delete(key).map(deleted -> deleted > 0);
    }
}
```

`CartSnapshot` is an application DTO; the serializer in the next section determines how the object is written and read. The methods return `Mono` so callers can compose them with business logic. Do not call `subscribe()` inside `save`, `find`, or `delete`; if you subscribe manually in the service, errors may not propagate to the caller and the request may complete before the work finishes.

A WebFlux controller can return the publisher directly:

```java
@RestController
@RequestMapping("/api/carts")
public class CartController {

    private final CartCacheService cache;

    public CartController(CartCacheService cache) {
        this.cache = cache;
    }

    @GetMapping("/{cartId}")
    public Mono<CartSnapshot> find(@PathVariable String cartId) {
        return this.cache.find(cartId);
    }
}
```

If Redis does not have the key, `opsForValue().get` returns `Mono.empty()`, not a `null` emission. Use `switchIfEmpty` if you need to fall back to a database or return 404. Reactive Streams do not allow emitting a `null` element.

### 3.4. Composing Operations

Multiple Redis operations can be composed in the same pipeline:

```java
public Mono<CartSnapshot> findOrCreate(String cartId) {
    return find(cartId)
        .switchIfEmpty(Mono.defer(() -> loadFromDatabase(cartId)
            .flatMap(snapshot -> save(cartId, snapshot).thenReturn(snapshot))));
}
```

`Mono.defer` defers creating the fallback pipeline until subscription time. `flatMap` chains the next asynchronous operation; `thenReturn` discards the boolean result of the write command and emits the loaded snapshot. When there are multiple independent operations, you can use `Mono.zip` or `Mono.when`, keeping in mind that reactive composition does not automatically create a Redis transaction.

### 3.5. `execute` and Low-Level Callbacks

When the high-level API does not support a required command, `ReactiveRedisOperations.execute(...)` lets you run a `ReactiveRedisCallback` on a reactive connection and returns `Flux<T>`. The template still manages serialization and the connection according to the callback contract.

Do not manage transactions manually inside the callback and do not call connection lifecycle methods such as `close()`. If Redis transactions are needed, use Spring Data Redis's appropriate transaction mechanism and understand the limits of Redis transactions; do not confuse them with distributed database transactions.

## 4. `RedisSerializationContext`

### 4.1. Serializers for Each Data Part

`RedisSerializationContext<K,V>` describes how to serialize and deserialize each part:

- Key: the Redis key name.
- Value: the value stored under the key.
- Hash key: field names inside a Redis hash.
- Hash value: values of fields in a hash.
- String: string serialization used in certain operations.

Each position has a `SerializationPair<T>`, consisting of a corresponding reader and writer. This matters because keys should usually be easily inspectable strings, whereas values may be JSON DTOs or byte arrays. You do not have to use the same serializer for every position.

### 4.2. Built-in String Context

If both keys and values are strings, use:

```java
RedisSerializationContext<String, String> context = RedisSerializationContext.string();
```

Or use `ReactiveStringRedisTemplate`, which applies string serialization by default. When data is a JSON string converted by the application itself, agree on who is responsible for JSON parsing to avoid double-serializing JSON.

### 4.3. Context for DTOs

For DTOs, you can create a dedicated `RedisSerializationContext`. The example below uses a custom `RedisSerializer<CartSnapshot>`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.data.redis.core.ReactiveRedisTemplate;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
public class CartRedisTemplateConfiguration {

    @Bean
    ReactiveRedisTemplate<String, CartSnapshot> cartRedisTemplate(
            ReactiveRedisConnectionFactory connectionFactory,
            CartSnapshotRedisSerializer cartSerializer) {

        var keyPair = RedisSerializationContext.SerializationPair
            .fromSerializer(new StringRedisSerializer());
        var valuePair = RedisSerializationContext.SerializationPair
            .fromSerializer(cartSerializer);

        RedisSerializationContext<String, CartSnapshot> context =
            RedisSerializationContext.<String, CartSnapshot>newSerializationContext()
                .key(keyPair)
                .value(valuePair)
                .hashKey(keyPair)
                .hashValue(valuePair)
                .build();

        return new ReactiveRedisTemplate<>(connectionFactory, context);
    }
}
```

This template explicitly fixes the value type as `CartSnapshot`. If you need a hash with multiple different field value types, use a template/serialization context tailored to that model rather than forcing every value into a single mismatched serializer.

## 5. Writing a Strongly Typed JSON Serializer

### 5.1. Stable DTO

Simple DTO example:

```java
public class CartSnapshot {

    private String cartId;
    private int itemCount;

    public CartSnapshot() {
    }

    public CartSnapshot(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() {
        return this.cartId;
    }

    public void setCartId(String cartId) {
        this.cartId = cartId;
    }

    public int getItemCount() {
        return this.itemCount;
    }

    public void setItemCount(int itemCount) {
        this.itemCount = itemCount;
    }
}
```

The DTO contains no entities, services, repositories, or request-lifecycle-dependent objects. It has a small structure and can stay compatible across application versions.

### 5.2. Implementing `RedisSerializer`

```java
import java.io.IOException;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.serializer.RedisSerializer;
import org.springframework.data.redis.serializer.SerializationException;
import org.springframework.stereotype.Component;

@Component
public class CartSnapshotRedisSerializer implements RedisSerializer<CartSnapshot> {

    private final ObjectMapper objectMapper;

    public CartSnapshotRedisSerializer(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper.copy();
    }

    @Override
    public byte[] serialize(CartSnapshot value) throws SerializationException {
        if (value == null) {
            return null;
        }
        try {
            return this.objectMapper.writeValueAsBytes(value);
        }
        catch (JsonProcessingException ex) {
            throw new SerializationException("Cannot serialize CartSnapshot", ex);
        }
    }

    @Override
    public CartSnapshot deserialize(byte[] source) throws SerializationException {
        if (source == null || source.length == 0) {
            return null;
        }
        try {
            return this.objectMapper.readValue(source, CartSnapshot.class);
        }
        catch (IOException ex) {
            throw new SerializationException("Cannot deserialize CartSnapshot", ex);
        }
    }
}
```

This serializer uses a fixed target type, so it does not need to read a class name from the payload. It also uses a copy of `ObjectMapper` so it can be configured for Redis data without mutating the mapper used for HTTP JSON. In a real project, verify constructors, Jackson modules, and missing-field handling according to your Jackson and Spring Data Redis versions.

### 5.3. Choosing a Serializer

| Serializer | Characteristics | When to Use |
|---|---|---|
| `StringRedisSerializer` | Converts strings to UTF-8 bytes | Keys, text, application-managed JSON strings |
| `JdkSerializationRedisSerializer` | Uses Java native serialization | Only when compatibility with existing Java-serialized data is needed and the classpath is tightly controlled |
| Jackson JSON serializer | Stores JSON, easy to inspect and supports schema evolution | DTOs with clear contracts requiring cross-version compatibility |
| Custom serializer | Full control over format and target types | Specialized data protocols or controlled migrations |
| Byte array/ByteBuffer | Does not automatically convert to business objects | When the application already manages its own binary format |

Spring Data Redis provides several serializers in the `org.springframework.data.redis.serializer` package. `RedisSerializer` typically operates on `byte[]`; the reactive serialization context also represents reader/writer pairs for reactive data. <Link url="https://docs.spring.io/spring-data/redis/reference/redis/template.html" title="Spring Data Redis: serialization and templates" />

### 5.4. Keys and Values Should Not Arbitrarily Share One Format

Keys should usually be human-readable strings like `portal:cart:cart-204`, which makes operations and diagnostics easier. Using JDK serialization for keys causes `redis-cli` to display unreadable bytes and hinders observability tools. Values can use JSON or a binary format depending on requirements.

Hash keys should also usually be stable field strings such as `cartId` and `itemCount`. Hash values need a serializer compatible with each value type. Choosing separate serializers for keys, values, hash keys, and hash values keeps the storage format transparent.

## 6. Reactive Redis and Spring Session WebFlux

### 6.1. Use `WebSession`, Not `HttpSession`

Spring WebFlux applications use `org.springframework.web.server.WebSession`. This is the session API for the reactive web stack. Spring Session integrates by providing a `WebSessionManager` backed by `ReactiveSessionRepository`, allowing multiple instances to share session state without relying on a single server's memory.

In this model:

- WebFlux manages `WebSession` within reactive requests.
- Spring Session provides `ReactiveSessionRepository`.
- `ReactiveRedisSessionRepository` stores sessions via `ReactiveRedisOperations`.
- `ReactiveRedisConnectionFactory` provides reactive Redis connections.

Do not bring Servlet's `HttpSession` or `SessionRepositoryFilter` into a pure WebFlux application. Those are two different integrations: Servlet uses `HttpSession`/`SessionRepositoryFilter`; WebFlux uses `WebSession`/`WebSessionManager`.

### 6.2. Configuring with `@EnableRedisWebSession`

Reactive Spring Session configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration(proxyBeanMethods = false)
@EnableRedisWebSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "portal:reactive-session"
)
public class ReactiveWebSessionConfiguration {

    @Bean
    ReactiveRedisConnectionFactory reactiveRedisConnectionFactory() {
        return new LettuceConnectionFactory("localhost", 6379);
    }
}
```

`@EnableRedisWebSession` creates a `WebSessionManager` backed by Redis and requires a `ReactiveRedisConnectionFactory`. `maxInactiveIntervalInSeconds` sets a default 30-minute timeout; `redisNamespace` separates this application's keys from other applications' namespaces. <Link url="https://docs.spring.io/spring-session/reference/web-session.html" title="Spring Session WebSession Integration" />

If using the Spring Boot starter for Spring Session Redis in a reactive application, auto-configuration may replace the need for manual annotation configuration. Choose one explicit configuration mechanism and verify that auto-configuration backs off when declaring `@EnableRedisWebSession`.

### 6.3. Configuring a Serializer for Spring Session

The serializer on `ReactiveRedisTemplate<String, CartSnapshot>` earlier only applies to that business cache template. It does not automatically mean the session repository uses the same template or the same data types.

To customize the Spring Session Redis attribute serializer, provide a `RedisSerializer<Object>` bean named exactly `springSessionDefaultRedisSerializer`. The reactive `RedisWebSessionConfiguration` uses this bean as the session repository's default serializer when present.

Example with a Jackson serializer:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;

@Configuration
public class SpringSessionSerializationConfiguration {

    @Bean
    RedisSerializer<Object> springSessionDefaultRedisSerializer(ObjectMapper objectMapper) {
        return new GenericJackson2JsonRedisSerializer(objectMapper.copy());
    }
}
```

The bean name is part of the configuration contract. If a different name is used, Spring Session may continue using the default serializer. For applications storing `SecurityContext`, custom `UserDetails`, or specialized types, register the corresponding Spring Security Jackson modules/deserializers for your version. The Spring Session documentation describes this serializer bean and its required name for Redis sessions. <Link url="https://docs.spring.io/spring-session/reference/configuration/redis.html" title="Spring Session Redis: JSON serialization" />

Note: Jackson serializer class names can change across Spring Data Redis/Jackson generations. Use a serializer compatible with your project's BOM. Do not enable unrestricted polymorphic default typing just to deserialize arbitrary object types.

### 6.4. The Reactive Repository Is Not the Application's `ReactiveRedisOperations`

`ReactiveRedisSessionRepository` is a specialized session repository built on `ReactiveRedisOperations`. It manages key schemas, session IDs, timeouts, and session attributes according to Spring Session's rules.

A `ReactiveRedisTemplate` created by the application typically serves caches or business data. Sharing the same Redis server is normal, but separate namespaces and serializers to avoid overwriting session data. Do not manually write keys into Spring Session's internal namespace unless following the exact format and lifecycle the repository expects.

## 7. Save Mode and Write Timing

### 7.1. A Reactive Pipeline Does Not Mean Immediate Writing

A Redis command executes only when the reactive publisher is subscribed to. With Spring Session WebFlux, `WebSessionManager` coordinates with `ReactiveSessionRepository` to save session changes during the request lifecycle. Therefore, distinguish between:

- When the application builds the reactive pipeline.
- When the pipeline is subscribed to and commands actually run.
- When the session repository writes changes to Redis during the session save step.

Sessions created by `ReactiveRedisSessionRepository` can track changes and optimize by writing only the data that needs updating. This reduces write volume when attributes are read many times but modified only once.

### 7.2. `SaveMode`

Reactive Redis WebSession provides `SaveMode` to determine which attributes are written when a session is saved:

| Mode | General Behavior | Trade-off |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Writes only attributes that were set or modified | Default suitable for most applications; reduces writing unchanged data |
| `ON_GET_ATTRIBUTE` | Writes both read and modified attributes | May be needed when the app mutates mutable objects after reading without calling `setAttribute` again |
| `ALWAYS` | Writes all session attributes | Easy to reason about, but can increase payload size and write overhead |

`@EnableRedisWebSession` has a `saveMode` attribute; the default is `ON_SET_ATTRIBUTE`. It can be configured via the annotation or by customizing `ReactiveRedisSessionRepository` per your version's API. <Link url="https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/data/redis/config/annotation/web/server/EnableRedisWebSession.html" title="EnableRedisWebSession and SaveMode" />

With `ON_SET_ATTRIBUTE`, if you retrieve a mutable object from the session and mutate fields inside it without calling `session.setAttribute(...)` again, the repository may not detect that change. You can use immutable objects, re-set the attribute after editing, or choose an appropriate save mode. Do not choose `ALWAYS` merely to hide an unclear session-update pattern.

`SaveMode` determines the scope of attributes written; it is not an immediate flush mode. Reactive Redis WebSession does not provide the same `FlushMode.ON_SAVE`/`IMMEDIATE` options found in some Servlet Redis configurations. Do not copy Servlet repository flush settings to a reactive repository if the reactive API lacks that attribute.

Do not treat save mode as a business transaction or an optimistic locking mechanism. If multiple requests concurrently update a cart or checkout flow, design consistency at the business data layer.

## 8. Reactive Error Handling

### 8.1. Do Not Swallow Redis Errors

Connection, timeout, authentication, or serialization errors are represented as error signals in `Mono`/`Flux`. Use `onErrorMap`, `onErrorResume`, or an exception handler at an appropriate boundary to translate them into meaningful application errors.

Fallback example for an optional cache:

```java
public Mono<CartSnapshot> findCart(String cartId) {
    return this.cache.find(cartId)
        .onErrorResume(redisError -> this.cartRepository.findById(cartId));
}
```

This example is only appropriate when Redis is a cache and the database is the primary source of truth. If Redis is the authentication session store, never treat a Redis error like a missing session and silently grant a default authenticated state. For sessions, store errors must fail safely and be clearly observable.

### 8.2. Conditional Retries

Bounded retries can be used for transient connection errors:

```java
return redis.opsForValue().get(key)
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
        .filter(this::isTransientRedisFailure));
```

Do not retry infinitely and do not retry every error. Authentication failures, wrong serializers, or corrupt data usually do not resolve on retry. For write commands, check whether the operation is idempotent before retrying; some commands such as incrementing counters or appending to lists can cause duplicate effects.

### 8.3. Timeouts and Cancellation

Timeouts can be applied to a pipeline:

```java
return redis.opsForValue().get(key)
    .timeout(Duration.ofSeconds(2));
```

When a client cancels a request or a timeout occurs, the publisher may be cancelled. Do not rely on an incomplete reactive command to execute mandatory side effects. For work that must be guaranteed to run, use a durable queue or transactional/outbox mechanism.

### 8.4. Avoid `.block()` and `.subscribe()` in Services

Avoid these two patterns on the request path:

```java
// Wrong: blocks the thread processing the reactive request.
CartSnapshot snapshot = redis.opsForValue().get(key).block();

// Wrong: detaches execution from the pipeline and loses error propagation to the caller.
redis.opsForValue().delete(key).subscribe();
```

Instead, return the publisher:

```java
public Mono<Boolean> deleteCart(String key) {
    return redis.delete(key).map(count -> count > 0);
}
```

Subscribe only at an application boundary designed to own the subscription lifecycle, such as a managed worker or scheduler. WebFlux controllers should never manually subscribe to the publishers they return.

## 9. Security and Serializer Compatibility

### 9.1. Do Not Blindly Trust Redis Data

Redis typically resides on an internal network, yet it still requires protection via ACLs, authentication, TLS, and network segmentation. If an attacker can write payloads into Redis, serializers may receive untrusted data.

Java native serialization carries risks when deserializing untrusted payloads, especially when gadget classes exist on the classpath. Spring Data Redis recommends considering other formats such as JSON instead of native Java serialization in untrusted environments. JSON also requires controlling type metadata and avoiding overly broad polymorphic typing. <Link url="https://docs.spring.io/spring-data/redis/reference/redis/template.html" title="Spring Data Redis serialization security guidance" />

### 9.2. Compatibility Across Instances

In a multi-node cluster, all instances must use compatible formats:

- The same serializer or a reader capable of decoding existing formats.
- The same key prefix and namespace.
- The same DTO schema and missing-field handling.
- The same type metadata rules if JSON polymorphism is used.
- The same Spring Security module configuration if sessions store `SecurityContext`.

When changing serializers, deploy a compatible reader before the new writer. You can retain the old serializer during a transition period, use a version marker or new namespace, and drop support for the old format only after old sessions expire.

### 9.3. Do Not Reuse One Serializer Across Different Data Contracts

Cart caches, session data, and Pub/Sub messages may have different schemas and lifetimes. Using separate serializers per template or repository ensures changing one data type does not break the others. Separate namespaces by application and purpose to reduce key collision risks.

## 10. Testing Reactive Redis

### 10.1. Testing Serializer Round-Trips

Test the serializer independently first:

```java
@Test
void serializesAndDeserializesCartSnapshot() {
    CartSnapshot original = new CartSnapshot("cart-204", 3);

    byte[] bytes = serializer.serialize(original);
    CartSnapshot restored = serializer.deserialize(bytes);

    assertThat(restored.getCartId()).isEqualTo("cart-204");
    assertThat(restored.getItemCount()).isEqualTo(3);
}
```

Beyond round-trips, test missing fields, unknown fields, malformed payloads, and data written by older DTO versions. Do not only test serializing and deserializing the exact same version, as that misses rolling-deployment failures.

### 10.2. Testing Templates with StepVerifier

Example:

```java
StepVerifier.create(cartCacheService.save("cart-204", new CartSnapshot("cart-204", 3)))
    .expectNext(true)
    .verifyComplete();

StepVerifier.create(cartCacheService.find("cart-204"))
    .assertNext(snapshot -> assertThat(snapshot.getItemCount()).isEqualTo(3))
    .verifyComplete();
```

This test requires a real Redis test instance or a container started for tests. Use an isolated namespace and clean up data after runs so tests do not interfere with one another.

### 10.3. Testing Spring Session WebFlux

With `@EnableRedisWebSession` or Boot auto-configuration, test:

1. The first request creates a `WebSession` and the response sends a session ID cookie.
2. The next request using the cookie reads the stored attributes.
3. A request routed to another instance still reads the session from shared Redis.
4. The session expires after the inactivity timeout and subsequent requests are no longer authenticated.
5. Logout/invalidation removes the session from the repository.
6. Redis or deserialization errors never cause the app to grant access based on an unverifiable session.

Inspect the response and repository after the request completes; do not call `.block()` in application code just to wait in tests. In tests, use `WebTestClient`, `StepVerifier`, or appropriate reactive test tools.

### 10.4. Load and Cancellation Testing

Also test scenarios with concurrent requests sharing the same session, slow Redis, connection drops, timeouts, cancellations, and connection pool exhaustion. Monitor event-loop threads to catch blocking calls. Measure p95/p99 latency, error rates, connection counts, and serialization/deserialization time.

## 11. Operations and Diagnostics

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| WebFlux requests slow despite fast Redis | `.block()`, blocking commands, or heavy CPU work on the event loop | Check thread dumps, Reactor hooks, and request-path code |
| Cannot connect to Redis | Wrong host/port, credentials, TLS, firewall, or topology | Check factory, health indicators, and secret-redacted connection logs |
| Deserialization errors on read | Mismatched serializers across nodes, missing classes, or incompatible JSON | Check template context, payload version, and classpath |
| Redis keys unreadable in redis-cli | Keys use Java serialization instead of String serializer | Check key serializer; prefer human-readable string keys |
| `Mono.empty()` treated as an error | Key does not exist and API emits no elements | Use `switchIfEmpty` or handle cache misses explicitly |
| Session not saved | Pipeline never subscribed to or `WebSession` not committed | Check response lifecycle and repository integration |
| Sessions differ across nodes | Inconsistent namespace, serializer, or timeout | Compare runtime configuration across instances |
| Redis connections grow abnormally | Creating multiple factories/templates or mishandling connections | Use singleton beans, let templates manage connections, and check pooling |
| Retries produce duplicate data | Retrying non-idempotent write commands | Review command semantics, idempotency keys, and retry filters |
| High CPU usage during serialization | Large DTOs, deep object graphs, or heavy JSON mapper config | Trim session data, profile serializers, and cache appropriate configuration |

Monitor Redis latency, connection pools, timeouts, error rates, active session counts, payload sizes, and deserialization errors. Do not log session IDs, access tokens, or full session attributes. If using Redis Cluster, monitor topology and redirect errors; if using TLS, monitor certificates and handshake times.

## 12. Configuration Selection Workflow

When designing reactive Redis access for Spring Session and WebFlux, follow this order:

1. Confirm whether the application runs WebFlux reactive or Servlet; WebFlux uses `WebSession`, Servlet uses `HttpSession`.
2. Choose Lettuce and configure a shared `ReactiveRedisConnectionFactory`.
3. Use `ReactiveRedisTemplate` or `ReactiveStringRedisTemplate` for application data; inject via `ReactiveRedisOperations` to minimize implementation coupling.
4. Choose separate serializers for keys, values, hash keys, and hash values in `RedisSerializationContext`.
5. Keep DTOs small and stable; prefer JSON with explicit schemas and controlled type metadata.
6. When storing `WebSession`, enable Spring Session reactive via `@EnableRedisWebSession` or Boot auto-configuration.
7. If customizing the session serializer, use a bean named exactly `springSessionDefaultRedisSerializer` and test with `SecurityContext` if present.
8. Keep the entire request path non-blocking; never `.block()` or manually `subscribe()` in services or controllers.
9. Test serializer round-trips, cache misses, timeouts, logout, Redis errors, and requests switching across instances.
10. When changing schemas or serializers, deploy compatible readers before new writers and monitor deserialization errors during rollout.

`ReactiveRedisConnectionFactory` is the connection foundation; `ReactiveRedisOperations` is the operations contract; `ReactiveRedisTemplate` implements that contract and uses `RedisSerializationContext` to transform data. Spring Session reactive builds `ReactiveRedisSessionRepository` on the same abstraction to store `WebSession` in Redis. Keeping clear boundaries between connections, operations, serializers, and the session repository enables an application to maintain a non-blocking pipeline, control data formats, and share sessions safely across multiple instances.

## References

- [Spring Data Redis — Reactive Redis access and ReactiveRedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html)
- [Spring Data Redis API — ReactiveRedisConnectionFactory](https://docs.spring.io/spring-data/redis/reference/api/java/org/springframework/data/redis/connection/ReactiveRedisConnectionFactory.html)
- [Spring Data Redis API — ReactiveRedisTemplate](https://docs.spring.io/spring-data/redis/reference/api/java/org/springframework/data/redis/core/ReactiveRedisTemplate.html)
- [Spring Data Redis API — RedisSerializationContext](https://docs.spring.io/spring-data/redis/reference/api/java/org/springframework/data/redis/serializer/RedisSerializationContext.html)
- [Spring Session — WebSession Integration](https://docs.spring.io/spring-session/reference/web-session.html)
- [Spring Session API — ReactiveRedisSessionRepository](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/data/redis/ReactiveRedisSessionRepository.html)
- [Spring Session — Redis Configuration and serializers](https://docs.spring.io/spring-session/reference/configuration/redis.html)
