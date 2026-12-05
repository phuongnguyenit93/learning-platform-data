# Data Type Mapping, Type Metadata, and Restricting Deserializable Classes

Spring Session stores `HttpSession` attributes in a repository such as Redis or JDBC. When a subsequent request needs to read an attribute, the repository must restore the exact object type so application code can continue using it. Because data is serialized and deserialized across request boundaries, instances, or application versions, the storage format must describe data types, valid subtypes, and boundaries on which classes may be instantiated.

This is not solely a question of JSON versus Java Serialization. An overly permissive serializer can allow unwanted classes to be instantiated; an overly narrow allowlist can break old sessions after deployment. This article covers type mapping, using type metadata, restricting deserializable classes, and maintaining data compatibility when operating Spring Session across multiple instances.

## 1. Why Does a Session Need Data Type Mapping?

A session can contain many kinds of values:

```java
session.setAttribute("userId", "user-42");
session.setAttribute("cartCount", 3);
session.setAttribute("lastSeen", Instant.now());
session.setAttribute("preferences", new UserPreferences("vi", true));
session.setAttribute("recentItems", List.of("A-10", "B-20"));
```

When saved in the repository, the serializer converts these objects into bytes or text. On another request, the deserializer must recreate the corresponding values.

For a simple string, the type can be inferred easily. However, for an attribute declared as `Object`, an interface, or a collection holding multiple element types, raw JSON data may lack sufficient information to determine the exact class to restore.

For example, a `payment` attribute might hold `CardPayment` or `BankTransfer`. Storing only data fields without a rule to distinguish types leaves the deserializer unable to decide which implementation to instantiate.

Data type mapping solves this by defining the relationship between:
- The type declared or expected by the application.
- The concrete type of the stored object.
- The type information written into the serialized payload.
- The classes permitted to be recreated when reading data.

## 2. What Is Type Metadata?

Type metadata is information accompanying the data so the deserializer can identify the concrete type. Depending on the serializer, metadata may be stored as a class name, a logical identifier, or a structure external to the payload.

Example JSON with class name metadata:

```json
{
  "@class": "com.example.session.UserPreferences",
  "language": "vi",
  "marketingEnabled": true
}
```

Another approach uses a logical identifier:

```json
{
  "kind": "preferences",
  "language": "vi",
  "marketingEnabled": true
}
```

These two approaches have different implications:

| Representation | Advantages | Limitations |
|---|---|---|
| Fully Qualified Class Name (FQCN) | Can directly restore the concrete Java type | Couples stored data to package and class names; package refactoring can break old data |
| Logical identifier such as `kind` | More stable format across class renames | Requires maintaining a mapping table from ID to Java type |
| No polymorphic metadata | Simple, readable payload | Suitable only when the target type is already known and the structure needs no subtype selection |

Not every attribute needs type metadata. For DTOs with concrete types and stable structures, the serializer can restore the target type directly. Polymorphic metadata should only be enabled where distinguishing implementations is genuinely required.

## 3. Default Serialization and Differences Between Redis and JDBC

Spring Session stores session attributes using the serializer or conversion mechanism of the active repository. Do not assume a single serializer configuration applies identically to every repository type.

### Redis

With Spring Session Redis, the default serializer is typically based on Java Serialization. The application can provide a `RedisSerializer<Object>` bean named `springSessionDefaultRedisSerializer` to customize how session attributes are serialized.

Example bean declaration:

```java
@Bean
RedisSerializer<Object> springSessionDefaultRedisSerializer() {
    return new JdkSerializationRedisSerializer();
}
```

This explicitly retains the default Java serializer, rather than serving as a universal recommendation for every system. If using JSON, the serializer must handle the actual object types stored in sessions.

### JDBC

Spring Session JDBC stores session attributes in a binary column of the schema. Converting objects to bytes and back is performed through the repository's conversion mechanism. A `RedisSerializer` configuration does not automatically apply to JDBC.

If you need to customize serialization for JDBC, use the `ConversionService` extension point supported by your Spring Session JDBC version, typically configured via a Spring Session conversion service bean. Verify the exact bean name and API for your version before configuring. Ensure both write and read converters share the same format, type mapping rules, and class restriction policies.

Whether choosing Redis or JDBC, the goal remains the same: instances must understand the same data format and restore only types permitted by the application.

## 4. Using JSON with Explicit Type Information

JSON offers the advantage of being easy to inspect, readable with standard tools, and less directly coupled to Java Object Serialization mechanics. However, JSON does not automatically preserve the full runtime type of arbitrary Java objects.

