# ObjectMapper and Version-Specific Modules for Spring Security Data

When Spring Session stores `HttpSession` in Redis, session attributes must be converted into storable and restorable data. If the application uses Spring Security configured to store `SecurityContext` in the session, one key attribute is `SPRING_SECURITY_CONTEXT`. This value typically holds `SecurityContext`, `Authentication`, the principal, and the list of authorities. A standard JSON serializer does not necessarily know how to accurately reconstruct these Spring Security types.

Jackson's `ObjectMapper` is responsible for converting Java objects to JSON and reading JSON back. Spring Security's Jackson modules provide additional configuration—typically via mixins and serializers/deserializers—to handle security types supported by Spring Security. When configuring Spring Session Data Redis, you must register the modules matching your Spring Security version and use the same compatible serializer across all instances.

## 1. Why Are Spring Security Jackson Modules Needed?

Spring Session stores `HttpSession` attributes; it does not automatically transform arbitrary Java objects into a fixed business JSON schema. If Spring Security stores `SecurityContext` in the session, the serializer must understand the concrete types inside the context.

A typical context may contain:

- `SecurityContextImpl` or another `SecurityContext` implementation.
- `UsernamePasswordAuthenticationToken` or another `Authentication` type.
- A principal such as `UserDetails`, `User`, or an application-specific principal class.
- `GrantedAuthority` instances, such as `SimpleGrantedAuthority`.
- Additional attributes depending on the authentication mechanism, such as OAuth2 or JWT details if the application uses those modules.

Jackson needs to know how to represent and reconstruct these types. If JSON contains only fields without type information or appropriate deserializers, reading it back can fail or produce types different from what Spring Security expects.

Spring Security modules supply Jackson configuration for a set of framework types. They do not automatically make every custom principal class, third-party token, or arbitrary object placed in the session serializable. The application must still design session attributes with clear, controlled types.

## 2. Where ObjectMapper Sits in the Session Path

In a Servlet application, `SessionRepositoryFilter` delegates the `HttpSession` API to the Spring Session repository. With the Redis repository, the serializer converts metadata and attributes into Redis data. When Spring Security saves `SecurityContext`, the serializer must handle that object during both writes and reads.

```mermaid
sequenceDiagram
    participant Security as Spring Security
    participant Session as HttpSession
    participant Repo as Spring Session Redis Repository
    participant Mapper as Jackson ObjectMapper
    participant Redis as Redis

    Security->>Session: Save SPRING_SECURITY_CONTEXT
    Session->>Repo: Save session attributes
    Repo->>Mapper: Serialize object attributes
    Mapper->>Mapper: Apply Security Jackson modules
    Mapper-->>Repo: JSON with required type information
    Repo->>Redis: Write session data
    Redis-->>Repo: Data persisted

    Note over Redis,Mapper: Subsequent request or another instance reads session
    Repo->>Redis: Read session data
    Redis-->>Repo: Session attributes JSON
    Repo->>Mapper: Deserialize attributes
    Mapper->>Mapper: Restore Spring Security types
    Mapper-->>Repo: Java objects
    Repo-->>Session: Provide attributes for request
```

This is a conceptual model. The exact Redis structure and how the serializer is invoked depend on the repository implementation and Spring Session Data Redis version. The key point is that the mapper configuration must be used consistently for both serialization and deserialization.

## 3. Choosing the Matching Jackson and Spring Security Line

Before writing configuration, identify the exact versions of Spring Boot, Spring Session, Spring Security, and Jackson in your dependency graph. Never copy a configuration snippet from one major release and mix it arbitrarily with libraries from another major release.

| Component | What Must Align |
|---|---|
| Spring Boot | BOM and dependency management govern compatible managed versions |
| Spring Session | Repository implementation and serializer integration must match the active Spring Data Redis version |
| Spring Security | Jackson modules must belong to the release line compatible with the Security classes stored in sessions |
| Jackson | Modules, `ObjectMapper`, serializers, and package APIs must belong to the same Jackson line |
| Custom principal | Classes and serializers/mixins must be present on every instance reading the same session |

