# Controlling Deserialized Data and Restricting Object Types

Spring Session stores `HttpSession` attributes in a repository such as Redis or JDBC. When a subsequent request needs to read attributes, the repository must deserialize the data to restore Java objects. If the application stores `SecurityContext`, custom principals, DTOs, or collections, the deserializer must decide which types may be reconstructed and which data structures are accepted.

Deserializing untrusted data is a security boundary. Java native serialization can reconstruct object graphs and trigger logic during reading; JSON also carries risk if overly broad polymorphic typing is enabled. Therefore, Spring Session needs a small data contract, a serializer with an explicit policy, an allowlist of object types, and payload resource limits.

## 1. Why Must Session Deserialization Be Controlled?

A session can contain many attributes:

```java
session.setAttribute("userId", "user-42");
session.setAttribute("cartCount", 3);
session.setAttribute("preferences",
        new UserPreferences("en", true));
session.setAttribute("recentItems",
        List.of("SKU-10", "SKU-20"));
```

When saving, the serializer converts these values into bytes or text. On subsequent requests, the deserializer recreates the objects so the application can keep using them.

Risks arise when:
- An attacker can write or modify data in Redis/the database.
- Another application shares the Redis namespace with a different serializer or classpath.
- An older session contains a class that was renamed, removed, or structurally altered.
- A payload declares a type outside the application's session contract.
- A payload contains an excessively deep object graph, huge array, or too many references.
- A library gadget class is triggered during native deserialization.

Checking only that a payload is valid JSON or a readable byte array is not enough to guarantee safety. You must validate object types, sizes, structures, and data origins.

## 2. Trust Boundary of the Session Store

Spring Session usually reads data from a server-side store, yet that store should never be assumed unconditionally trustworthy. Data can be altered via:
- Compromised or overly permissive Redis/database credentials.
- Another application accidentally writing into the same namespace.
- Operational tools, migration scripts, or support tasks editing data directly.
- Backups/restores from a different environment or application version.
- Serialization bugs causing malformed data to be written.

An unpredictable session ID and protected cookies reduce unauthorized client access, but do not protect the data store against a compromised operational account. Treat every byte fed into the deserializer as data that must be validated.

Defense layers to combine:
1. Allow only authorized applications and operations teams to access Redis/the database.
2. Use TLS for connections, separate credentials, and least privilege.
3. Isolate namespaces or databases/schemas between applications.
4. Use a serializer with an explicit type allowlist.
5. Limit object graph size and complexity.
6. Avoid storing sensitive data or unnecessary objects in sessions.
7. Monitor deserialization errors and maintain a procedure to revoke corrupt sessions.

## 3. Spring Session's Default Java Serialization

By default, Spring Session Redis uses Java Serialization to serialize session attributes. Spring Session JDBC also stores attribute values as byte arrays; by default, those byte arrays are produced via JDK Serialization.

Example of an object supporting serialization:

```java
public final class UserPreferences implements Serializable {

    private static final long serialVersionUID = 1L;

    private final String language;
    private final boolean compactMode;

    public UserPreferences(String language, boolean compactMode) {
        this.language = language;
        this.compactMode = compactMode;
    }

    public String getLanguage() {
        return language;
    }

    public boolean isCompactMode() {
        return compactMode;
    }
}
```

Native serialization preserves class descriptors and object graphs, so changing packages, class names, field layouts, or dependencies can affect readability of older sessions. Furthermore, deserialization can instantiate unwanted types if data is crafted and filtering is unrestricted.

`serialVersionUID` helps manage binary compatibility of a class, but it is neither a security mechanism nor a guarantee that every class change remains semantically compatible.

## 4. Why Native Deserialization Is Dangerous

Java native deserialization can reconstruct an object graph spanning many classes. During reconstruction, hooks such as `readObject`, `readResolve`, or library logic can be invoked. Some libraries contain gadget chains; if a payload is crafted and the classpath contains matching gadgets, reading an object can trigger unintended behavior.

Risks include:
- Executing dangerous logic during deserialization.
- Excessive CPU or memory consumption from large object graphs.
- Allocating unusually large collections or arrays.
- Reconstructing a type that is valid in Java yet invalid in business logic.
- Compatibility errors breaking requests or forcing users to log in again.

Never deserialize client-submitted bytes directly with `ObjectInputStream`. Never use native serialization for data of uncertain origin simply because it conveniently stores Java objects. If compatibility with existing sessions must be preserved, restrict allowed classes and set resource limits.

## 5. Object Type Allowlists

