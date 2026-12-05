# Generating Identifiers, Randomness Sources, and SessionIdGenerator by Version

A Session ID is the identifier that a client sends back in a cookie or header so the server can locate the stored session. In applications using Spring Session, the repository may reside in Redis or JDBC and be shared across multiple instances. Therefore, a session ID is not merely a technical key: anyone holding a valid ID can be treated by the server as the owner of that session. Protect it as a bearer credential.

Spring Session generates secure random IDs by default. In most applications, you should keep the default instead of writing your own algorithm. When there are explicit requirements around format, length, randomness source, or integration standards, Spring Session provides the SessionIdGenerator extension point starting in version 3.2. This lesson explains how to generate unpredictable IDs, how to configure the SPI by version, impacts on Redis/JDBC, and how to test in multi-instance deployments.

## 1. Distinguishing Identifiers, Uniqueness, and Unpredictability

A session ID must satisfy two goals simultaneously:

- **Unpredictable:** outsiders cannot deduce the next valid ID from previously observed IDs.
- **Sufficiently unique:** the probability of two sessions receiving the same ID must be astronomically low across the system's scale and operating lifetime.

These two goals are related but not identical. An incrementing counter can produce unique values that are easily predictable. A long string may look complex yet remain weak if constructed from a timestamp, username, IP address, or sequence number.

A session ID is typically used as a capability: the client sends the ID, and the server queries the repository and restores state. If an attacker guesses or steals the ID, they can hijack the session until the ID is revoked, expired, or replaced. Thus, IDs must be generated using a cryptographic randomness source, not merely a uniqueness-generating algorithm.

### 1.1. Entropy Matters More Than Display Length

Entropy represents the degree of uncertainty of a value. If an ID has 128 bits of entropy, the ideal value space has size 2^128. Adding fixed characters or appending a timestamp does not proportionally increase entropy.

| ID Generation Method | Characteristics | Assessment |
|---|---|---|
| Sequential counter | Easy to predict the next value | Unsafe |
| Current timestamp | Predictable search space based on time | Unsafe |
| Hash of username and timestamp | Inputs can be predicted or searched | Not a replacement for CSPRNG |
| UUID version 4 | Uses strong randomness; has 122 random bits due to version/variant bits | Good default for most systems |
| 32 bytes from SecureRandom | 256 random bits before encoding | Suitable when there is a valid reason for a longer token |

Do not judge security solely by character count. A 64-character ID generated from a counter can be weaker than a 36-character random UUID.

## 2. Cryptographic Randomness Sources

In Java, use java.security.SecureRandom to generate random bytes. SecureRandom is the API intended for cryptographic random numbers and is implemented via JCA providers.

Do not use the following sources to create session IDs:

- java.util.Random.
- ThreadLocalRandom.
- Math.random().
- Timestamps, sequences, database auto-increment IDs, or hashes of user data.
- Custom-written pseudorandom number generators.
- SecureRandom manually seeded with time, PID, hostname, or predictable values.

Typically, create a single SecureRandom instance for the singleton generator and call nextBytes for each ID. Do not recreate the generator on every request. Do not manually seed it with application data; let the JVM/provider initialize the entropy source from the environment.

### 2.1. Default Random UUID

Spring Session uses UuidSessionIdGenerator as the default choice in versions supporting the SPI. This class generates IDs using java.util.UUID. UUID version 4 dedicates most bits to random data while reserving a few bits to indicate version and variant.

Random UUIDs are a suitable choice for most web applications. Change them only when there is a concrete requirement, such as a different length/format, compatibility with an integrated system, or an evaluated security policy.

Do not replace the default UUID simply because the ID looks short or to prepend an application name prefix. Prefixes add no entropy; if you want to distinguish environments or tenants, use repository namespace configuration and operational metadata instead of embedding identifying data in a bearer token.

## 3. Which Version Introduced SessionIdGenerator?

The API for customizing ID generation has changed across Spring Session generations. Check the actual dependency version before writing imports or calling setters.

| Spring Session Version | Approach |
|---|---|
| Before 3.2 | No shared SessionIdGenerator SPI like the current API. Default repositories still generate IDs securely; MapSession uses random IDs by default. Do not use 3.2+ import examples in older projects. |
| 3.2 and later | Provides org.springframework.session.SessionIdGenerator and UuidSessionIdGenerator. You can provide a bean or configure the repository directly when instantiating it manually. |
| 3.2.x, 3.3.x, 3.4.x, 3.5.x, and 4.x | The SessionIdGenerator API is a published extension point; check the Javadoc for your exact minor version and repository type. |

