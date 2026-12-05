# Converting Session Attributes into Stored Data and Restoring Objects

Servlet applications typically treat `HttpSession` as a container for Java attributes. For example, a controller can store `userId`, a shopping cart, or a language preference using `session.setAttribute("cart", cart)`. When using Spring Session with Redis or JDBC, those attributes must be converted into a format that the data store can write, and then restored into Java objects when a subsequent request reads the session.

This conversion process is called *serialization*; the reverse process is called *deserialization*. The serializer is part of the session storage contract: every application instance must understand the same format and be able to restore the data types written by other instances or previous deployment versions.

## 1. Why Do Session Attributes Need to Be Serialized?

In an application running on a single JVM, session attributes can reside in memory as objects. When sessions are stored in Redis or a database, the data store does not directly hold live Java objects on the heap. The application must convert the object graph into bytes or a textual representation, store that representation, and restore the objects when needed.

For example, a session might contain:

```java
session.setAttribute("userId", 42L);
session.setAttribute("locale", "vi-VN");
session.setAttribute("cart", cartSessionData);
```

These values have different Java types. The serializer must handle each value according to a deterministic rule. When a subsequent request arrives at another instance, that instance reads the data from the repository and deserializes the attributes back into their corresponding objects.

```mermaid
flowchart LR
    A[HttpSession attributes<br/>Object graph] --> B[Serializer]
    B --> C[Bytes or JSON]
    C --> D[(Redis or JDBC)]
    D --> E[Bytes or JSON]
    E --> F[Deserializer]
    F --> G[Java objects]
    G --> H[Next request]
```

Serialization allows a session to exist independently of a single instance's memory. It also creates a compatibility boundary: an object written by one process must be readable by another process.

## 2. Process of Saving and Restoring Attributes

Conceptually, Spring Session manages the `Session` lifecycle and the repository is responsible for persisting data. The serializer handles the representation of attributes:

1. The application calls `setAttribute(name, value)` on `HttpSession`.
2. Spring Session tracks changes according to `SaveMode` and the repository's persistence mechanism.
3. The repository converts attributes to a storage format using a serializer or conversion service.
4. Redis or JDBC writes the data along with session metadata such as ID, access time, and max inactive interval.
5. The next request sends the session ID; the repository looks up the session and reads the attribute data.
6. The deserializer restores the values into objects for the application to continue using.

Saving can occur when the request completes or according to the repository's flush policy. Do not assume that every deep mutation inside a mutable object is automatically detected. With configurations that only record `setAttribute` calls, mutating an object in place without calling `setAttribute` again may not persist as expected.

## 3. Java Serialization

### 3.1. How It Works

Java serialization converts an object graph into a byte stream using the `ObjectOutputStream` mechanism. For a class to be serialized with the standard mechanism, it must implement `java.io.Serializable`; any non-transient objects referenced inside it must also be serializable.

Example DTO used in a session:

```java
import java.io.Serializable;
import java.util.List;

public final class CartSessionData implements Serializable {

    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final List<String> productIds;

    public CartSessionData(String cartId, List<String> productIds) {
        this.cartId = cartId;
        this.productIds = List.copyOf(productIds);
    }

    public String getCartId() {
        return cartId;
    }

    public List<String> getProductIds() {
        return productIds;
    }
}
```

This class implements `Serializable`, explicitly declares `serialVersionUID`, and keeps the product list immutable. When saving:

```java
CartSessionData cart = new CartSessionData(
    "CART-908",
    List.of("P-100", "P-205")
);
session.setAttribute("cart", cart);
```

When reading it back:

```java
CartSessionData cart =
    (CartSessionData) session.getAttribute("cart");
```

The restored type must be compatible with the running code. If a field in the object graph references a non-serializable class, the write operation can fail with a serialization error.

### 3.2. `serialVersionUID` and Class Compatibility

Java serialization uses `serialVersionUID` to check compatibility between the class version at write time and read time. If not explicitly declared, the JVM can compute a default value based on the class structure. Seemingly minor changes to the class can change this auto-computed value.

You should explicitly declare `serialVersionUID` for serialized session classes. However, keeping the same UID does not automatically guarantee that all structural changes are safe. You must understand Java serialization compatibility rules and test old data against the new class.

Risks when changing a class include:

- Renaming the package or class prevents old data from finding the corresponding type.
- Removing or changing a field's type can prevent old data from being restored or leave it with unexpected default values.
- Adding a new field may be structurally compatible, but application logic still needs to handle `null` or default values.
- Changing field types, class hierarchy, or constructor/serialization hooks can cause deserialization to fail.
- A different classloader across instances may fail to find the class to restore.

During rolling deployments, new-version instances may read sessions written by old-version instances and vice versa. You must test both directions during the deployment window if both versions serve traffic simultaneously.