In the Jackson 2 line, `ObjectMapper` typically resides in `com.fasterxml.jackson.databind`, and familiar Spring Security modules are accessed via `SecurityJackson2Modules`. Newer framework lines may move to different Jackson APIs or packages. When a project uses Jackson 3, do not copy Jackson 2 imports and configurations verbatim; follow the modules and serialization guidance for your project's exact Spring Security/Spring Session release.

In a Spring Boot project, prefer letting Boot's BOM manage Spring Security, Spring Session, Spring Data Redis, and Jackson versions. If you must override a dependency, inspect the full dependency graph to prevent two versions of Jackson or Spring Security from appearing on the classpath simultaneously.

## 4. Registering SecurityJackson2Modules with ObjectMapper

For applications using Jackson 2 and a Spring Security release that provides `SecurityJackson2Modules`, you can retrieve the appropriate modules via the class loader and register them on the mapper.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.security.jackson2.SecurityJackson2Modules;

ObjectMapper objectMapper = new ObjectMapper();
objectMapper.registerModules(
        SecurityJackson2Modules.getModules(getClass().getClassLoader()));
```

`SecurityJackson2Modules.getModules(classLoader)` discovers Jackson modules corresponding to the Spring Security components present on the classpath. Consequently, the module list can differ between two applications with different Security dependencies. If an application also uses OAuth2 Resource Server or OAuth2 Client, verify that the corresponding modules are present in the dependency graph and registered per your release's documentation.

Registering modules teaches Jackson how to handle supported Spring Security types. It is not permission to serialize arbitrary objects. Custom principals, custom `Authentication` types, or custom session attributes still need explicit handling.

## 5. Configuring the JSON Serializer for Spring Session Data Redis

Spring Session Data Redis can use a `RedisSerializer<Object>` bean as the default serializer for session attributes. In configurations supporting name-based bean lookup, the conventional name is `springSessionDefaultRedisSerializer`.

The example below illustrates a Jackson 2 configuration. Classes allowed to be restored via polymorphic type metadata must be restricted to the exact types your application needs to store. The list in the example is a starting point for a sample app, not an exhaustive allowlist for every `Authentication` kind.

```java
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.BasicPolymorphicTypeValidator;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;
import org.springframework.security.jackson2.SecurityJackson2Modules;

@Configuration
class SessionRedisSerializationConfiguration {

    @Bean(name = "springSessionDefaultRedisSerializer")
    RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        BasicPolymorphicTypeValidator typeValidator =
                BasicPolymorphicTypeValidator.builder()
                        .allowIfSubType("org.springframework.security.core.context.SecurityContextImpl")
                        .allowIfSubType("org.springframework.security.authentication.UsernamePasswordAuthenticationToken")
                        .allowIfSubType("org.springframework.security.core.authority.SimpleGrantedAuthority")
                        .allowIfSubType("org.springframework.security.core.userdetails.User")
                        .allowIfSubType("com.example.security.SessionPrincipal")
                        .allowIfSubType("java.util.ArrayList")
                        .build();

        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModules(
                SecurityJackson2Modules.getModules(getClass().getClassLoader()));
        mapper.registerModule(new JavaTimeModule());
        mapper.activateDefaultTyping(
                typeValidator,
                ObjectMapper.DefaultTyping.NON_FINAL,
                JsonTypeInfo.As.PROPERTY);

