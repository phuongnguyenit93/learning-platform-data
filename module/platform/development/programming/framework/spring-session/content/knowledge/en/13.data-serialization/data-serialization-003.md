# RedisSerializer and the springSessionDefaultRedisSerializer Bean

## Lesson Objectives

Spring Session Redis stores session attributes in Redis. Because attributes can be many different Java object types, the application needs a mechanism to convert objects into bytes for storage and restore objects when a subsequent request loads the session. That mechanism is provided by a Redis serializer.

In Spring Session Redis configuration, a bean with the exact name `springSessionDefaultRedisSerializer` lets the application customize how session attribute values are serialized. This is a key configuration point when you want to use JSON, support custom DTOs, or control the data format across multiple instances.

After this lesson, you can:

- Explain why session data must be serialized before storing in Redis.
- Distinguish Spring Session's serializer from `RedisTemplate`'s serializer.
- Understand the role of the `springSessionDefaultRedisSerializer` bean.
- Configure a `RedisSerializer<Object>` bean with a JSON serializer.
- Recognize requirements around data types, type metadata, and deserializability.
- Plan serializer changes without causing unexpected failures in active sessions.
- Test serialization round-trips and real sessions across multiple requests or instances.

## 1. Why Does Spring Session Need a Serializer?

Redis stores data by key and value. The final stored value is bytes or strings per the Redis protocol. Meanwhile, session attributes in Java can be Strings, numbers, collections, or application-defined objects.

For example, a session might contain:

~~~java
session.setAttribute("locale", "vi");
session.setAttribute("cartCount", 3);
session.setAttribute("cart", new CartSnapshot(items));
~~~

These values have different Java types. To write them to Redis, Spring Session must convert each value into a storable format. When a subsequent request loads the session, the repository must convert the stored data back into objects the application can read.

This process has two directions:

~~~text
Java object
    |
    | serialize
    v
Bytes / Redis value
    |
    | deserialize
    v
Java object
~~~

The serializer determines the byte format written and how objects are restored. If two instances use incompatible serializers or type configurations, the instance writing the session may succeed while another instance fails to read that attribute.

### Serialization Is Not Encryption

Serialization transforms data representation. It does not encrypt secrets by default.

- JSON is readable if someone gains access to Redis.
- Java serialization produces binary bytes but does not guarantee confidentiality.
- A compressing serializer does not guarantee confidentiality either.

If session data is sensitive, protect Redis with network isolation, authentication, ACLs, TLS, least-privilege access, and appropriate backup policies. If application-layer encryption is required, design a dedicated encryption and key management mechanism.

## 2. What Is RedisSerializer?

`RedisSerializer<T>` is a Spring Data Redis abstraction for converting an object of type `T` into a byte array and restoring a byte array back into an object.

Basic operations:

| Method | Role |
|---|---|
| `serialize(value)` | Converts an object into a byte array for storage |
| `deserialize(bytes)` | Restores an object from a byte array |

For example, a serializer of type `RedisSerializer<Object>` can accept many kinds of session attribute values. Spring Session needs a general-purpose serializer because different attributes can have different Java types.

Do not confuse `RedisSerializer` with `RedisTemplate`:

- `RedisSerializer` is the component that converts a single value.
- `RedisTemplate` is an API for Redis operations and can use separate serializers for keys, values, hash keys, or hash values.
- The Spring Session Redis repository manages the session structure and uses the serializer it is configured with.

Changing the serializer on a `RedisTemplate` does not automatically change Spring Session's serializer. The two components can use separate configurations.

## 3. What Is the Role of the springSessionDefaultRedisSerializer Bean?

Spring Session Redis allows the application to provide a bean named:

`springSessionDefaultRedisSerializer`

This bean has the commonly used return type:

`RedisSerializer<Object>`

The Spring Session Redis repository looks up the bean by this conventional name to serialize session attribute values. The bean name is part of the configuration contract; simply declaring a `RedisSerializer` bean with an arbitrary name may not cause Spring Session to use it.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;