### 3.3. Objects That Should Not Be Put into a Session

Do not arbitrarily store every object accessible to a controller. The following values are generally unsuitable:

- `HttpServletRequest`, `HttpServletResponse`, `ServletContext`, or objects tied to the current request/thread.
- JDBC connections, file handles, streams, sockets, threads, executors, or open resources.
- Large Hibernate entities/proxies with lazy relationships, ORM sessions, or complex circular references.
- Services, repositories, Spring beans, or objects containing container dependencies.
- Large mutable objects or business data that can be modified concurrently across multiple requests.

Instead, store small DTOs, identifiers, and the values needed to restore context. Primary business data should reside in the database/business service; the session should only hold references or temporary state.

## 4. Serializers in Spring Session Redis

### 4.1. Default Mechanism

Spring Session Redis stores session metadata and attributes in Redis. Object attributes must be converted into byte data. The default Spring Session Redis configuration typically uses Java serialization via `JdkSerializationRedisSerializer` for attribute data.

This means objects stored in a session must meet the requirements of the default serializer. If you store an object that does not implement `Serializable`, the save operation can fail with an error. When running multiple instances, all instances must use compatible serializers to read data written by other instances.

### 4.2. Customizing the Redis Serializer

You can provide a bean named `springSessionDefaultRedisSerializer` of type `RedisSerializer<Object>` to customize how Spring Session Redis serializes attributes. Example using JSON:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;

@Configuration
public class SessionSerializationConfiguration {

    @Bean
    public RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        return new GenericJackson2JsonRedisSerializer();
    }
}
```

The bean name is a key part of Spring Session Redis's configuration mechanism. Check the documentation for your version of Spring Session/Spring Data Redis, as the Jackson serializer API may vary across library versions.

JSON makes data easier to inspect and supports multiple languages better than Java serialization, but the serializer must retain the type information needed to restore the right object. A JSON object without type metadata or an explicit schema may only deserialize into a `Map` instead of the original DTO class.

### 4.3. Data Types and Type Metadata

When a session contains multiple object types, the JSON serializer needs to know how to map data back to Java types. `GenericJackson2JsonRedisSerializer` typically stores type information to restore polymorphic objects. If you configure an `ObjectMapper` yourself, decide clearly on:

- Which types are allowed to be deserialized.
- Whether type metadata is required.
- How modules for `java.time`, collections, and domain types are registered.
- How to handle legacy types when classes are moved to a different package or change schema.
- Whether to restrict/allowlist types to prevent deserializing unexpected classes.

Do not broadly enable polymorphic default typing for data coming from untrusted sources. JSON containing type metadata can trick a deserializer into instantiating unwanted classes if configured too permissively. Only deserialize data from protected stores, restrict valid types, and follow Jackson/Spring Data Redis security guidance.

## 5. Serializers in Spring Session JDBC

Spring Session JDBC stores session metadata in session tables and stores attributes in the attributes table using an appropriate byte/binary column. The default mechanism uses Java serialization through Spring converters to convert objects to byte arrays and vice versa.

If using the JDBC repository with the default serializer, attributes must be serializable with Java serialization. When a request hits another instance, the repository reads the byte array from the database and the converter restores the object. Instances must have compatible classes and agree on the stored data format.

Spring Session JDBC lets you customize the `ConversionService` used by the repository to convert attributes. In versions supporting the `conversionServiceRef` attribute on `@EnableJdbcHttpSession`, you can specify a custom conversion service bean:

```java
@Configuration
@EnableJdbcHttpSession(
    conversionServiceRef = "springSessionConversionService"
)
public class JdbcSessionConfiguration {
}
```

The referenced bean must register suitable bidirectional converters between session objects and byte arrays. Baseline example using Java serialization converters:

```java
@Bean
public ConversionService springSessionConversionService() {
    DefaultConversionService conversionService =
        new DefaultConversionService();
    conversionService.addConverter(new SerializingConverter());
    conversionService.addConverter(new DeserializingConverter());
    return conversionService;
}
```

These converter classes belong to Spring Core. This snippet illustrates creating a conversion service with Java serialization converters; if replacing them with JSON or a custom format, you must register object-to-bytes and bytes-to-object converters suited to your data types and verify the annotations/APIs for your project's version.

Do not confuse JDBC's `ConversionService` with Redis's `springSessionDefaultRedisSerializer` bean. They are two different extension points. Configuring a serializer for Redis does not automatically change how JDBC stores attributes.

## 6. Choosing Java Serialization or JSON?

| Criterion | Java serialization | JSON serialization |
|---|---|---|
| Convenience with Java objects | Good when the entire object graph implements `Serializable` | Requires configuring mapping and appropriate types |
| Data readability | Byte format, hard to inspect directly | Inspectable with text tools if unencrypted |
| Language dependency | Tightly coupled to Java and class names | Easier to exchange across languages |
| Version compatibility | Sensitive to class changes and `serialVersionUID` | Depends on schema, field names, and type metadata |
| Size | Can be large due to Java serialization metadata | Usually easier to optimize structure, though size depends on data |
| Security | Deserializing untrusted data carries risk | Polymorphic type metadata also requires type restrictions |
| Migration capability | Hard if changing class/package or format | Can version schemas and perform intentional transformations |

There is no single best choice for every system. Java serialization is simple when the application is pure Java and DTOs are stable. JSON is suitable when observability, multi-language interoperability, or controlled schemas are needed. Both require managing compatibility across application versions.

## 7. Designing Suitable DTOs for Sessions

Session DTOs should be small, stable, and contain only the data needed for subsequent requests. Example:

```java
public final class UserSessionContext implements Serializable {