        return new GenericJackson2JsonRedisSerializer(mapper);
    }
}
```

Replace `com.example.security.SessionPrincipal` with your actual principal class if your application stores one. Add other types only after confirming they can appear in sessions and must be restored. Some other `Authentication` or principal implementations may need separate modules, mixins, or custom serializers.

`GenericJackson2JsonRedisSerializer` requires type information to restore polymorphic objects. The example configuration uses `BasicPolymorphicTypeValidator` to restrict accepted types. Do not replace the validator with a setup allowing every subtype or enabling broad default typing without controls. If the application already has a shared managed mapper, do not mutate it after it is in use; build a dedicated serializer configuration for Spring Session.

Constructor APIs and default typing configuration can vary across Spring Data Redis/Jackson versions. Cross-check the exact Javadoc and documentation for your active release before adopting the snippet. What matters is that the serializer supports both the types you store and a safe polymorphic deserialization policy.

## 6. Why Must Polymorphic Type Metadata Be Controlled?

A session attribute typed as `Object` can hold multiple implementations. For instance, an `Authentication` attribute might be `UsernamePasswordAuthenticationToken`, `JwtAuthenticationToken`, or a custom token class. When deserializing, Jackson needs to know which implementation to instantiate.

Polymorphic type metadata stores the concrete type name alongside object data. While this restores the right object type, it creates risk if the mapper accepts arbitrary class names from input payloads. If Redis data is tampered with or poisoned, an overly permissive deserializer could attempt to instantiate unintended classes.

Safety principles:

- Allow only necessary, trusted classes; prefer a narrow allowlist.
- Never use `LaissezFaireSubTypeValidator` or an allow-all mechanism for session data that is not completely trusted.
- Protect Redis with authentication, TLS, network isolation, and least-privilege access; a safe serializer does not replace securing the data store.
- Do not store raw passwords, access tokens, or credentials in sessions unless clearly required. Spring Security may erase credentials after authentication, though applications must verify the actual behavior of the `Authentication` in use.
- Never deserialize Redis data controlled by external sources or imported from untrusted environments.

`SecurityJackson2Modules` supplies configuration for the Spring Security types supported by the modules; it does not replace a polymorphic type validator. The two solve different problems: modules teach Jackson Security structures, while the validator restricts which subtypes may be instantiated.

## 7. Handling Custom Principals and Authentication

Many applications use a custom principal class to carry user ID, tenant, display name, or domain attributes. If that class is placed in `Authentication` and `SecurityContext` is saved in the session, the principal class must also be serializable.

Example stable principal DTO:

```java
import java.io.Serializable;