An allowlist is the list of types permitted to be reconstructed. A proper session allowlist typically includes only:
- Application-owned session DTOs.
- A few standard value types such as `String`, numbers, booleans, and required date/time types.
- Specific collections that the application actually stores.
- Required Spring Security classes if the session holds a `SecurityContext`.
- Polymorphic subtypes explicitly declared in the data contract.

Do not allow the entire classpath or broad packages such as `org.springframework.`, `com.`, or `java.` just so the serializer can "read everything." Broad packages can include unnecessary classes, new classes introduced by dependencies, or gadget classes.

Build the allowlist from the real session object graph. Whenever adding a new type, require a business justification, round-trip testing, and a security impact review.

## 6. ObjectInputFilter and Limiting Java Native Serialization

Since Java 9, `ObjectInputFilter` (JEP 290) lets you constrain classes, object graph depth, reference counts, stream size, and array lengths during deserialization.

A filter can:
- Allow specific known classes.
- Reject all other classes.
- Reject excessively deep object graphs.
- Reject oversized streams.
- Reject arrays exceeding allowed lengths.

Example JVM-wide filter configuration using a pattern:

```text
-Djdk.serialFilter=maxdepth=20;maxrefs=1000;maxbytes=1048576;maxarray=100000;com.example.session.dto.*;java.lang.String;java.lang.Integer;java.lang.Long;java.lang.Boolean;java.util.ArrayList;java.util.HashMap;!*
```

This is a policy example requiring customization, not a universal allowlist for every application. A real session may need additional collection classes, date/time types, or specific Spring Security classes. Add a type only after confirming it belongs to the valid object graph.

A JVM-wide filter can be installed via `ObjectInputFilter.Config.setSerialFilter` at startup, or via the `jdk.serialFilter` system property. A JVM-wide filter can affect other libraries that also use `ObjectInputStream`, so test the entire application. Some environments require a filter factory to combine global policy with stream-specific policies.

If writing a custom deserializer, you can set a dedicated filter on `ObjectInputStream` before reading objects. Never assume a library serializer automatically applies a custom application filter unless you verify how streams are created; a JVM-wide filter applies via JDK mechanisms to matching streams.

## 7. Limiting Size and Object Graph Complexity

An allowlist restricts types only; it does not stop valid yet oversized payloads. Set resource limits:

| Limit | Mitigated Risk |
|---|---|
| `maxdepth` | Deeply nested object graphs consuming stack/CPU |
| `maxrefs` | Too many object references causing memory pressure |
| `maxbytes` | Large payloads increasing memory and processing time |
| `maxarray` | Oversized arrays causing excessive memory allocation |
| Attribute count limit | Sessions holding too many attributes |
| Per-attribute size limit | A single value consuming excessive storage |

Numbers should be grounded in measured data. Setting limits too low may reject valid sessions; setting them too high weakens protection. Record p95/p99 session sizes and set thresholds with safety headroom.

ObjectInputFilter governs Java Serialization graphs. If using JSON, enforce payload limits at the HTTP/store layer, depth/nesting limits if supported by the parser, and attribute size checks before saving.

## 8. Using JSON Does Not Automatically Make Deserialization Safe

JSON is generally easier to inspect and less tightly coupled to Java class descriptors than native serialization. However, JSON is merely a data format. If the deserializer uses metadata to instantiate arbitrary classes, the risk remains.

A payload might carry type metadata:

```json
{
  "@class": "com.example.session.UserPreferences",
  "language": "en",
  "compactMode": true
}
```

If the application lets payloads specify any FQCN on the classpath, data can request instantiation of types outside the session contract. Therefore:
- Never enable unrestricted polymorphic default typing.
- Use a validator allowing only concrete subtypes.
- Prefer logical type IDs over FQCNs when polymorphism is needed.
- Use concrete DTOs and versioned schemas.
- Reject unregistered type IDs.

JSON makes migrations and compatibility easier to build, yet you must still govern the parser, types, sizes, and content.

## 9. Preferring Logical Type IDs Over Java Class Names

When an attribute needs to store multiple implementations, use logical identifiers instead of fully qualified class names.

Example:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CompactPreferences.class, name = "compact"),
    @JsonSubTypes.Type(value = DetailedPreferences.class, name = "detailed")
})
public interface DisplayPreferences {
}
```

The payload uses `kind` with values `compact` or `detailed`. Jackson maps solely to the declared subtypes.

Benefits:
- Renaming packages or classes does not automatically break old sessions.
- Clients do not need to send FQCNs.
- Data contracts are explicit and versionable.
- Unlisted type IDs can be rejected.

Never reuse one type ID for two incompatible structures. When removing a type, keep supporting reads of legacy data while old sessions remain valid, or execute a controlled migration.

## 10. Jackson PolymorphicTypeValidator

If Jackson default typing is needed for fields declared as `Object` or interfaces, configure a `PolymorphicTypeValidator` restricting permitted subtypes. Never use a validator that allows all classes.

Skeleton example with Jackson 2:

```java
PolymorphicTypeValidator validator =
        BasicPolymorphicTypeValidator.builder()
                .allowIfSubType("com.example.session.dto.")
                .allowIfSubType("com.example.session.security.SessionPrincipal")
                .build();