    private static final long serialVersionUID = 1L;

    private final String userId;
    private final String locale;
    private final long authenticatedAtEpochSecond;

    public UserSessionContext(
            String userId,
            String locale,
            long authenticatedAtEpochSecond) {
        this.userId = userId;
        this.locale = locale;
        this.authenticatedAtEpochSecond = authenticatedAtEpochSecond;
    }

    public String getUserId() { return userId; }
    public String getLocale() { return locale; }
    public long getAuthenticatedAtEpochSecond() {
        return authenticatedAtEpochSecond;
    }
}
```

Storing the DTO:

```java
session.setAttribute("userContext", userSessionContext);
```

Avoid putting full `User` or `Order` entities into the session. Entities can carry ORM proxies, lazy relationships, internal fields, and unnecessary data. Store `userId` or `orderId`, then query business data through a service when needed. This reduces session size and avoids relying on a stale snapshot as the source of truth.

For collections, prefer simple structures and control their size. Do not store lists of thousands of products or deeply nested object graphs when a single cart ID suffices to query the data again.

## 8. Updating Attributes and SaveMode

Spring Session has a policy for persisting attribute changes. Depending on the repository and `SaveMode`, changes may be written when `setAttribute` is called, when the session is committed, or according to the implementation's save strategy.

For example, create a new object and re-set the attribute:

```java
CartSessionData current =
    (CartSessionData) session.getAttribute("cart");

List<String> nextProducts = new ArrayList<>(current.getProductIds());
nextProducts.add("P-310");

CartSessionData updated = new CartSessionData(
    current.getCartId(),
    nextProducts
);
session.setAttribute("cart", updated);
```

Creating a new object and calling `setAttribute` makes the update intent explicit and works better with modes that only track set operations. Mutating a mutable collection directly inside the session without calling `setAttribute` again may prevent the repository from detecting the change depending on `SaveMode`.

Modes such as `ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, or `ALWAYS` have different semantics regarding when saves occur and can affect performance. Read the documentation for your Spring Session version and choose the mode that fits your application's session access pattern.

## 9. Changing Serializers and Migrating Existing Data

Switching from Java serialization to JSON is not just swapping a configuration bean. Redis/JDBC may already contain sessions written by the old version. If the new version reads with a different serializer, old data may fail to deserialize and users will lose their sessions or requests will throw errors.

A migration strategy should consider:

1. **Data inventory:** Identify the store, namespace, attribute types, current serializer, and maximum session lifetime.
2. **Stabilize DTOs:** Avoid renaming packages/classes or changing schemas in the same rollout as a serializer change if possible.
3. **Test reading old data:** Sample sessions written by the currently running version and verify the new version can read them.
4. **Compatible deployment:** During a rolling deployment, every instance serving the same namespace must be able to read the format written by other instances.
5. **Controlled transition:** If supporting two formats is necessary, design a layer that reads multiple formats and writes the new format; do not assume Spring Session automatically performs dual-read/dual-write.
6. **Set a cutoff time:** Wait for old sessions to expire by TTL or proactively migrate/delete them according to a communicated plan.
7. **Monitor errors:** Measure deserialization failures, session lookup failures, and re-login rates after deployment.

For incompatible changes, the safest option is sometimes to terminate old sessions in a planned batch and require users to log in again. Weigh user experience impact, security requirements, and recoverability before choosing this approach.

## 10. Serialization in Multi-Instance Systems

When multiple instances access the same Redis or JDBC store, the serializer becomes a contract between instances. All instances must agree on:

- The serializer/deserializer and type metadata configuration.
- DTO versions and the classpath containing stored classes.
- Encoding, charset, timezone, and date/time formatting rules.
- How missing fields, new fields, and `null` values are handled.
- The corresponding Redis namespace or JDBC schema.
- Deployment policy when two application versions run simultaneously.

Common failure example: instance A uses a JSON serializer with type metadata, while instance B uses Java serialization. A writes an attribute, and B reads the same session but cannot restore the bytes in A's format. Session metadata may still exist, but accessing the attribute fails.