public record SessionPrincipal(
        String userId,
        String tenantId,
        String displayName) implements Serializable {
}
```

The record above illustrates a compact principal holding only data required per request. When using Jackson, verify your Jackson version and record-support settings in the project. If a class needs custom constructors or property mapping, add `@JsonCreator`, `@JsonProperty`, mixins, or custom serializers/deserializers.

Avoid putting JPA entities, services, repositories, request objects, or credential-bearing objects directly inside a principal. Those objects can carry circular references, lazy proxies, excessive payloads, or classloader dependencies. Instead, store a principal DTO with a stable schema and load business data through a service when needed.

For a custom `Authentication`, decide clearly:

1. Does the class actually need to live in the session, or can a smaller representation be stored?
2. Which fields should be serialized and which must be excluded?
3. Can the constructor/deserializer reconstruct the object without calling external services?
4. Is the class available on every instance and compatible across rolling deployments?
5. Is the class listed in the polymorphic validator's allowlist?

If a class changes frequently, consider separating a stable session DTO from the fast-changing domain model.

## 8. Other Spring Security Modules

`SecurityJackson2Modules` can detect Security modules present on the classpath. Exact modules depend on dependencies and release versions. An app using only username/password login has a different set of types than an app using OAuth2 Login, OAuth2 Resource Server, SAML, or extended authentication mechanisms.

| Feature Group | Possible Data Types | What to Check |
|---|---|---|
| Form login / username-password | `SecurityContext`, `UsernamePasswordAuthenticationToken`, `UserDetails`, authorities | Core module, custom principal, and whether credentials were cleared |
| OAuth2 Client / Login | OAuth2 authentication, authorized client, or related principals | OAuth2-dependent modules are present and version-compatible |
| OAuth2 Resource Server | JWT or bearer token authentication | Token types, claims, and related modules can serialize/deserialize |
| Custom authentication | Application-defined `Authentication` class | Custom serializer/mixin, type validator, and class availability |

Never assume every module is registered simply because `spring-security-core` is present. Inspect the classpath, module discovery, and round-trip tests for the exact `Authentication` your app actually uses. Avoid blindly adding dependencies just to silence a deserialization error; first identify the exact failing type and its corresponding module in your release docs.

## 9. Differences Between Jackson 2 and Newer Jackson Lines

The `SecurityJackson2Modules` and `GenericJackson2JsonRedisSerializer` examples here target the Jackson 2 ecosystem. Newer framework lines may change package names, module names, serializer classes, or polymorphic typing configuration. When upgrading Spring Boot/Spring Security, do not just bump dependency versions—review the entire serialization path.

Safe upgrade process:

1. Identify the Jackson major version managed by the Spring Boot BOM.
2. Identify the Spring Security release providing the matching Jackson modules.
3. Check the serializer classes and `ObjectMapper` APIs for that major version.
4. Adapt type metadata/validator setup to the new API; never carry Jackson 2 imports straight into Jackson 3.
5. Create sessions with the old version and read them with the new version in compatibility tests if rolling deployments require it.
6. Create sessions with the new version and read them with the old version if rollback requires backward compatibility.
7. Deploy only after required compatibility directions are verified or a plan exists to force re-authentication.

Do not guess module or artifact names from package names alone. Rely on dependency management and official documentation for your application's exact Spring Security version.

## 10. Data Compatibility Across Multiple Instances

In a multi-instance environment, every node reads the same sessions from Redis. If node A serializes with one `ObjectMapper` while node B deserializes with another mapper, a session may succeed on A but fail when a request routes to B.

Elements that must be synchronized:

- Spring Security modules and their versions.
- Jackson major version, module versions, and serializer implementation.
- Type metadata property and polymorphic validator.
- Custom principal classes, mixins, and serializers/deserializers.
- Property naming rules, null handling, enums, and date/time formats.
- Redis namespace and repository configuration.

During rolling deployments, a session written by the new version may be read by an older version still serving traffic. If formats are incompatible, users may suffer request failures or forced re-logins. Handle this by keeping schemas compatible during transition, using versioned DTOs, separating namespaces by version, or proactively invalidating sessions in a planned upgrade.

Never change the serializer on a single node while leaving other nodes on the old serializer reading/writing the same Redis namespace unless bidirectional compatibility is proven.

## 11. Common Errors When Deserializing SecurityContext

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `InvalidTypeIdException` | Missing type metadata, class absent from validator, or mapper unaware of subtype | Inspect JSON schema/type metadata, validator, and registered modules |
| `ClassNotFoundException` | Principal/token class missing from reading instance's classpath | Synchronize dependencies and deployed classes across nodes |
| `InvalidDefinitionException` | No suitable constructor/property mapping or missing serializer | Use a stable DTO, `@JsonCreator`, mixins, or a custom serializer |
| `NoSuchMethodError` or `NoClassDefFoundError` | Spring Security/Jackson version mismatch or overridden dependency | Inspect dependency tree and BOM |
| Reads on one node but fails on another | Divergent mappers, modules, allowlists, or classpaths across instances | Compare runtime configs and run cross-node read tests |
| Principal missing fields after restoration | JSON property naming or schema changed | Check data version, naming strategy, and DTO compatibility |
| Failures during rolling deployment | New version writes a format old nodes cannot understand | Use compatible schemas, migration, or a session invalidation plan |

When logging errors, record only the exception type, relevant class name, and a sanitized correlation ID. Never log full session JSON, cookies, or session IDs. A failing payload can contain principals, authorities, user details, or credentials.

## 12. Testing the Serializer Standalone

Before testing over HTTP, test round-trip serialization for the actual stored types. This separates Jackson issues from Redis, cookie, or filter issues.

Example test harness with Jackson 2:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.redis.serializer.RedisSerializer;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.context.SecurityContextImpl;

class SessionSecuritySerializationTests {

    private final RedisSerializer<Object> serializer =
            new SessionRedisSerializationConfiguration()
                    .springSessionDefaultRedisSerializer();

    @Test
    void securityContextCanBeSerializedAndRestored() {
        var authentication = UsernamePasswordAuthenticationToken.authenticated(
                "user-42",
                null,
                java.util.List.of(new SimpleGrantedAuthority("ROLE_USER")));
        SecurityContext original = new SecurityContextImpl(authentication);

        byte[] bytes = serializer.serialize(original);
        Object restored = serializer.deserialize(bytes);

        assertThat(restored).isInstanceOf(SecurityContext.class);
        SecurityContext restoredContext = (SecurityContext) restored;
        assertThat(restoredContext.getAuthentication().getName())
                .isEqualTo("user-42");
        assertThat(restoredContext.getAuthentication().getAuthorities())
                .extracting("authority")
                .containsExactly("ROLE_USER");
    }
}
```