The SPI was introduced in the 3.2 line. In milestone or snapshot builds, API names may differ prior to stabilization; do not copy milestone examples into release builds. Use BOM/dependency management to keep Spring Session and Spring modules aligned on the same release line.

### 3.1. API Types to Recognize

In Spring Session 3.2+:

- SessionIdGenerator resides in the org.springframework.session package.
- The generate() method returns a String.
- UuidSessionIdGenerator is the default implementation that generates random UUIDs.
- MapSession and supported repositories can accept a SessionIdGenerator.
- Spring Session configuration can consume an application-provided SessionIdGenerator bean.

SessionIdGenerator is a Spring Session SPI. It is not HttpSessionIdResolver, CookieSerializer, or WebSessionIdResolver. Those components determine how the client sends/receives the ID; the generator only creates the new ID value.

## 4. Default Configuration: No Need to Generate IDs Manually

If no custom generator is declared, Spring Session uses the repository's default strategy. In Spring Session 3.2+, the standard default is UuidSessionIdGenerator.

For standard configurations such as @EnableJdbcHttpSession or @EnableRedisHttpSession, there is no need to declare a bean just to repeat the default. Add a SessionIdGenerator bean only when you genuinely want to change the algorithm:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.SessionIdGenerator;
import org.springframework.session.UuidSessionIdGenerator;

@Configuration
public class SessionIdConfiguration {

    @Bean
    SessionIdGenerator sessionIdGenerator() {
        return UuidSessionIdGenerator.getInstance();
    }
}
~~~

The example above demonstrates explicitly referencing the default implementation. In applications without customization requirements, you can omit this bean altogether and let Spring Session configure it automatically.

## 5. Creating a Custom SessionIdGenerator with SecureRandom

Suppose a system requires lowercase hexadecimal IDs and wants to use 32 random bytes. Each byte carries 8 bits of entropy; 32 bytes equal 256 bits. Hex encoding produces a 64-character string, with each character representing 4 bits.

~~~java
import java.security.SecureRandom;
import java.util.HexFormat;

import org.springframework.session.SessionIdGenerator;

public final class SecureSessionIdGenerator implements SessionIdGenerator {

    private static final int RANDOM_BYTES = 32;
    private static final HexFormat HEX = HexFormat.of();

    private final SecureRandom secureRandom = new SecureRandom();

    @Override
    public String generate() {
        byte[] randomBytes = new byte[RANDOM_BYTES];
        this.secureRandom.nextBytes(randomBytes);
        return HEX.formatHex(randomBytes);
    }
}
~~~

Characteristics of this example:

- Each call to generate() draws 32 fresh bytes from SecureRandom.
- Default HexFormat produces lowercase hex digits.
- The ID is 64 characters from the set 0-9 and a-f.
- Contains no username, timestamp, node name, or business data.
- A single SecureRandom instance is reused by the generator; a new randomness source is not instantiated on every call.

Java HexFormat was added in Java 17. Spring Session 3.2+ targets modern Java runtimes; if your project has different runtime constraints, use an encoder compatible with your target Java version and re-verify the output format.

### 5.1. Registering the Bean for Spring Session

For repository configurations managed by Spring Session:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.SessionIdGenerator;

@Configuration
public class SessionIdConfiguration {

    @Bean
    SessionIdGenerator sessionIdGenerator() {
        return new SecureSessionIdGenerator();
    }
}
~~~

When a SessionIdGenerator bean is provided, the corresponding Spring Session configuration uses that generator to create new session IDs. This applies to supported repository configurations; verify the exact module and version when using specialized setups.

If the application instantiates SessionRepository manually instead of relying on annotations or auto-configuration, set the generator directly on implementations that expose the setter:

~~~java
repository.setSessionIdGenerator(sessionIdGenerator);
~~~

This setter exists on repositories such as JdbcIndexedSessionRepository and RedisSessionRepository in Spring Session 3.2+. Only call the setter if the actual repository type and version expose that API. Do not use reflection to modify internal fields when a setter does not exist.

### 5.2. Maintain One Clear Strategy

The application should have one clearly selected generator for the repository in use. If multiple beans of the same type exist and configuration does not specify which bean to use, startup may fail or the repository may pick up the wrong strategy.

Do not create different generators per request, tenant, or node without an explicit design. Every node must accept the ID format issued by other nodes; generation does not need shared random state across nodes, but the format contract must be compatible.

## 6. Choosing an ID Format