A simple DTO can be defined as follows:

```java
public record UserPreferences(
        String language,
        boolean marketingEnabled
) implements Serializable {
}
```

If the session attribute is always read as `UserPreferences`, the serializer does not necessarily need to store an FQCN. However, if the attribute is declared as an interface or superclass, a subtype mapping rule is needed.

One Jackson approach is declaring logical type IDs for known subtypes:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(
        value = CardPayment.class,
        name = "card"
    ),
    @JsonSubTypes.Type(
        value = BankTransfer.class,
        name = "bank-transfer"
    )
})
public interface PaymentMethod {
}
```

When serialized, the payload can include `kind` with the value `card` or `bank-transfer`. Jackson maps these IDs to the classes declared in `@JsonSubTypes`.

This approach does not require storing Java class names in the payload. Logical IDs remain stable even if packages or implementation names change, provided the application keeps supporting legacy IDs or runs an appropriate data migration.

## 5. GenericJackson2JsonRedisSerializer and Default Typing

In Spring Session Redis, a popular option is `GenericJackson2JsonRedisSerializer`. This serializer supports storing objects with different runtime types. To restore polymorphic objects, it requires type information in JSON; its default configuration can use class-name-based type metadata.

Example serializer bean for Redis:

```java
@Bean(name = "springSessionDefaultRedisSerializer")
RedisSerializer<Object> springSessionDefaultRedisSerializer() {
    ObjectMapper mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .build();

    PolymorphicTypeValidator validator =
            BasicPolymorphicTypeValidator.builder()
                    .allowIfSubType("com.example.session.dto.")
                    .allowIfSubType(ArrayList.class)
                    .allowIfSubType(LinkedHashMap.class)
                    .allowIfSubType(LinkedHashSet.class)
                    .build();

    mapper.activateDefaultTyping(
            validator,
            ObjectMapper.DefaultTyping.NON_FINAL,
            JsonTypeInfo.As.PROPERTY
    );

    return new GenericJackson2JsonRedisSerializer(mapper);
}
```

This example illustrates Jackson 2 and Spring Data Redis with compatible APIs. Add required imports and adjust the class list to match your actual data model. `JavaTimeModule` supports Java date/time types like `Instant` and `LocalDate`; adding this module does not replace a polymorphic type allowlist.

`activateDefaultTyping` makes the serializer/deserializer emit and read metadata for types matching the `DefaultTyping` policy. `PolymorphicTypeValidator` constrains permitted subtypes. Never use a validator that permits all subtypes in production solely to suppress deserialization errors.

Jackson APIs and serializer constructors evolve across versions. Newer Spring Data Redis releases may deprecate older Jackson 2 APIs as the ecosystem transitions toward Jackson 3. Choose a configuration compatible with the Spring Boot, Spring Data Redis, and Spring Session versions your project uses.

## 6. Restricting Deserializable Classes

A deserializer should not arbitrarily instantiate any class simply because a payload requests it. Serialized data can be tampered with if Redis/the database is accessed unauthorizedly, seeded from another environment, or contains untrusted legacy payloads.

A sound allowlist permits only:
- Session DTOs controlled by the application.
- Specific collection types the serializer genuinely needs.
- Standard tested value types, such as specific date/time types.
- Required Spring Security types if sessions store `SecurityContext`.

Avoid allowing broad packages like `org.springframework.` or `com.` just so the serializer can read every object. A broad package can expose unnecessary classes or change across future dependency updates.

With `BasicPolymorphicTypeValidator`, you can allow the application's dedicated DTO package and specific collection types. This list must reflect actual stored session data, not the entire classpath.

If the session stores Spring Security's `SecurityContext`, the serializer may need to restore classes like `SecurityContextImpl`, authentication tokens, and authorities. Do not blindly allow the entire Spring Security package. Inspect the actual object graph, restrict allowed types, and test login, authenticated requests, logout, and legacy session cases.

## 7. Risks of Deserializing Untrusted Classes

Java Serialization can reconstruct object graphs and invoke logic during deserialization. Certain libraries contain gadget classes that, when combined with crafted payloads, can trigger dangerous behavior. Thus, reading untrusted bytes with `ObjectInputStream` carries risks of code execution or unintended resource access.

JSON is not inherently safe either. If overly broad polymorphic default typing is enabled, a payload can instruct Jackson to instantiate unwanted subtypes. Allowlists and `PolymorphicTypeValidator` serve as a critical defense layer.

Principles to follow:

- Only deserialize data from protected stores with controlled write access.
- Enable authentication, ACLs, TLS, and network isolation for Redis; restrict database permissions.
- Never accept raw session payloads directly from users or upload endpoints and feed them to a deserializer.
- Never enable default typing with a validator that permits every class.
- Avoid Java Serialization for arbitrary object graphs unless there is an explicit compatibility need.
- Update dependencies and remove unnecessary libraries containing known gadgets.
- Treat session data in Redis/databases as sensitive data requiring controlled backups, restores, and operational access.

Securing Redis does not replace an allowlist; an allowlist does not replace securing the data store. Combine multiple layers of defense.

## 8. Stable Type Mapping Instead of Class Name Coupling

If JSON contains an FQCN, refactoring packages or renaming classes can prevent old session data from restoring. To reduce this coupling, use stable logical type IDs such as `card` or `bank-transfer`.

Example:

```java
@JsonTypeName("card")
public final class CardPayment implements PaymentMethod {
    private String lastFourDigits;
    // getter/setter
}

