# Non-Serializable Classes, Classloaders, and Missing Class Errors When Reading Sessions

Spring Session stores `HttpSession` in a shared data store such as Redis or JDBC. Session attributes must be converted into a storable and restorable format. If an object cannot be serialized, a class no longer exists in the running application version, or a classloader cannot find the right class definition, requests can fail when writing or reading sessions.

These errors typically emerge after adding a new object to a session, changing class structures, upgrading dependencies, or performing a rolling update where instances run different versions. Because a session can outlive a single request and be read by a different instance, data-type design and cross-version compatibility planning are part of operating Spring Session.

## 1. Serialization in Spring Session

Serialization converts an in-memory object into a byte sequence or storable data representation. Deserialization reconstructs the object from stored data. With Spring Session, this applies to `HttpSession` attributes when the repository writes and restores a session.

For example, the application stores shopping cart information:

```java
HttpSession session = request.getSession(true);
session.setAttribute("cart", new CartSnapshot("cart-123", 2));
```

Spring Session does not keep Java objects on one instance's heap for another instance to access directly. The repository must convert objects into a storable form. When the next request arrives at another instance, that instance reads the data from Redis/JDBC and deserializes the attributes for application use.

High-level flow:

```mermaid
sequenceDiagram
    participant A as Instance A
    participant R as SessionRepository
    participant D as Redis/JDBC
    participant B as Instance B
    A->>R: Save session and attributes
    R->>R: Serialize object
    R->>D: Write serialized data
    D-->>R: Save succeeded
    B->>R: Read session by ID
    R->>D: Fetch stored data
    D-->>R: Bytes or attribute data
    R->>R: Deserialize object
    R-->>B: Restored session
```

The serializer must be configured consistently across instances that may read the same session. If A writes in one format while B reads with another serializer, or if B lacks the matching class, the session may fail to restore.

## 2. Choosing Serializable Data

When using Java native serialization, the object and every object in the graph it references must satisfy `Serializable`, except fields excluded from serialization. Simply adding `implements Serializable` to the outer class is not enough; an inner field of a non-serializable type will still cause the write operation to fail.

Example small, stable DTO:

```java
import java.io.Serializable;

public final class CartSnapshot implements Serializable {

    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSnapshot(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() {
        return cartId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
```

With native serialization, `serialVersionUID` identifies the class's serialization structure version. Declaring it explicitly avoids unexpected changes in compiler-generated UIDs when the class is edited. However, keeping the same UID does not make all class changes compatible; changing field types, inheritance relationships, or how data is read can still cause errors or corrupt meaning.

A Java record can also implement `Serializable` if all of its components are suitable:

```java
public record CartReference(String cartId, int itemCount)
        implements Serializable {
}
```

Do not put complex full object graphs into a session. The following types of data are usually unsuitable:

- Managed ORM entities, lazy proxies, or objects tied to a persistence context.
- `HttpServletRequest`, `HttpServletResponse`, streams, sockets, file handles, or connections.
- Threads, executors, locks, instance-bound callbacks, or short-lived runtime objects.
- Service beans, repositories, data sources, or objects containing dependency injection proxies.
- Large objects, objects with deep reference graphs, or constantly mutating business data.

Prefer small DTOs, simple values, reference IDs, and stable structures. For example, storing `cartId` and loading the cart from a business service is generally safer and easier to upgrade than storing the entire cart entity along with all its relationships.

## 3. `NotSerializableException` When Writing Sessions

With Java native serialization, `java.io.NotSerializableException` typically occurs when the repository attempts to write an object that does not implement `Serializable`, or contains a non-serializable field.

Failing example:

```java
public class CheckoutState implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String orderId;
    private final Object paymentGatewayClient;

    public CheckoutState(String orderId, Object paymentGatewayClient) {
        this.orderId = orderId;
        this.paymentGatewayClient = paymentGatewayClient;
    }
}
```

The `paymentGatewayClient` field represents an active client/service and should not be stored in the session. Even though `CheckoutState` implements `Serializable`, the serializer must traverse the object graph and will fail at that field.

The fix is to store only the data required to resume the workflow:

```java
public record CheckoutReference(String orderId, String paymentAttemptId)
        implements Serializable {
}
```

When resuming payment, the application uses `paymentAttemptId` to call the payment service under proper authorization checks. Never store connection clients, credentials, or callbacks in a session.

You can use `transient` for fields that should not be serialized:

```java
public final class ReportState implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String reportId;
    private transient ReportRenderer renderer;

    // Constructor and business methods
}
```