@Configuration
public class SessionRedisSerializationConfiguration {

    @Bean(name = "springSessionDefaultRedisSerializer")
    public RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        return new GenericJackson2JsonRedisSerializer();
    }
}
~~~

In a Spring Boot application with Spring Session Redis, this bean tells the repository how to serialize session attributes. When using manual configuration, ensure the Spring Session Redis repository is registered in the application context and can see that bean.

### Why Must the Bean Name Be Exact?

Spring Session uses the conventional bean name to look up the default serializer for session attributes. For example, if you declare:

~~~java
@Bean
public RedisSerializer<Object> mySessionSerializer() {
    return new GenericJackson2JsonRedisSerializer();
}
~~~

then the bean's default name is `mySessionSerializer`. This name does not match `springSessionDefaultRedisSerializer`. If the repository looks up the bean by the conventional name, that serializer may not be used.

Declare the name explicitly:

~~~java
@Bean(name = "springSessionDefaultRedisSerializer")
public RedisSerializer<Object> springSessionDefaultRedisSerializer() {
    return new GenericJackson2JsonRedisSerializer();
}
~~~

There should only be one serializer bean with the conventional name in the same application context. If multiple configurations declare this same name, the application may encounter bean conflicts or configuration-dependent override behavior.

## 4. Choosing a Serialization Format

There are several serializer options. The choice depends on compatibility, performance requirements, observability, and security policies.

| Option | Advantages | Considerations |
|---|---|---|
| JDK serialization | Supports Java objects implementing `Serializable`; minimal config | Coupled to Java classes and versions; hard to inspect; caution required when deserializing untrusted data |
| JSON serializer | Easy to observe; supports multiple clients and languages | Requires handling concrete types, type metadata, and schema changes |
| Other binary serializers | Can optimize size or speed | Requires managing schemas, versions, and cross-instance compatibility |
| Custom serializer | Exact control over format | Increases maintenance code and compatibility responsibility |

No single format fits every application. For sessions, prefer small, stable, easily serializable DTOs. Avoid storing objects tied to the lifecycle of a request or persistence context.

### JDK Serialization

JDK serializer is often used as the default in some Spring Data Redis/Spring Session configurations. Objects must satisfy the serializer's serializability requirements.

Example:

~~~java
import java.io.Serializable;
import java.util.List;

public class CartSnapshot implements Serializable {

    private static final long serialVersionUID = 1L;

    private List<CartItem> items;

    public CartSnapshot() {
    }

    public CartSnapshot(List<CartItem> items) {
        this.items = items;
    }

    public List<CartItem> getItems() {
        return items;
    }

    public void setItems(List<CartItem> items) {
        this.items = items;
    }
}
~~~

If you store an object that does not meet JDK serialization requirements, the save operation can fail when the repository serializes attributes. Adding `implements Serializable` only solves part of it; every object referenced in the object graph must also be compatible.

When modifying a stored class, pay attention to `serialVersionUID` and compatibility with old data. If the class is incompatible, old sessions may fail to deserialize.

### JSON Serialization

JSON is often convenient when you want a human-observable format or need to share data structures with other systems. For sessions containing multiple object types, the serializer must know how to restore the concrete type.

`GenericJackson2JsonRedisSerializer` is a common choice in Spring Data Redis for serializing general objects to JSON, usually including type metadata to restore types.

Basic configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;

@Configuration
public class SessionRedisSerializationConfiguration {

    @Bean(name = "springSessionDefaultRedisSerializer")
    public RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        return new GenericJackson2JsonRedisSerializer();
    }
}
~~~

This example is simple and suitable for illustrating bean registration. For production applications, review `ObjectMapper` configuration, type metadata, allowed DTO types for deserialization, and system security requirements.

## 5. Type Metadata and Polymorphic Deserialization