@JsonTypeName("bank-transfer")
public final class BankTransfer implements PaymentMethod {
    private String bankCode;
    // getter/setter
}
```

These IDs become part of the storage schema. When renaming a class, you can keep `@JsonTypeName` unchanged so legacy data continues mapping to the new implementation. When removing a subtype, decide whether legacy data will be migrated, read compatibly, or allowed to expire via session timeout.

Never reuse the same type ID for two incompatible structures. For major structural changes, version the DTO or introduce a new type ID with an explicit migration.

## 9. DTO Versioning and Rolling Deployment Compatibility

In a multi-instance cluster, multiple application versions may coexist during a rolling update. New instances must read sessions written by old instances, and old instances may continue handling requests for sessions updated by new instances.

Example DTO with schema version:

```java
public record CartSessionData(
        int schemaVersion,
        List<String> productIds,
        String currency
) implements Serializable {
}
```

When changing structures:
- Add new fields with default values or missing-field handling.
- Avoid changing existing field types without migration.
- Retain support for old type IDs during the transition window.
- Do not delete an old class while active sessions may still contain its data.
- Test both data written by the old version and data written by the new version.

A new version can use an adapter to convert an old DTO into the new model after reading. However, if the serializer no longer recognizes the old type ID, the session fails before adapter logic ever runs. Compatibility must therefore be handled early at the serializer/type-mapping layer.

When a format change cannot remain bidirectionally compatible, consider a new Redis namespace, controlled migration, or requiring users to re-authenticate according to product policy. Never let two incompatible serializers write to the same namespace without testing.

## 10. Choosing Appropriate Data Types for Sessions

Sessions should store small, stable data that directly supports request processing. Suitable types typically include:
- User IDs or business object IDs.
- Small DTOs with primitive fields, strings, and simple collections.
- UI preferences or temporary workflow states.
- Authentication details managed by Spring Security under a compatible configuration.

Avoid storing:
- JPA entities still attached to a persistence context or containing lazy proxies.
- Objects with complex circular references.
- `HttpServletRequest`, `HttpServletResponse`, connections, or open resources.
- Objects containing threads, executors, file handles, or sockets.
- Large DTOs duplicating data already persisted in the database.

For example, instead of storing an entire order entity:

```java
session.setAttribute("order", orderEntity);
```

store an ID or minimal DTO:

```java
session.setAttribute("activeOrderId", order.getId());
```

On the next request, the application loads the latest data from the business repository. This reduces session size, lowers coupling to entity mappings, and makes the serializer easier to govern.

## 11. Common Data Restoration Errors

| Error | Common Cause | Resolution |
|---|---|---|
| `ClassNotFoundException` | Class was removed/moved to another package or instance classpaths diverge | Keep compatibility classes or migrate data |
| `InvalidClassException` | Incompatible `serialVersionUID` or Java Serialization layout | Version data and control class changes |
| Jackson `InvalidTypeIdException` | Type ID is unregistered or rejected by the validator | Inspect mappings and allowlist; do not open all subtypes |
| Jackson `MismatchedInputException` | JSON does not match target type or schema changed | Use stable DTOs and migrations |
| Unable to restore collection | Runtime collection class is missing from allowlist or lacks metadata | Choose stable collection types and allow only needed ones |
| Old sessions fail after deploy | Instances use different serializers or type mappings | Synchronize configuration and test rolling updates |

Never resolve errors by allowing all classes or disabling type metadata validation. Determine which version wrote the payload, which classes are genuinely needed, and whether the data is trustworthy.

In production, avoid logging raw session payloads because they may contain credentials or personal data. Log a masked session ID or safe reference ID, attribute name, and error type at a level sufficient for diagnosis.

## 12. Java Serialization and serialVersionUID

If using Java Serialization, classes must implement `Serializable` and may declare `serialVersionUID`:

```java
public final class UserPreferences implements Serializable {