`transient` excludes the field from Java native serialization. After restoration, that field takes its default value (`null` for reference types), so it must be recreated or re-injected through an appropriate mechanism. Do not use `transient` to mask an error if subsequent code still assumes the field is non-null.

Write errors often appear when the session is persisted at flush/save time, potentially near the end of a request. Inspect the stack trace to find the non-serializable class/field and identify which request placed that object into the session. Do not catch `SerializationException` and return a success response; the session may not have been saved, leaving the next request with stale state.

## 4. Missing Class Errors When Reading Sessions

`ClassNotFoundException` occurs when stored data references a class that the reading instance's classloader cannot find. For example:

1. An old-version Instance A saves `com.example.session.CartSnapshot` into Redis.
2. A new deployment renames the class to `com.example.cart.CartState` and removes the old class from the artifact.
3. Instance B receives a request carrying the old session ID.
4. The serializer attempts to reconstruct `CartSnapshot`, but that class is no longer on the classpath.

As a result, deserialization fails even though Redis still holds valid bytes. The presence of data does not mean the current application can read the session.

Common causes:

- The class was renamed, moved to another package, or deleted.
- The module containing the class is no longer a dependency of the running application.
- A dependency was excluded from the artifact or assigned the wrong scope.
- Instances in the same cluster run different artifacts, and a session written by the new version is read by an old version.
- Another application shares the Redis namespace without having the same model classes.
- The serializer stores class names or type metadata that no longer match the current codebase.

Inspect the class named in the exception, the deployed dependency tree/artifact, and the classpath of the specific failing instance. If the class lives in a separate module, verify that module is included in the production artifact, not just in your IDE or test classpath.

## 5. Classloaders and Deserialization

The JVM can load classes with the same name from different classloaders. A standalone Spring application usually has one primary application classloader, whereas servlet containers, application servers, plugin architectures, DevTools, or deployment environments can introduce separate classloader boundaries.

Native deserialization must resolve the corresponding class to instantiate an object. Spring Data Redis's `JdkSerializationRedisSerializer` uses a classloader to resolve classes when reading data. If the serializer uses a classloader that cannot see the application module, reading can throw `ClassNotFoundException` even when the JAR exists elsewhere in the process.

When investigating, check:

- Whether the class is present in the running artifact and loaded by the expected classloader.
- Whether multiple JARs contain the same class or differing dependency versions.
- Whether the serializer's classloader can see model classes in the application module.
- Whether the context classloader or container setup differs between request threads and worker threads.
- Whether a class with the same name is loaded by two different classloaders, causing `ClassCastException` or linkage errors.

Do not fix errors by arbitrarily moving everything to the system classloader or overriding a global classloader. That can break module isolation and trigger dependency conflicts. Fix dependency packaging, classloader boundaries, or the serializer configuration in the proper application layer.

With native serialization, you can declare Spring Session's serializer using the bean name Spring Session recognizes:

```java
@Configuration
public class SessionSerializationConfiguration {

    @Bean(name = "springSessionDefaultRedisSerializer")
    RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        return new JdkSerializationRedisSerializer(
                getClass().getClassLoader());
    }
}
```

This example only illustrates choosing the application classloader for the Java serializer. Check constructors and serializer selection mechanics against your Spring Data Redis/Spring Session version. If using a different serializer, do not keep this bean blindly.

## 6. `InvalidClassException` and serialVersionUID

When a class exists but its serialization structure is incompatible, Java can throw `java.io.InvalidClassException`. A common cause is that the `serialVersionUID` in the stored payload differs from the current class's UID.

For example, a session was written with an old class having UID `1L`, while the new class omits UID declaration and the compiler generates a different UID after edits. On read, Java refuses to restore the object.

Declare the UID explicitly from the start:

```java
private static final long serialVersionUID = 1L;
```

This lets you manage serialization versions deliberately, though it is not an absolute guarantee of compatibility. Certain structural changes are handled by Java serialization defaults—for instance, new fields receive default values when reading old data. Changing a field's type, changing the superclass, or breaking object invariants can still make data unreadable or invalid at the business level.

If compatibility must be preserved, test with data serialized by the previous version and read by the new code. A unit test that creates a fresh object and serializes/deserializes it within the same version does not verify reading existing production sessions.

## 7. Class Changes During Rolling Deployments

In a multi-instance cluster, sessions can be written by a different application version than the one reading them. This is a common failure scenario during rolling deployments:

```mermaid
flowchart TD
    A[Client with session ID] --> LB[Load balancer]
    LB --> V1[Old version instance]
    LB --> V2[New version instance]
    V1 --> R[(Redis session store)]
    V2 --> R
    R --> V1
    R --> V2
```

Suppose the new version writes an attribute of type `NewCartState`, while old instances only know `OldCartState`. If both versions share the session store and requests can route to either instance, old instances may fail to deserialize data written by new instances.

Before deploying, evaluate compatibility using these questions:

- Which classes are currently stored in sessions, and are any being renamed or deleted?
- Which fields change type, name, or invariants?
- Does the serializer store class names or type metadata?
- Can old instances read data written by new instances?
- Can old sessions outlive the rolling deployment window?
- Is it acceptable to require users to re-login or invalidate old sessions on schedule?

Common strategies:

1. **Backward-compatible changes:** retain old classes and compatible reading structures for as long as legacy sessions may exist.
2. **Read two formats, write new format only later:** an intermediate version reads both old and new data, and only begins writing the new structure once every node can read it.
3. **Versioned attributes:** use keys like `cart.v1` and `cart.v2`, read by version, transition cleanly, and drop old keys after expiration.
4. **Invalidate old sessions:** if session state does not need to survive, roll out coordinated changes and require re-authentication after clearing or expiring legacy sessions.
5. **Controlled migration:** convert stored data via a dedicated process with metrics, retries, and a rollback plan.

Do not deploy a new version that writes a format old versions cannot read while the load balancer still routes traffic to old nodes. If compatibility cannot be guaranteed, use a coordinated deployment window or terminate old sessions.

## 8. Serializers and Data Formats

Spring Session Redis typically uses the default Java serializer if the application does not override the session serializer bean. However, exact behavior depends on version and auto-configuration; verify the `springSessionDefaultRedisSerializer` bean and actual dependencies rather than assuming every application uses the same serializer.

With native Java serialization, classes must implement `Serializable`, and class/package names plus serialization structure must remain compatible across nodes. The advantage is direct Java object storage; the drawback is strong coupling to classes and application versions.

A JSON serializer reduces coupling to native serialization byte streams, yet JSON can still carry type metadata or schema dependencies. Renaming packages or changing type IDs can still break old data. Prefer DTOs with explicit schemas, stable field semantics, and clear version-conversion rules.

If using Jackson for polymorphic objects, avoid enabling broad default typing on data modifiable from untrusted sources. Uncontrolled type metadata creates a risk of instantiating classes outside the allowlist. Configure a polymorphic type validator/allowlist tailored to permitted session types and never deserialize arbitrary client-supplied data.

Switching serializers does not automatically convert existing data. If Redis holds Java-serialized bytes while the new version starts reading JSON, old sessions can fail immediately upon access. Migration requires a compatible reading strategy or terminating old sessions—not merely swapping the serializer bean and deploying.

## 9. Notes on Spring Session JDBC

Spring Session JDBC must also convert session attributes into data storable in the attributes table. The default schema includes `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`; attribute values are stored in a binary column suited to the database engine's schema. Default conversion mechanics and converter configuration depend on the Spring Session version.

Consequently, missing-class or incompatible-serialization errors are not unique to Redis. If the database contains bytes of objects written by an earlier version, new instances must still be able to deserialize those objects. Database backups may also preserve old sessions longer than expected; simply deploying new classes does not guarantee all old bytes disappear.

When using JDBC, inspect the converter/serialization configuration, schema, attribute column type, and legacy session data. To change formats, use versioned migrations or a session-expiration plan. Never manually edit raw bytes in `SPRING_SESSION_ATTRIBUTES` via ad-hoc SQL.

## 10. Investigation Process for Read/Write Failures

When requests fail while saving or restoring sessions, proceed in order:

1. Determine whether the failure occurs on write or read. `NotSerializableException` typically points to writes; `ClassNotFoundException` and `InvalidClassException` typically point to reads.
2. Record the exception class, offending class name, active serializer, repository, application version, and failing instance.
3. Inspect the object graph of newly added or modified attributes; look for non-serializable fields, proxies, entities, or runtime-bound objects.
4. Check whether the class is in the production artifact, dependencies are missing, or classloaders fail to see the class.
5. Compare class and serializer versions between the writing instance and reading instance.
6. Check session TTL and age to determine whether the payload originated from an older deployment.
7. Write a reproduction test using payloads/sessions written by the previous version and read by the new version.
8. Choose the fix: restore a compatibility class, transform data, roll out a planned serializer transition, or invalidate legacy sessions.