When a serializer receives a value with a concrete type while the reader only knows the generic type `Object`, it needs information to restore the actual class.

For example, a session might contain:

~~~java
session.setAttribute("cart", new CartSnapshot(items));
session.setAttribute("preferences", new UserPreferences("vi", true));
~~~

If the JSON payload only contains fields without type information, the serializer may deserialize it into a `Map` or generic structure instead of `CartSnapshot` or `UserPreferences`. When the controller casts the type, the application can throw `ClassCastException`.

Type metadata helps the serializer know which type the written object belongs to. However, polymorphic deserialization must be tightly controlled.

### Data Type Allowlist

When Redis data might be modified by an untrusted component, overly broad type metadata deserialization can expand the attack surface. Do not allow arbitrary classes on the classpath to be instantiated simply because JSON data requests them.

Principles:

- Only allow the packages or DTO classes genuinely needed for sessions.
- Never store arbitrary client-supplied objects directly in the session.
- Restrict Redis write permissions using ACLs and network policies.
- Never rely on type metadata as a form of data validation.
- Test deserialization against invalid payloads and disallowed types.

If using `ObjectMapper` with polymorphic typing, configure a validator with an allowlist tailored to the application's DTO types and required collection types. Jackson configuration APIs can vary by version; verify against the Jackson version managed by Spring Boot before applying custom configurations.

### Example ObjectMapper Configuration with an Allowlist

The following example illustrates the concept of restricting allowed types. Replace the allowed package with your application's actual DTO package; do not copy verbatim if your project structure differs.

~~~java
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.BasicPolymorphicTypeValidator;
import com.fasterxml.jackson.databind.jsontype.PolymorphicTypeValidator;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;

@Configuration
public class SessionRedisSerializationConfiguration {

    @Bean(name = "springSessionDefaultRedisSerializer")
    public RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        PolymorphicTypeValidator validator =
                BasicPolymorphicTypeValidator.builder()
                        .allowIfSubType("com.example.session.dto.")
                        .allowIfSubType("java.util.")
                        .allowIfSubType("java.time.")
                        .build();

        ObjectMapper mapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .build();

        mapper.activateDefaultTyping(
                validator,
                ObjectMapper.DefaultTyping.NON_FINAL,
                JsonTypeInfo.As.PROPERTY
        );

        return new GenericJackson2JsonRedisSerializer(mapper);
    }
}
~~~

This is a directional example, not a universal allowlist for all projects. Only expand packages when the application genuinely stores those types in sessions. Type metadata configuration must be tested with collections, nested DTOs, date/time types, and the exact library versions in use.

If the application only stores a few known types, a dedicated serializer or a DTO envelope with an explicit discriminator can be easier to control than enabling broad polymorphic typing.

## 6. Objects to Store vs. Avoid in Sessions

A serializer can handle many object types, but that does not mean every object belongs in a session.

Recommended to store:

- Strings, numbers, booleans, and small primitive values.
- Reference IDs pointing to business data.
- Small DTOs with stable schemas.
- Small collections of controlled data types.
- Snapshots needed for multi-step workflows.

Avoid storing:

- `HttpServletRequest` or `HttpServletResponse`.
- Connections, sockets, streams, threads, or executors.
- Spring services, repositories, or beans holding runtime dependencies.
- JPA entities with lazy proxies or complex relationships.
- Objects tied to a persistence context.
- Files, images, or large payloads.
- Objects whose structure changes continuously across deployments.

For example, instead of storing an entire `Order` entity with relationships to customer, items, payment, and shipment, store `orderId` or a small DTO containing only the data needed for the next step. When the latest data is needed, query the business store again.

Sessions are frequently read and written across many requests. Large objects increase serialization cost, network transfer, Redis memory, and request processing latency.

## 7. Spring Session Serializer Differs from RedisTemplate Serializer

An application may use `RedisTemplate` for caching or business data while also using Spring Session Redis for sessions. The two serializer configurations are not identical by default.