The ID format affects cookies, database schemas, indexes, logs, proxies, and integration tools. Choose a simple format with no identifying data and an appropriate length.

| Format | Example Characteristics | Notes |
|---|---|---|
| Standard UUID | 36 characters with hyphens | Compatible by default with common JDBC schemas |
| 32-byte Hex | 64 lowercase hex characters | Easy to inspect, URL-safe; requires increasing default JDBC column length |
| 32-byte URL-safe Base64 | Around 43 characters, padding optional | Shorter than hex; requires attention to case-sensitive database comparisons |
| Prefixed string | e.g., app- plus token | Prefixes add no entropy and lengthen cookies/schemas |

Do not use standard Base64 if + or / characters cause issues with transport layers. If using URL-safe Base64, verify whether all components preserve uppercase and lowercase characters. A session ID is an opaque value and must be compared with exact matching.

In the lowercase hex example, the string is easy to transmit in cookies, URL-safe, and case-independent. In return, 32 random bytes become 64 characters, which is longer than a standard UUID.

## 7. Impact on the JDBC Schema

This is something that must be checked before deploying a custom generator. Spring Session's default JDBC schema typically declares:

~~~sql
SESSION_ID CHAR(36) NOT NULL
~~~

This length fits a standard 36-character UUID. The example generator produces 64-character IDs; if the schema is left unchanged, inserts may fail, truncate data, or raise errors depending on the database and configuration.

Before enabling a longer generator:

1. Determine the maximum length of the new ID.
2. Create a database migration to widen the SESSION_ID column enough to hold the value.
3. Preserve the unique index on SESSION_ID.
4. Check index length limits and encoding/collation rules for your database engine.
5. Deploy the migration before nodes begin issuing new IDs.
6. Test insert, lookup, ID rotation, and delete with the new format.

For a 64-character hex token, consider VARCHAR(64) or a wider column to allow headroom for future changes. Appropriate ALTER TABLE syntax and column types depend on PostgreSQL, MySQL, SQL Server, Oracle, or whichever database is in use; write migrations tailored to your actual dialect.

Do not automatically change PRIMARY_ID just because SESSION_ID is longer. PRIMARY_ID is the internal key of the session table; SessionIdGenerator generates the session ID used by the client. The two values serve different purposes.

### 7.1. Indexes and Collation

SESSION_ID needs exact lookups and a unique constraint/index. If the format includes both uppercase and lowercase letters, a case-insensitive collation could cause two distinct strings to be treated as the same value. In that case, a case-sensitive collation or comparison type is required.

The lowercase hex example uses only 0-9 and a-f, avoiding case ambiguity in the generator. Even so, verify the column type, collation, and index on the real database; do not extrapolate from H2 or test environments.

## 8. Impact on Redis and Supporting Systems

Redis does not have a fixed 36-character SESSION_ID column like the default JDBC schema, but the ID is typically incorporated into key names or storage structures. Longer IDs produce longer keys and slightly increase metadata overhead.

Check that:

- Repository namespace/key format is configured consistently.
- No scripts or operational tools assume IDs are 36-character UUIDs.
- No regexes in proxies, WAFs, log parsers, or API gateways accept only UUIDs.
- Cookies/headers are preserved verbatim without unintended decoding or normalization.
- All nodes share the same serializer and repository configuration.

Do not manually modify Spring Session's internal keys to match a generator. The repository is responsible for mapping IDs into storage structures. Applications should use the SessionRepository API rather than constructing or parsing keys directly.

## 9. SessionIdGenerator and Cookie Resolvers Are Separate Concerns

Conceptual flow:

1. The repository calls SessionIdGenerator to create a new ID.
2. The session is stored in Redis/JDBC under that ID.
3. The resolver/serializer sends the ID to the client, typically via a cookie.
4. The client sends the cookie/header back on subsequent requests.
5. The resolver extracts the ID and the repository looks up the corresponding session.

For Servlet, a CookieSerializer such as DefaultCookieSerializer controls cookie name, path, domain, and cookie flags. For WebFlux, WebSessionIdResolver controls how the ID is sent and read. These components do not generate session IDs.

Changing the cookie name does not change entropy. Appending a jvmRoute or routing suffix also adds no entropy. If a cookie is exposed, an attacker can still use the valid session ID value; protect the cookie with HTTPS, Secure, HttpOnly, appropriate SameSite settings, and avoid logging the value.

## 10. Rotating Session IDs After Authentication

Session fixation occurs when an attacker knows a victim's session ID beforehand and tricks the victim into continuing to use that ID after logging in. After authentication, the application must change the session ID using Spring Security/Servlet fixation protection.