This is an illustrative harness; the `UsernamePasswordAuthenticationToken` constructor or factory method, allowlist, and serializer API must match your actual Spring Security/Jackson version. If the validator requires a specific collection or principal type, add that exact type after inspecting the test payload. Never loosen the validator to accept all subtypes just to make tests pass.

Recommended additional test cases:

1. Serialize/deserialize `SecurityContext` containing standard `Authentication`.
2. Round-trip custom principals and custom authorities.
3. Verify payloads containing dates/times, enums, or additional Java types if used by sessions.
4. Confirm types outside the allowlist are rejected.
5. Confirm credentials or sensitive fields are excluded if policy mandates stripping them.
6. Read fixtures generated by the previous application version.

## 13. Integration Testing with Spring Session and Redis

Standalone serializer unit tests do not prove that filters, repositories, and cookies work together. Integration tests should start the app against a test Redis instance, log in through the real filter chain, and replay the session cookie on subsequent requests.

Baseline scenario:

1. Start a test Redis instance and the app configured with Spring Session Data Redis.
2. Authenticate using the real Spring Security mechanism.
3. Verify the response issues a session cookie and `SecurityContext` is persisted in the session.
4. Send a follow-up request with the cookie; verify principal and authorities restore accurately.
5. Send a request to a second instance sharing the same Redis and serializer; verify `SecurityContext` remains readable.
6. Test logout/invalidation so the session can no longer be used.
7. Try reading a session from a prior-version fixture representing a rolling deployment window.
8. Verify error payloads are not logged in full.

Do not merely construct a `SecurityContext` manually in a test and conclude Spring Security integration is complete. Real login flows may produce different `Authentication` classes, principals, and module requirements than hand-constructed objects.

## 14. Process for Upgrading or Changing the Serializer

Changing the serializer can render existing sessions unreadable. Before deploying:

- Inventory the actual attribute types stored in sessions, especially `SecurityContext` and principals.
- Verify both old and new mappers can read the required data.
- Rehearse rolling deployment with at least two application versions in staging.
- Verify the actual Jackson and Spring Security versions on every instance.
- If compatibility cannot be maintained, schedule session invalidation and prepare the re-authentication flow.
- Do not delete Redis keys directly by guessing internal key layouts; use Spring Session APIs or a namespace migration plan.
- Monitor deserialization errors and user re-authentication rates after deployment.

## 15. Key Takeaways

- Spring Session persists session attributes; if Spring Security stores `SecurityContext` in the session, the serializer must handle the Security types inside.
- With Jackson 2, register the appropriate modules via `SecurityJackson2Modules.getModules(classLoader)` when your Spring Security release provides that API.
- Use the serializer bean recognized by Spring Session Data Redis—typically `springSessionDefaultRedisSerializer`—and confirm the exact name for your version.
- Polymorphic type metadata is needed for certain polymorphic objects, yet must be paired with a narrow allowlist validator.
- Spring Security modules do not automatically handle every custom principal or third-party `Authentication`.
- Keep Spring Boot, Spring Session, Spring Security, Spring Data Redis, and Jackson on compatible versions.
- Every instance must share compatible mappers, modules, validators, and custom classes when sharing a Redis namespace.
- Test round-trips for `SecurityContext`, custom principals, disallowed types, prior-version data, and cross-instance requests.
- Never log raw session IDs, cookies, or session JSON; avoid storing unnecessary credentials in sessions.