    private static final long serialVersionUID = 1L;

    private String language;
    private boolean marketingEnabled;
}
```

`serialVersionUID` helps control binary compatibility across class versions. However, keeping the same UID does not guarantee every structural change is semantically compatible. Changing field types, object graph relationships, or invariants can still render old data unusable.

Do not mechanically increment or retain UIDs without analysis. Identify which fields were added, removed, or changed, then test payloads serialized by the old version against the new code.

Java Object Serialization can also be governed by `ObjectInputFilter` to restrict classes, object graph depth, reference counts, and array sizes during restoration. If building a custom Java serializer, integrate filtering according to the Java runtime API in use. Do not assume default Spring Data serializers automatically enforce the filter policy your application requires.

## 13. Testing the Serializer and Allowlist

Testing the serializer standalone helps uncover type-mapping errors before integrating with Spring Session:

```java
@Test
void roundTripsKnownSessionType() {
    RedisSerializer<Object> serializer = springSessionDefaultRedisSerializer();

    UserPreferences source = new UserPreferences("vi", true);
    byte[] bytes = serializer.serialize(source);

    Object restored = serializer.deserialize(bytes);

    assertThat(restored).isInstanceOf(UserPreferences.class);
    assertThat(restored).isEqualTo(source);
}
```

Beyond valid cases, test disallowed types. A payload with an unfamiliar type ID must be rejected rather than silently instantiating an arbitrary class.

The test suite should cover:
1. Strings, numbers, booleans, and standard value types.
2. Permitted session DTOs and collections.
3. Registered polymorphic subtypes.
4. Type IDs absent from the mapping.
5. Classes from disallowed packages.
6. Payloads with missing fields, new fields, or older schema versions.
7. Data written by the previous application version.
8. Sessions containing `SecurityContext` if Spring Security stores it in the session.
9. Creating, reading, updating, and logging out through a real repository.
10. Two instances sharing the same serializer reading sessions written by the other.

With Redis, use a real Redis instance in integration tests to verify which serializer Spring Session actually selects. With JDBC, test the conversion service and JDBC repository schema separately. Standalone serializer tests alone do not prove the repository uses your bean.

## 14. Safe Process for Changing Type Mappings

When updating a serializer or allowlist, proceed in order:

1. Inventory all session attributes currently stored by the application and their actual runtime types.
2. Identify whether the repository is Redis or JDBC and check the serialization extension point for the active version.
3. Choose stable DTOs and avoid storing entities or unnecessary object graphs.
4. Decide between concrete target types, logical type IDs, or class-based type metadata.
5. Build a minimal allowlist for DTOs, collections, and framework types genuinely needed.
6. Test valid payloads, disallowed payloads, and sessions persisted by the previous version.
7. Deploy uniform serializer configurations across all instances.
8. Monitor deserialization errors, lost sessions, and user re-login rates.
9. Remove support for legacy type IDs or classes only after legacy session lifetimes have elapsed or data has been migrated.

Never widen an allowlist just to make an upgrade "work." If a new class appears in a payload, determine why it is being stored and whether it belongs in the session contract.

## 15. Selection Principles

Data type mapping enables Spring Session to accurately restore object graphs from the repository. Type metadata distinguishes subtypes when attributes are typed as interfaces or `Object`. Allowlists and validators restrict which classes can be instantiated, lowering the risk from tampered payloads or unwanted legacy data.

For Redis, customize `RedisSerializer<Object>` via the `springSessionDefaultRedisSerializer` bean. For JDBC, configure the conversion service through the JDBC repository's extension point; the Redis serializer bean does not control JDBC data. When using Jackson polymorphic typing, allow only the exact types sessions genuinely need and prefer stable logical type IDs whenever feasible.

Before deploying, test compatibility across application versions, confirm every instance uses the same serializer, and ensure sessions contain only small, stable data. This keeps session restoration controlled, avoids brittle class-name coupling, and mitigates risks from unsafe deserialization.