SessionIdGenerator supplies the new value for ID creation or ID rotation in the repository. The application should not manually assign an arbitrary string to a cookie or directly update the SESSION_ID column.

After changing the ID:

- The client must receive the new ID.
- The old ID must no longer be accepted to restore the authenticated session.
- Valid session attributes must be preserved according to the fixation strategy.
- Subsequent requests using the new ID must find the same session state.
- Verify that all nodes handle the ID properly after rotation.

Do not confuse rotating a session ID with creating an entirely new account or brand-new session. Rotation replaces the session's identifier through the framework mechanism while preserving session data according to policy.

## 11. Changing the Generator in a Running System

Changing the ID generation algorithm does not mean rotating the IDs of all existing sessions. Existing sessions continue carrying their issued IDs until they expire, log out, or are revoked. The new generator applies only when creating new sessions or when the framework needs a new ID, such as during rotation.

Old and new IDs can coexist if the repository treats IDs as opaque strings and every node supports the required lengths and formats.

### 11.1. Safe Rolling Deployment

A schema-first, generator-second rollout process:

1. Inventory nodes, Spring Session versions, schemas, and intermediaries that validate ID formats.
2. Widen the SESSION_ID column and index via a backward-compatible migration.
3. Update proxies, WAFs, log parsers, and support tools if they assume 36-character UUIDs.
4. Test old UUID sessions and new IDs against the same repository.
5. Roll out the new generator across nodes according to the rolling deployment plan.
6. Confirm older nodes can look up new IDs if they are still serving traffic.
7. Monitor for session read/write errors, cookie parsing issues, and session fixation rotation failures.
8. Keep the widened schema while older sessions remain active; narrow it only after no long IDs remain and with an explicit plan.

If an older node runs UUID parsing logic instead of treating the ID as an opaque string, it may fail to read new IDs. In that case, upgrade all reader nodes before enabling new ID issuance, or use a compatible transition phase. Do not enable the new generator on a single node without confirming compatibility across the rest.

### 11.2. Rollback

Rolling back application code does not automatically invalidate sessions created with new IDs. If the schema remains wide enough and old code treats IDs as strings, old nodes can keep looking them up. If old code, proxies, or the database schema enforce a 36-character limit, rolling back may render new sessions inaccessible.

Therefore, test rollback before deploying. Do not shrink the SESSION_ID column during the same rollback window if sessions using longer IDs still exist.

## 12. What Should Never Be Embedded in a Session ID

Do not embed the following information into an ID:

- Username, email, or user ID.
- Tenant ID, roles, or permissions.
- Timestamp, expiration time, or login time.
- Hostname, node name, or IP address.
- Application version identifier.
- Business state or order ID.

Such information can leak data, create predictable IDs, or increase coupling between cookies and infrastructure. If tracing or partitioning is needed, use a separate correlation ID or safely managed metadata; do not turn the session ID into a data-carrying structure.

A fixed prefix like app- only helps visual identification and does not make the ID more secure. If namespacing is needed, configure namespaces at the repository level or cookie names per environment.

## 13. Testing the Generator

Tests should verify format, concurrent generation, and repository integration. A basic unit test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.HashSet;
import java.util.Set;

import org.junit.jupiter.api.Test;

class SecureSessionIdGeneratorTests {

    private final SecureSessionIdGenerator generator =
        new SecureSessionIdGenerator();

    @Test
    void generatesOpaqueHexIds() {
        Set<String> ids = new HashSet<>();

        for (int i = 0; i < 10_000; i++) {
            String id = this.generator.generate();
            assertThat(id).hasSize(64).matches("[0-9a-f]{64}");
            assertThat(ids.add(id)).isTrue();
        }
    }
}
~~~

This test verifies format and catches obvious implementation bugs such as empty IDs or duplicates in a small sample. It does not prove 256 bits of entropy and does not replace evaluating the SecureRandom source.

### 13.1. Concurrency Testing

Invoke the generator concurrently from multiple threads and verify:

- Every result matches the expected format.
- No empty or null values occur.
- No errors arise from sharing the generator instance.
- No duplicates occur within the test sample.
- Generation latency suits expected load.

The generator is typically a singleton bean shared across many requests. SecureRandom is designed to be thread-safe; do not create a new SecureRandom per request merely to avoid sharing.

### 13.2. Repository Testing

With a real repository:

1. Call createSession().
2. Verify the ID has the new format.
3. Call save(session).
4. Read it back using findById(id).
5. Call changeSessionId() per the appropriate session API and verify the new ID.
6. Confirm the old ID is no longer accessible per the repository contract.
7. Delete the session and confirm lookup returns nothing.

Run tests against Redis or the same database engine used in production. For JDBC, verify the SESSION_ID column migration and unique index. For Redis, verify key namespaces and lookup/delete operations.

## 14. HTTP and Multi-Instance Integration Testing

Testing the generator in isolation is not enough. Verify the entire lifecycle:

| Scenario | How to Test | Expected Result |
|---|---|---|
| Create new session | Call session-creating endpoint | Cookie carries ID in the expected format |
| Subsequent request | Send cookie back | Repository restores the correct session |
| Rotation after login | Log in and capture new cookie | New ID is issued; old ID is no longer usable |
| Redis/JDBC lookup | Read from repository by new ID | Session is found |
| Two nodes | Create session on A, read on B | B restores the session |
| Old and new IDs coexisting | Create sessions before/after generator switch | Both formats can be looked up during transition |
| JDBC schema | Store ID longer than 36 characters | Insert/lookup succeed, unique index works |
| Proxy/WAF | Send new ID cookie through infrastructure | Not rejected by regex or header limits |
| Rollback | Run previous version node against new IDs | Behavior matches compatibility plan |
| Logging | Create and use session | ID does not appear in logs/traces |

Do not use real production user cookies as fixtures. Tests should generate their own random session IDs and clean up data afterward.

## 15. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| SessionIdGenerator not found at compile time | Project uses Spring Session prior to 3.2 | Use the API for your version or plan an upgrade |
| Generator bean is ignored | Repository instantiated manually or configured outside auto-configuration | Call the setter on supported repositories and check active configuration |
| JDBC insert fails or ID is truncated | SESSION_ID is still CHAR(36) | Widen the column and keep the unique index before enabling the generator |
| Node A creates it but node B cannot read it | Node B parses UUIDs or restricts format/length | Align versions and test opaque IDs across nodes |
| Two distinct IDs collide as duplicates | Case-insensitive database collation | Choose a uniform format or exact case-sensitive collation |
| Long ID is still predictable | Uses timestamp, counter, or Random | Use SecureRandom and evaluate actual entropy |
| Cookie is not sent | Cookie policy, domain/path, proxy, or header limits | Inspect resolver/serializer and infrastructure |
| Session fixation does not rotate ID | Rotation did not run or custom code bypassed strategy | Enable session fixation protection and test old/new IDs |
| Rollback breaks access to new sessions | Old nodes reject new format or schema was shrunk | Keep compatible schema and test rollback |
| Logs contain session ID | HTTP/APM debugging logs cookies or headers | Redact Cookie, Set-Cookie, and sensitive fields |

## 16. Implementation Checklist

- Identify the exact Spring Session version and verify the corresponding API.
- Keep the default UuidSessionIdGenerator unless there is an evaluated requirement to change.
- If customizing on Spring Session 3.2+, implement SessionIdGenerator and use SecureRandom.
- Generate sufficient entropy; do not use timestamps, counters, usernames, or Random.
- Keep the ID opaque without embedding personal data or infrastructure details.
- Register the generator as a bean or configure the repository directly per the version API.
- Check cookie length, proxies, WAFs, log parsers, and database schemas.
- For JDBC, widen SESSION_ID before issuing IDs longer than 36 characters; preserve the unique index.
- Align ID reading capability across all nodes in rolling deployments.
- Test create, lookup, rotation, delete, multi-node, and rollback behavior.
- Never write session IDs or cookies into logs, traces, metric labels, or support tickets.

## 17. Official References

- Spring Session – Common Configurations, section Changing How Session IDs Are Generated: https://docs.spring.io/spring-session/reference/configuration/common.html
- Spring Session – SessionIdGenerator API: https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/SessionIdGenerator.html
- Spring Session – UuidSessionIdGenerator API: https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/UuidSessionIdGenerator.html
- Spring Session – JdbcIndexedSessionRepository API and default schema: https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/jdbc/JdbcIndexedSessionRepository.html
- Java Platform – SecureRandom API: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html

A session ID is an access credential, so the primary goal is generating an unpredictable value and keeping it opaque throughout its lifecycle. Spring Session 3.2+ provides SessionIdGenerator to replace the default strategy when truly needed; SecureRandom is the right foundation for custom generators. When changing the format, account for the JDBC schema, cookies, proxies, rolling deployments, and cross-node readability rather than merely swapping a single bean in the application.