Never log full session attributes, session IDs, access tokens, or personal data during investigation. Logging class names and exception types is usually sufficient to isolate the issue; if sample payloads are needed, use sanitized data in a test environment.

## 11. Distinguishing Non-Existent Sessions from Deserialization Failures

An expired or deleted session causes the repository to find no data and return `null`. That is a non-existent session state. A deserialization failure is different: data may still exist in Redis/JDBC, yet the application cannot construct objects from it.

Do not catch every `SerializationException`, `ClassNotFoundException`, or Redis error and silently convert it into `session == null`. Doing so turns data or infrastructure failures into normal logged-out states, masking deployment defects and potentially causing the app to issue unexpected new sessions.

For authenticated endpoints:

- Non-existent or expired session: require re-authentication per the API contract.
- Unreachable Redis/database: report an appropriate infrastructure error, typically a server error; do not claim the user logged out.
- Session exists but deserialization fails: record the compatibility error and handle it per operational procedure; do not treat it as an empty session.

If your organization decides to invalidate broken sessions after an incompatible change, do so via a controlled process with proper notices and auditing rather than silently wiping every session whenever an exception occurs.

## 12. Testing Serialization Compatibility

Testing must cover object graphs, serializers, and deployment versions:

| Test Case | How to Execute | Expected Outcome |
|---|---|---|
| Serializable object | Store a simple DTO and read it back | Attributes restore accurately |
| Non-serializable field | Add a runtime object to the graph | Write failure is reproducible; design removes that field |
| `transient` field | Save and read an object with a transient field | Field receives default value and re-initializes properly |
| Missing class | Write payload with old class, read with class absent from classpath | Test reproduces the missing-class error |
| Different `serialVersionUID` | Write with class version A, read with incompatible version B | Test catches `InvalidClassException` |
| JSON schema change | Write legacy JSON and read with new DTO | Converter handles it or fails cleanly in a controlled manner |
| Rolling deployment | Write on old version, read on new version, and vice versa if required | All compatibility directions verified |
| Two instances | A writes session, B reads same session from Redis/JDBC | B has compatible classes and serializer |
| Serializer migration | Create session in old format, migrate, and read back | Data converts accurately; errors are measured |
| Expired legacy session | Let old session pass TTL, then resend its ID | Repository does not attempt to reuse expired payloads |

Store serialization fixtures generated from prior-version artifacts in your project's test resources if security policy allows and payloads contain no real user data. Testing the new version against old fixtures catches class-evolution errors early. Never use production sessions or real user cookies as fixtures.

For integration tests, use test Redis/JDBC instances and the exact production serializer setup. Tests that serialize and immediately deserialize within the same JVM will not detect classpath or classloader differences across instances.

## 13. Security of Serialized Data

A session ID is a bearer credential, and serialized data is input from which the application constructs objects. Redis or session databases must be protected with least-privilege access, private networking, TLS where appropriate, and sound backup policies.

Native Java deserialization carries risks when an application deserializes untrusted bytes. Never allow clients to submit serialized objects directly to the session store; clients should only send server-issued session IDs. Restrict write permissions to Redis/JDBC, avoid overly broad shared credentials, and consider allowlists/filters for permitted object types where supported by the platform.

With JSON serializers, never enable broad polymorphic default typing without a validator. Allow only required DTO types so type metadata in payloads cannot dictate arbitrary class instantiation. Never store secrets or sensitive payment details in sessions merely because the serializer can write them.

## 14. Design and Deployment Principles

- Store small, stable DTOs or reference IDs; avoid ORM entities, proxies, services, connections, and runtime objects.
- With Java serialization, inspect the entire object graph and declare `serialVersionUID` deliberately.
- Understand that `transient` omits fields from serialization and requires re-initialization after reading.
- Keep classes and serializers compatible across every instance that may read the same session.
- Treat classloaders, dependency packaging, and artifact versions as part of the session read path.
- During rolling deployments, ensure old versions can read newly written data or use a coordinated migration/session-termination strategy.
- Changing serializers requires a plan for payloads already sitting in Redis/JDBC.
- Distinguish non-existent sessions from repository or deserialization failures; do not turn every error into a logout.
- Test prior-version fixtures, differing classpaths, and multi-instance setups before release.
- Protect Redis/databases, serializers, and logs; never expose session IDs or sensitive session contents externally.

Spring Session can only restore an attribute when the reading instance has a serializer and classes compatible with the stored data. Choosing simple objects, managing class evolution, understanding classloaders, and testing cross-version payloads keep sessions working reliably during rolling deployments and across instances sharing Redis or JDBC.