To reduce risk, place the serializer configuration in a shared configuration module, write integration tests with two application contexts against the same store, and keep DTOs compatible throughout rolling deployments.

## 11. Security of Serialized Data

Sessions often contain authentication details or user state. Data stored in Redis/JDBC must be protected at both the storage and application layers:

- Restrict Redis/database access by service account and network policy.
- Use TLS over the network and encryption at rest as supported by infrastructure.
- Do not store plaintext passwords, private keys, long-lived access tokens, or unnecessary sensitive data in sessions.
- Do not deserialize data from sources where users or external parties can write arbitrary payloads.
- With Java serialization, only read data from trusted stores and consider restricting allowed types.
- With JSON polymorphic typing, configure a type allowlist and avoid enabling overly broad default typing.
- Do not log raw bytes, session payloads, or sensitive objects when investigating errors.

Serialization is not encryption. Converting objects to bytes or JSON does not make the content confidential. If you need application-level encryption for session attributes, you must design key management, rotation, and decryption compatibility separately.

## 12. Testing Serialization/Deserialization

A basic unit test verifies that the serializer can round-trip a DTO:

```java
@Test
void cartSessionDataCanBeSerializedAndRestored() {
    CartSessionData original = new CartSessionData(
        "CART-908",
        List.of("P-100", "P-205")
    );

    byte[] bytes = serializer.serialize(original);
    Object restored = serializer.deserialize(bytes);

    assertInstanceOf(CartSessionData.class, restored);
    CartSessionData actual = (CartSessionData) restored;
    assertEquals(original.getCartId(), actual.getCartId());
    assertEquals(original.getProductIds(), actual.getProductIds());
}
```

The `serializer` name in the example represents the serializer injected in the test. Choose the appropriate serializer for Redis or converter for JDBC. This test only proves round-trip behavior within the same code version.

Integration tests should verify:

1. Creating a session and writing multiple attribute types.
2. Saving the session through a real Redis/JDBC repository.
3. Reading the session in a second application context or instance.
4. Verifying the restored classes, fields, and values are accurate.
5. Testing data written by the previous DTO version.
6. Testing a non-serializable attribute and confirming the error is detected and clearly reported.
7. Testing JSON data with missing fields, new fields, or disallowed types.
8. Testing concurrent requests updating the session and verifying the `SaveMode` policy.

With Redis, you can use a Redis container in integration tests. With JDBC, use a test database with the corresponding Spring Session schema. Mocking the repository cannot verify the actual serializer used at the storage boundary.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `NotSerializableException` | Object or nested object does not implement `Serializable` | Replace with a serializable DTO or configure a different serializer |
| `InvalidClassException` | Incompatible `serialVersionUID` or class structure | Check DTO version and migration plan |
| Class not found during deserialization | Package/class renamed or different classpath across instances | Keep classes compatible or perform planned data migration |
| JSON restores as `Map` instead of DTO | Missing type metadata or target mapping | Configure explicit type mapping/serializer |
| JSON deserialization fails after deployment | Changed field names, data types, or Jackson modules | Test old/new schemas and add compatible migration |
| Session saves but another request fails reading attributes | Instances use different serializers | Synchronize serializer configuration and versions |
| Object changes are not persisted | In-place mutation not detected by `SaveMode` | Create a new object and call `setAttribute` |
| Session bloats or Redis/JDBC slows down | Storing large entities or deep object graphs | Store only IDs/minimal DTOs and query business data when needed |
| Deserialization poses security risks | Reading untrusted data or overly broad type metadata | Restrict data sources and allowed types |

## 14. Practical Guidelines

- Treat the serializer as a data contract across all instances and application versions.
- Store small, stable DTOs; avoid ORM entities, proxies, and request/thread-bound resources.
- Understand each repository's default serializer: Redis typically uses Java serialization; JDBC defaults to Java serialization converters.
- When customizing Redis, use the `springSessionDefaultRedisSerializer` bean according to the running version's API.
- When customizing JDBC, configure a `ConversionService` with appropriate bidirectional converters.
- Keep serializers, classpaths, and schemas compatible across instances during rolling deployments.
- When changing formats, have a plan to read old data, migrate, or terminate sessions in a controlled manner.
- Do not confuse serialization with encryption; protect Redis/databases and restrict deserializable types.
- Test round-trips, legacy-version data, multiple instances, and concurrent updates against a real repository.

`HttpSession` attributes are objects in application code, but when using Spring Session with Redis or JDBC, they become stored data that requires a stable format. Choosing suitable DTOs, understanding each repository's serializer, keeping configurations consistent across instances, and testing version compatibility ensure sessions are properly restored when requests route to another server or when a new version of the application is deployed.