Example:

~~~java
@Bean
public RedisTemplate<String, Object> applicationRedisTemplate(
        RedisConnectionFactory connectionFactory) {

    RedisTemplate<String, Object> template = new RedisTemplate<>();
    template.setConnectionFactory(connectionFactory);
    return template;
}
~~~

The bean above only illustrates an application `RedisTemplate`. It does not replace the `springSessionDefaultRedisSerializer` bean.

If you want both cache and sessions to use the same format, you can reuse the serializer bean in `RedisTemplate`'s configuration if key/value types and data requirements align. However, never assume changing the serializer on `RedisTemplate` automatically affects the Spring Session repository.

Also distinguish key serializers from value serializers. `RedisTemplate` can use different serializers for keys, values, hash keys, and hash values. Spring Session has its own Redis structure; do not arbitrarily apply the same serializer to every component.

## 8. Configuration in a Spring Boot Application

A Servlet application using Redis typically includes dependencies for web, Spring Data Redis, and Spring Session Redis. Gradle example:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
~~~

Let Spring Boot dependency management manage compatible Spring library versions. Do not independently override Jackson or Spring Data Redis versions when the BOM already manages them.

Example connection configuration:

~~~properties
spring.data.redis.host=localhost
spring.data.redis.port=6379
spring.session.timeout=30m
~~~

Then register the serializer bean using the conventional name:

~~~java
@Configuration
public class SessionSerializationConfig {

    @Bean(name = "springSessionDefaultRedisSerializer")
    public RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        return new GenericJackson2JsonRedisSerializer();
    }
}
~~~

If the project uses manual configuration such as `EnableRedisHttpSession`, the serializer bean still needs to be present in the application context used by the repository. Avoid registering multiple repositories or overlapping session configurations.

### The Serializer Bean Does Not Replace RedisConnectionFactory

`springSessionDefaultRedisSerializer` only defines how session attributes are converted. The application still requires a Redis connection via `RedisConnectionFactory`, provided by Spring Boot auto-configuration or manual setup.

If Redis connectivity fails, a serializer cannot fix it. If deserialization fails, inspect the data format and types before changing network connections.

## 9. Changing the Serializer Changes the Stored Data Format

Suppose the system previously used JDK serialization and then switches to JSON. Existing sessions in Redis still contain bytes in the old format. The new serializer may not be able to read them.

Similarly, changing `ObjectMapper`, type metadata, DTO packages, or field naming can make legacy data incompatible.

This is a data schema change, even though the data lives in a cache/session store.

### Risks During Rolling Deployments

Suppose App A still uses the old serializer and App B already uses the new serializer:

1. App A writes attributes in the old format.
2. The next request hits App B.
3. App B attempts to deserialize old data using the new serializer.
4. If the formats are incompatible, the request may fail.
5. Conversely, App B writes JSON and App A may not be able to read JSON.

While multiple versions run concurrently, instances must be able to read the data written by other instances.

### Migration Strategies

| Strategy | When Appropriate | Notes |
|---|---|---|
| Maintain backward compatibility | A serializer can be designed to read both old and new formats | Must test both directions |
| Controlled data migration | Sessions can be read and rewritten in the new schema | Must handle errors and active sessions |
| Wait for old sessions to expire | Sessions have a short TTL and requiring re-login is acceptable | Users may lose session state |
| Coordinated cutover | A maintenance window and controlled rollout process exist | Must stop or drain old writers |

Do not simply deploy a new serializer and assume Redis will convert data automatically. Redis does not understand the Java schema of sessions.

If choosing to let old sessions expire naturally, clearly assess the impact on logins and user workflows. For systems requiring seamless continuity, a dedicated compatibility or migration strategy is needed.

## 10. Serialization Errors and Diagnosis

Common errors include:

| Symptom | Possible Cause |
|---|---|
| Unable to serialize attribute | Object is unsupported by the serializer or the object graph has a non-serializable member |
| Deserializes into `Map` instead of DTO | Missing type metadata or unsuitable type-restoration config |
| `ClassCastException` | Restored object type differs from what the controller expects |
| `InvalidTypeIdException` | Type metadata is missing, invalid, or rejected by the validator |
| Errors during rolling deploy | DTOs or serializers incompatible across instances |
| Old session data unreadable | Serializer format changed without migration |
| Request fails at end of response | Serialization may occur when the repository flushes/saves the session |

When diagnosing:

1. Identify which request wrote the attribute and which request read it back.
2. Verify the actual `springSessionDefaultRedisSerializer` bean registered.
3. Inspect the concrete classes of the attribute and nested objects.
4. Compare serializers and `ObjectMapper` setups across instances.
5. Determine whether the error occurred during serialization or deserialization.
6. Test with representative data from a test Redis instance.
7. Check for class or type metadata changes between versions.

Do not log raw session bytes or full attributes. Logging attribute names, error types, and protected correlation IDs is usually enough to investigate.

## 11. Testing RedisSerializer at Two Levels

Verify both the standalone serializer and the real Spring Session repository.

### Round-Trip Unit Test

Round-trip means serializing an object, deserializing it back, and verifying that the restored object contains the expected data.

Example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;

class SessionSerializerTest {

    private final RedisSerializer<Object> serializer =
            new GenericJackson2JsonRedisSerializer();

    @Test
    void shouldSerializeAndDeserializeSessionDto() {
        CartSnapshot original = new CartSnapshot(
                List.of(new CartItem("BOOK-01", 2))
        );

        byte[] bytes = serializer.serialize(original);
        Object restored = serializer.deserialize(bytes);

        assertThat(restored).isInstanceOf(CartSnapshot.class);
        CartSnapshot cart = (CartSnapshot) restored;
        assertThat(cart.items()).hasSize(1);
        assertThat(cart.items().get(0).productId()).isEqualTo("BOOK-01");
        assertThat(cart.items().get(0).quantity()).isEqualTo(2);
    }

    record CartSnapshot(List<CartItem> items) {
    }

    record CartItem(String productId, int quantity) {
    }
}
~~~

This example uses Java records and AssertJ. The application's actual serializer configuration should be used in tests rather than creating one different from production. If using a custom `ObjectMapper`, tests must verify the exact allowlist and registered modules.

### Integration Test with Spring Session Redis

Unit tests only prove the serializer can convert objects. They do not verify that the Spring Session repository actually uses the conventionally named bean.

Integration tests should:

1. Start a test Redis instance or Testcontainers.
2. Start the application context with Spring Session Redis.
3. Verify the `springSessionDefaultRedisSerializer` bean is present and used by the repository.
4. Send a request to create a session and save a DTO.
5. Capture the cookie or Session ID from the response.
6. Send a new request with the same ID.
7. Read the attribute and verify the exact type, fields, and data.
8. Repeat through a second instance sharing the same repository and serializer.
9. Test error handling when data has disallowed or incompatible type metadata.

A simple mock `HttpSession` does not test serialization because it may retain objects directly in memory.

### Cross-Version Compatibility Testing

If the system uses rolling deployments, maintain test fixtures representing data written by the previous version. Tests for the new version must be able to read old fixtures if the migration strategy requires backward compatibility.

Do not only test serializing and deserializing within the same version; that check misses errors when two application versions use different schemas.

## 12. Safe Operating Principles

- Use a single `springSessionDefaultRedisSerializer` bean in the application context.
- Keep serializers and `ObjectMapper` configurations uniform across instances.
- Store only small DTOs with stable structures.
- Control type metadata and allowlists when deserializing general objects.
- Secure Redis with ACLs, network isolation, and TLS.
- Never treat serialization as encryption.
- Set an appropriate session TTL so old data is cleaned up by policy.
- Plan migrations before switching serializers.
- Monitor serialization/deserialization errors and request failure rates.
- Never manually write or edit internal Spring Session keys to patch serializer bugs.