ObjectMapper mapper = JsonMapper.builder().build();

mapper.activateDefaultTyping(
        validator,
        ObjectMapper.DefaultTyping.NON_FINAL,
        JsonTypeInfo.As.PROPERTY
);
```

This example permits only a dedicated DTO package and a specified principal class. In production, narrow the list to the classes genuinely required; allowing an entire package can still be too broad if that package holds unrelated types.

`DefaultTyping` and serializer constructors evolve across Jackson/Spring Data Redis versions. Some APIs may be deprecated in newer releases. Check the Javadoc for your exact version and avoid copying old snippets without auditing the validator.

Whenever possible, use `@JsonTypeInfo`/`@JsonSubTypes` on specific interfaces rather than enabling global default typing for every object.

## 11. Configuring a Custom Serializer for Spring Session Redis

Spring Session Redis lets you replace the default serializer via a `RedisSerializer<Object>` bean named exactly `springSessionDefaultRedisSerializer`. The bean name is part of the extension point; a serializer bean with a different name may be ignored by Spring Session.

Example following common Jackson 2 configuration:

```java
@Configuration
public class SessionRedisSerializationConfiguration {

    @Bean
    RedisSerializer<Object> springSessionDefaultRedisSerializer(
            ObjectMapper objectMapper) {
        ObjectMapper sessionMapper = objectMapper.copy();
        return new GenericJackson2JsonRedisSerializer(sessionMapper);
    }
}
```

This is a serializer configuration skeleton; the supplied `ObjectMapper` must enforce type mapping and subtype validation policies suited to session attributes. Do not reuse the raw application mapper if it already enables broad default typing or includes unneeded modules.

With newer Spring Session/Spring Data Redis versions, documentation may recommend `JacksonJsonRedisSerializer` instead of `GenericJackson2JsonRedisSerializer`. Choose the serializer matching your active dependencies and verify how it represents root types, subtypes, and nulls.

If sessions hold Spring Security objects, register Spring Security's Jackson modules to support types like `SecurityContext` and authentication implementations. Registering modules alone does not replace allowlists for custom DTOs or polymorphic typing policies.

## 12. Spring Security and SecurityContext in Sessions

`SecurityContext` typically holds `Authentication`, principal, and authorities. When persisting the context into Spring Session Redis/JDBC, the serializer must reconstruct the entire required object graph.

Identify:
- The actual principal implementation.
- The authentication token in use.
- Authority types.
- Extra attributes inside the principal.
- Required Spring Security Jackson modules.
- Classes allowed for reconstruction.
- Compatibility between older and newer Spring Security versions.

Do not automatically add all Spring Security packages to the allowlist. Inspect the real object graph and allow only necessary types. Never store raw passwords, secrets, or long-lived access tokens inside the principal/session unnecessarily.

If an authentication type fails to deserialize, Spring Security may fail to restore the context, making the user anonymous or triggering request errors. Test login flows, authenticated requests, logout, and pre-deploy sessions.

## 13. Configuring Custom Serialization for Spring Session JDBC

Spring Session JDBC defaults to converting session attributes into byte arrays via JDK Serialization. You can customize conversion with a `ConversionService` bean named `springSessionConversionService`.

The conversion service must support both directions:
- `Object` to `byte[]` when saving attributes.
- `byte[]` to `Object` when reading attributes.

When using JSON, the deserializer still requires type mapping and allowlists just like Redis. Merely swapping converters does not automatically make payloads safe.

Bean structure example:

```java
@Bean("springSessionConversionService")
GenericConversionService springSessionConversionService(
        ObjectMapper objectMapper) {

    ObjectMapper sessionMapper = objectMapper.copy();
    GenericConversionService conversions = new GenericConversionService();

    conversions.addConverter(
            Object.class,
            byte[].class,
            new SessionJsonSerializer(sessionMapper)
    );

    conversions.addConverter(
            byte[].class,
            Object.class,
            new SessionJsonDeserializer(sessionMapper)
    );

    return conversions;
}
```

`SessionJsonSerializer` and `SessionJsonDeserializer` are application-defined converters performing JSON encoding/decoding with the same mapper and type policy. Handle exceptions, schema versions, and invalid type IDs properly; never return empty objects when deserialization fails.

With Spring Security, register the appropriate Jackson modules and test stored principal/authentication types. Do not mutate the global application mapper when only sessions need a dedicated serializer.

## 14. JDBC Schema Must Match the Serialization Format

If a JDBC converter writes JSON while the database column remains designed for binary byte arrays, queries can fail or store data in the wrong format. For instance, PostgreSQL can use a `JSONB` column for session attributes, yet the schema and insert/update SQL must be adjusted accordingly.

Coordinate:
1. `springSessionConversionService` converts Objects to bytes/text per design.
2. The deserializer reads back the exact format and restores types.
3. The attribute column uses a matching data type, such as JSONB or BLOB/BYTEA.
4. Repository SQL marshals values in and out using the right type.
5. Every instance uses the same schema and converter.

Spring Session JDBC supports customizing queries via `SessionRepositoryCustomizer` and the query setters on `JdbcIndexedSessionRepository`. Exact configuration depends on the DBMS. Never assume declaring a converter alone suffices to switch a BYTEA column to JSONB.

## 15. Store Only Small, Stable DTOs in Sessions

The best way to cut risk is reducing the number of types needing deserialization. Sessions should contain small data directly serving requests.

Store:
- User ID or tenant ID.
- Cart ID or workflow ID.
- Small DTOs with stable schemas.
- UI preferences or transient state.
- SecurityContext per Spring Security configuration.

Avoid storing:
- JPA entities and lazy proxies.
- Large object graphs with circular references.
- `HttpServletRequest`, `HttpServletResponse`, or request-scoped objects.
- Connections, sockets, executors, threads, or file handles.
- Objects tied to volatile internal library implementations.
- Authoritative business data that belongs in the database.

For example, instead of storing an entire entity:

```java
session.setAttribute("order", orderEntity);
```

store the identifier:

```java
session.setAttribute("activeOrderId", order.getId());
```

On the next request, the application loads the order from the business repository. This shrinks session size, reduces the number of types needing allowlisting, and lowers coupling with the persistence layer.

## 16. Payload Versioning and Rolling Deployment Compatibility

During rolling deployments, old and new instances may read/write sessions concurrently for a period. If the serializer or DTOs change incompatibly, one node may fail to read data just written by another node.

Risky changes:
- Renaming packages or classes under Java Serialization.
- Changing type IDs in JSON.
- Changing a field's data type.
- Removing a field still required by old code.
- Altering enum constants.
- Changing Jackson modules or allowlists.
- Changing SecurityContext/principal structure.

DTOs can be versioned:

```java
public record CartSessionData(
        int schemaVersion,
        List<String> productIds,
        String currency
) {
}
```

When reading older payloads, an adapter can translate older schemas into the current model. Keep old type IDs and readers while legacy sessions remain valid. When changes cannot stay compatible, consider a fresh Redis namespace, controlled migration, or requiring re-login per product policy.

Never let two incompatible serializer versions write into the same namespace untested.

## 17. Do Not Confuse Allowlists with Integrity Verification

An allowlist only answers: "Is this type permitted to be reconstructed?" It does not answer: "Was this data written by a legitimate application?"

An attacker with write access to Redis can still tamper with fields of a valid DTO—such as modifying `role`, `accountId`, or `workflowState`. The deserializer accepts the type while business data is forged.

Protect separately with:
- Redis/database ACLs and least-privilege credentials.
- TLS for connections.
- Network segmentation.
- Encryption at rest as required.
- Integrity protection or signatures/MACs on payloads if the threat model demands it and proper key rotation is designed.
- Authorization checks against authoritative business sources rather than trusting session attributes blindly.

Never use client-controllable session attributes as the sole basis for admin privileges, balances, or resource ownership.

## 18. Handling Invalid Payloads

When deserialization fails, distinguish between:
- Type not in allowlist.
- Truncated or malformed payload.
- Class no longer on classpath.
- Unsupported schema version.
- Payload exceeding size/depth limits.
- Valid object graph violating business invariants.

Do not catch every exception and silently return an empty session without recording it. Doing so can mask compatibility failures or create ambiguous security behavior.

Common policy:
1. Refuse to restore the corrupted session.
2. Never grant privileges based on an unrestored context.
3. Record metrics and log error type, repository, and serializer version.
4. Mask the session ID and never log full payloads.
5. Delete the broken session only after verifying the ID and safety of the action.
6. Require re-authentication when SecurityContext cannot be restored.
7. Monitor error rates after rolling deployments.

If automating deletion of broken sessions, avoid accidentally deleting a freshly updated session concurrently. With Redis, use repository APIs and account for race conditions when sessions expire or get rewritten; never delete keys by internal naming conventions without understanding version structure.

## 19. Testing Allowlists and Deserialization

Testing must cover both valid and invalid payloads.

**Valid round-trip**
1. Create a session DTO.
2. Serialize using the production serializer.
3. Deserialize back.
4. Verify type, fields, and values are preserved.

**Rejecting disallowed types**
1. Craft a payload with an unregistered type ID or non-allowlisted class.
2. Attempt deserialization.
3. Verify rejection and that no unwanted object is instantiated.
4. Verify the error is recorded without leaking sensitive payloads.

**Resource limits**
- Payload exceeding `maxbytes`.
- Object graph exceeding `maxdepth`.
- Excessive references.
- Oversized arrays.
- Collections with too many elements.
- Excessively deep JSON nesting.

**Compatibility**
- Sessions written by the previous version.
- Legacy type IDs.
- DTOs missing new fields.
- Legacy principals and SecurityContexts.
- Rolling deployments with two application versions.

Testing a serializer in isolation does not prove the repository actually uses that bean. For Redis, run integration tests through Spring Session's Redis repository. For JDBC, test `springSessionConversionService`, the schema, and real SQL. Use real Redis/test databases or Testcontainers where appropriate.

## 20. Security Testing for the Session Repository

An integration test suite should verify:
- The Redis serializer bean is named exactly `springSessionDefaultRedisSerializer`.
- The JDBC conversion service is named exactly `springSessionConversionService`.
- All instances use the same mapper, allowlist, and schema version.
- SecurityContext serializes and deserializes successfully.
- Non-allowlisted principals are rejected.
- Unknown type IDs are rejected.
- Corrupted sessions are never treated as authenticated.
- Logout and invalidation prevent session restoration.
- Oversized or overly deep payloads are rejected.
- Legacy post-deploy sessions are read or revoked per defined policy.

Never use live code-executing malicious payloads in production environments. Negative tests should use harmless test classes designed to prove the filter rejects them, paired with synthetic data.

## 21. Rollout Process for Serializer Changes

When changing a serializer or allowlist:

1. Inventory every session attribute and runtime type currently stored.
2. Identify whether the repository is Redis or JDBC.
3. Verify the exact serializer/conversion service Spring Session actually uses.
4. Choose small DTOs and stable type IDs.
5. Construct a minimal allowlist.
6. Enable size and object graph limits.
7. Test valid payloads, invalid payloads, and legacy sessions.
8. Align configuration across every instance.
9. Deploy compatibly or switch to a new namespace.
10. Monitor deserialization errors, revoked sessions, and re-login rates.

Never widen an allowlist to an entire package just to silence post-deploy errors. Identify which class is being written, why it appeared, and whether the session should hold that class at all.

## 22. Safety Checklist

- Sessions hold only small, stable DTOs and genuinely needed data.
- Never deserialize client-submitted bytes directly with Java native serialization.
- Redis serializer is configured via the `springSessionDefaultRedisSerializer` bean.
- JDBC converter is configured via `springSessionConversionService` when customization is needed.
- Jackson polymorphic typing enforces a specific validator/allowlist.
- Logical type IDs are preferred for polymorphic types.
- Java native serialization enforces an appropriate ObjectInputFilter if still in use.
- Depth, reference count, stream size, array length, and attribute counts are capped.
- Principals and SecurityContexts are tested with the actual serializer.
- Unnecessary packages or classes are never permitted.
- Every instance shares the same serializer, schema, and type mapping.
- Versioning, migration, or legacy-session revocation plans are in place.
- Redis/databases are protected via ACLs, TLS, and least privilege.
- Error logs never contain cookies, raw session IDs, or sensitive payloads.
- Integration tests cover invalid payloads and legacy sessions.

Spring Session can safely restore only the data types that the application explicitly defines and controls. For Java Serialization, use ObjectInputFilter to constrain classes and object graph sizes; for JSON, restrict polymorphic types with allowlists or logical type IDs. Redis uses the `springSessionDefaultRedisSerializer` bean to customize serialization, while JDBC uses `springSessionConversionService` and compatible schemas/queries. Combining these measures with small DTOs, payload versioning, least-privilege data store access, and negative testing reduces deserialization risk and prevents session failures across multi-instance deployments.

## References

- [Spring Session — Redis Configurations](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration and JSON Attributes](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Oracle Java — ObjectInputFilter API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/ObjectInputFilter.html)
- [Jackson — Polymorphic Deserialization](https://github.com/FasterXML/jackson-docs/wiki/JacksonPolymorphicDeserialization)