If an attribute does not need to survive across requests, do not put it in the session. Reducing object count and size is the simplest way to lower serialization cost and compatibility risk.

## 13. Common Misconceptions

**"Just declaring any RedisSerializer bean is enough for Spring Session to use it."**  
Spring Session Redis looks up the serializer by the conventional name `springSessionDefaultRedisSerializer`. Declare the exact name and return type.

**"RedisTemplate's serializer is also the session serializer."**  
The two configurations are independent. Changing `RedisTemplate` does not automatically change the serializer used by the Spring Session repository.

**"JSON always automatically knows how to restore the original Java type."**  
JSON describes data structure. For generic `Object` attributes, type metadata or an explicit mapping rule is required to restore the type.

**"Serializing means the data is encrypted."**  
No. A serializer only converts format; separate protection mechanisms and encryption are needed if data requires confidentiality.

**"Changing the serializer does not affect active sessions."**  
Existing sessions still hold data in the format previously written. The new serializer may fail to read it if incompatible.

**"Storing JPA entities in the session is the most convenient approach."**  
Entities can contain proxies, lazy relationships, and persistence context references. Small DTOs or reference IDs are much more stable.

**"A round-trip test with the same serializer is enough for rolling deployments."**  
You must test data written by the old version and read by the new version, as well as new data read by all remaining active instances.

## 14. Self-Check

1. Why does Spring Session need to serialize attributes before writing to Redis?
2. How does `RedisSerializer` differ from `RedisTemplate`?
3. How do the name and return type of the `springSessionDefaultRedisSerializer` bean matter?
4. Why does changing the serializer in `RedisTemplate` not automatically change Spring Session's serializer?
5. What information does a JSON serializer need to restore an attribute typed generally as `Object`?
6. Why does polymorphic deserialization require an allowlist?
7. Why should you avoid storing JPA entities, `HttpServletRequest`, or sockets in a session?
8. What can happen when App A and App B use different serializers?
9. Why is changing a serializer a data-format change requiring a migration plan?
10. How does a round-trip unit test differ from a Spring Session Redis integration test?

### Answer Hints

1. Redis stores bytes or strings, whereas session attributes can be Java objects; the serializer converts between the two representations.
2. `RedisSerializer` converts objects to bytes and back; `RedisTemplate` is an API for Redis operations that uses one or more serializers.
3. Spring Session Redis uses the conventionally named bean `springSessionDefaultRedisSerializer`, typically typed `RedisSerializer<Object>`, to serialize session attributes.
4. Because `RedisTemplate` and the Spring Session repository have separate serializer configurations.
5. It needs type metadata or a mapping rule to restore the concrete Java class.
6. Because data may contain type metadata; an allowlist restricts which classes are permitted to be deserialized.
7. Those objects depend on request lifecycles, connections, or persistence contexts and are generally unsuitable for serialization and cross-instance sharing.
8. One instance may write successfully while the other fails to deserialize it, causing errors when reading the session.
9. Stored sessions still carry the old format; the new serializer may not understand that data.
10. A round-trip test checks object conversion; an integration test verifies that the real repository uses the right bean, persists to Redis, and restores across requests.

## Conclusion

`RedisSerializer` converts session attributes between Java objects and bytes stored in Redis. Spring Session Redis lets you customize the serializer via a bean named `springSessionDefaultRedisSerializer`, typically typed `RedisSerializer<Object>`. This is a session repository configuration, independent of `RedisTemplate`'s serializer.

A JSON serializer makes data easier to observe but requires proper type metadata handling and controlled polymorphic deserialization. Whether choosing JDK serialization or JSON, store small, stable DTOs, protect Redis, and test both round-trips and real repositories. Changing the serializer is a data-format change: instances must remain compatible during rolling deployments, and old sessions must be read, migrated, or expired under a clear plan.
