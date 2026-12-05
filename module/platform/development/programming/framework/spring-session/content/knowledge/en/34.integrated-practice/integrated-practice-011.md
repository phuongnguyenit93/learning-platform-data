# Changing the Serializer Between Two Application Versions and Testing Compatibility

Spring Session stores `HttpSession` or `WebSession` attributes in Redis/JDBC so multiple instances can restore the same session. The serializer determines how objects such as `SecurityContext`, principals, authorities, and business state are converted to bytes. When switching serializers between two application versions, data written by the old version may become unreadable to the new version; during a rolling deployment, both old and new versions can access the same session store concurrently.

For example, version N uses Java serialization while version N+1 switches to JSON with type metadata. If N writes a session and the load balancer routes the next request to N+1, N+1 must be able to read the old payload. Conversely, if N+1 writes JSON while N still receives requests, N may fail to deserialize the session. A serializer change is therefore a coordinated writer/reader data migration, not just swapping a configuration bean.

This practice establishes a controlled migration strategy, builds two independent application versions sharing Redis/JDBC, tests cross-version reading and writing, and verifies incompatibility cases as well. The focus is preserving user identity and authorities inside `SecurityContext` accurately throughout the transition.

## 1. The Problem: Same Session Store, Different Data Formats

Suppose two application versions are configured as follows:

| Property | Application N | Application N+1 |
|---|---|---|
| Version | Old | New |
| Repository | Spring Session Redis | Spring Session Redis |
| Namespace | `portal:session` | `portal:session` |
| Cookie | `PORTAL_SESSION` | `PORTAL_SESSION` |
| Serializer | Java serialization | JSON serializer |
| Principal | `LegacyPrincipal` | `SessionPrincipalV2` |
| Purpose | Running in production | Rolling out upgrade |

Both applications share the same session ID and key namespace, so they load the same session record. However, each attribute's bytes may be encoded in a different format. If the new serializer does not understand the old payload, reading the session can fail inside `SessionRepositoryFilter` before any controller runs.

Potential errors include:

- `ClassNotFoundException` when an old class is no longer on the classpath.
- `InvalidClassException` when Java serialization metadata is incompatible.
- `SerializationException` or Jackson errors when a type ID is unrecognized.
- Failure to reconstruct `SecurityContext` or principal after deserialization.
- The session being treated as anonymous because the error was caught and turned into “not found”.
- One instance writing a new payload that older instances cannot read.

Never mask deserialization errors by treating every exception as a session miss. “No session” is a valid repository result; “unreadable payload” is a compatibility or data error that must be detected and handled separately.

## 2. Identifying the Scope of the Serializer Change

Before deploying, inventory the data actually serialized:

- `SecurityContext`.
- `Authentication` implementation.
- Principal and nested objects.
- `GrantedAuthority` or custom authorities.
- `WebAuthenticationDetails` and other authentication details.
- Business attributes such as cart IDs, workflow DTOs, and preferences.
- Objects added to the session by third-party libraries.

With Spring Session Redis, the attribute serializer determines how each value is written into the session structure. Session keys/metadata and attributes do not necessarily share the exact same format. With Spring Session JDBC, attribute data passes through repository conversion/serialization and is stored in the attributes table; do not assume a Redis serializer bean also governs JDBC.

Inspect the actual repository, active serializer/converter beans, and a real payload produced by the current version. Never inspect only the new configuration and guess the old format.

## 3. Defining a Versioned Format

A safe strategy places an identifying format marker before new payloads. For example:

```text
V1: bytes produced by the old serializer, with no application header
V2: "SSN2" + version byte + JSON payload
```

The marker tells the reader which parser to use. Do not blindly try deserializing with JSON, catching exceptions, and falling back to Java serialization for arbitrary bytes. The reader must explicitly recognize permitted formats and reject unknown payloads.

The format contract should specify:

- Magic/header and version.
- Serializer used for each version.
- Type IDs or principal/`Authentication` schemas.
- Rules for new fields, legacy fields, and default values.
- Rules for handling invalid payloads.
- When support for reading the old version ends.
- Write policy: which nodes are permitted to write V1/V2 in each phase.

For legacy Java serialization, stream headers normally start with bytes `AC ED 00 05`. Only use that detection if you have verified the old version actually uses matching Java serialization. If the legacy format differs, define a detector matching that exact format.

## 4. Dual-Read, Single-Write Strategy

During a rolling deployment, the typically safe rollout is **reading both V1 and V2 while writing only one format at a time**.

Initially, all instances continue writing V1. The new version deploys with a reader that understands both V1 and V2, while keeping its writer on V1. Once every old V1-only reader instance has been replaced, switch the writer to V2. From that moment onward, never reintroduce an old V1-only reader instance into the same namespace.

```mermaid
flowchart TD
    P0[Phase 0: all nodes read/write V1] --> P1[Phase 1: deploy dual-reader nodes]
    P1 --> P2[All nodes can read V1 and V2; writers still emit V1]
    P2 --> P3[Drain every V1-only reader]
    P3 --> P4[Switch writer to V2]
    P4 --> P5[Migrate or expire remaining V1 attributes]
    P5 --> P6[Remove V1 reader after evidence confirms none remain]
```

Never switch the writer to V2 while any V1-only N instance remains active. If rolling back to N after V2 has been written, N may fail to read new sessions. Rollbacks require either a bridge release capable of reading both V1/V2 or reverting prior to the writer switch with a tested data plan.

## 5. Example Serializer Wrapper for Redis

The following example illustrates a serializer capable of reading both V1 and V2 payloads. The writer stays on V1 while deploying compatible readers, and switches to V2 afterward. This is a skeleton that must be adapted to your actual serializers, Spring Data Redis version, and class/type policies.

```java
public final class VersionedSessionSerializer
        implements RedisSerializer<Object> {

    private static final byte[] MAGIC = {'S', 'S', 'N', '2'};
    private static final int VERSION_2 = 2;

    private final RedisSerializer<Object> legacySerializer;
    private final RedisSerializer<Object> jsonSerializer;
    private final boolean writeVersion2;

    public VersionedSessionSerializer(
            RedisSerializer<Object> legacySerializer,
            RedisSerializer<Object> jsonSerializer,
            boolean writeVersion2) {
        this.legacySerializer = legacySerializer;
        this.jsonSerializer = jsonSerializer;
        this.writeVersion2 = writeVersion2;
    }

    @Override
    public byte[] serialize(Object value) throws SerializationException {
        if (!this.writeVersion2) {
            return this.legacySerializer.serialize(value);
        }

        byte[] payload = this.jsonSerializer.serialize(value);
        if (payload == null) {
            return null;
        }

        ByteBuffer buffer = ByteBuffer.allocate(MAGIC.length + 1 + payload.length);
        buffer.put(MAGIC);
        buffer.put((byte) VERSION_2);
        buffer.put(payload);
        return buffer.array();
    }

    @Override
    public Object deserialize(byte[] source) throws SerializationException {
        if (source == null) {
            return null;
        }

        if (hasVersion2Header(source)) {
            int version = source[MAGIC.length] & 0xff;
            if (version != VERSION_2) {
                throw new SerializationException("Unsupported session format version");
            }
            byte[] payload = Arrays.copyOfRange(source, MAGIC.length + 1, source.length);
            return this.jsonSerializer.deserialize(payload);
        }

        if (hasExpectedLegacyHeader(source)) {
            return this.legacySerializer.deserialize(source);
        }

        throw new SerializationException("Unknown session attribute format");
    }

    private static boolean hasVersion2Header(byte[] bytes) {
        return bytes.length >= MAGIC.length + 1
                && Arrays.equals(
                        Arrays.copyOfRange(bytes, 0, MAGIC.length), MAGIC);
    }

    private static boolean hasExpectedLegacyHeader(byte[] bytes) {
        // Only valid if V1 format has been confirmed as Java serialization.
        return bytes.length >= 4
                && (bytes[0] & 0xff) == 0xAC
                && (bytes[1] & 0xff) == 0xED
                && bytes[2] == 0x00
                && bytes[3] == 0x05;
    }
}
```

This illustrative snippet needs imports, max-size checks, empty-payload handling, safe logging, and tests for every branch. If V1 is not Java serialization, replace `hasExpectedLegacyHeader` with a detector for your legacy format. Never fall back to the legacy serializer for unrecognized payloads.

Important note: native Java serialization carries risks when deserializing untrusted data. If reading V1 is unavoidable, restrict allowed deserializable classes per JDK/serializer capabilities, protect write access to Redis/JDBC, and plan V1's retirement. The wrapper only bridges format compatibility; it does not inherently make legacy deserialization safe.

## 6. Configuring JSON Serialization for Spring Security

If V2 uses JSON, principals and `SecurityContext` must serialize and deserialize under an explicit schema. Spring Security provides Jackson modules for supported types. A common Spring Session Redis configuration example:

```java
@Configuration
class SessionSerializerConfiguration {

    @Bean("springSessionDefaultRedisSerializer")
    RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModules(
                SecurityJackson2Modules.getModules(
                        getClass().getClassLoader()));

        RedisSerializer<Object> json =
                new GenericJackson2JsonRedisSerializer(mapper);

        RedisSerializer<Object> legacy = new JdkSerializationRedisSerializer();

        boolean writeV2 = Boolean.parseBoolean(
                System.getProperty("session.serializer.write-v2", "false"));

        return new VersionedSessionSerializer(legacy, json, writeV2);
    }
}
```

This is a conceptual configuration example. Bean names, constructors, packages, and how Spring Session discovers the serializer may vary by version. In production, use properties managed by application configuration instead of reading system properties directly, and verify that the repository actually uses this bean.

If building a custom `ObjectMapper`, inspect type metadata, Java Time/Kotlin modules if needed by the principal, constructor mappings, and polymorphic type validators/allowlists. Never enable broad default typing just to let Jackson deserialize arbitrary `Authentication` implementations.

With JDBC, configure serializers/converters via the extension points of `JdbcIndexedSessionRepository` and `ConversionService` appropriate to your version. Never treat a Redis serializer bean as proof that JDBC changed formats.

## 7. Changing the Principal Alongside the Serializer

Serializer changes often accompany principal class changes. V1 example:

```java
public class LegacyPrincipal implements Serializable {
    private static final long serialVersionUID = 1L;
    private String username;
    private List<String> roles;
}
```

V2 can use a compact DTO:

```java
public record SessionPrincipalV2(
        String subject,
        String tenant,
        List<String> authorityNames,
        int schemaVersion) implements Serializable {
}
```

Converting V1 to V2 must validate subject, tenant, and authorities against trusted sources. Do not blindly copy old role lists if permissions may have changed. Do not carry password hashes, emails, or excess profile data into the new DTO if the session does not need them.

If JSON type metadata stores fully qualified class names, renaming packages or classes can also couple V2 payloads to class names. Type aliases/versioned schemas and explicit converters can reduce coupling, provided deserializable types remain tightly restricted.

## 8. Phased Deployment Procedure

### Phase 0: Establish the V1 Baseline

- Identify the actual Redis/JDBC serializer.
- Capture a V1 fixture generated by the exact artifact running in the test environment.
- Document session attributes, principal types, `SecurityContext`, and TTL.
- Determine active session counts and maximum lifetime per policy.
- Create tests verifying V1 writer / V1 reader.

### Phase 1: Release the Compatible Reader

- Deploy V2 code capable of reading both V1 and V2.
- Keep the writer on V1.
- Run N and N+1 side by side against the same test store.
- Confirm both V1 and V2 readers can read V1 data.
- Do not let any node write V2 yet.

### Phase 2: Drain Old Readers

- Drain and confirm all V1-only reader instances have stopped.
- Check for workers, jobs, or operational tools still accessing the session store with the old serializer.
- Ensure the rollback target is also a dual-reader build.
- Record the cutover timestamp and writer state.

### Phase 3: Switch the Writer to V2

- Enable `writeV2` via a uniform configuration/feature flag.
- Verify all nodes write the same format.
- Monitor deserialization failures, session misses, authentication failures, and login rates.
- Test logout, expiration, and the principal index.

### Phase 4: Handle Remaining V1 Data

- Convert legacy attributes via the compatible reader and rewrite as V2, or wait for them to expire under a bounded policy.
- Watch for long-lived active sessions that retain untouched V1 attributes not yet re-serialized.
- Only remove the V1 reader once evidence proves no V1 payloads remain.

### Phase 5: Contract

- Remove the legacy serializer and class shims once no V1 data remains.
- Keep V2 fixture tests and negative tests rejecting V1 if V1 is no longer supported.
- Update runbooks and format documentation.

## 9. Why Waiting One Inactivity Timeout May Not Be Enough

Session inactivity timeouts are refreshed as users stay active. A frequently used session can live far longer than a single timeout window measured from cutover day. Furthermore, repositories may store attributes individually; an untouched attribute might not be re-serialized into the new format even when session metadata updates.

Therefore, before removing the V1 reader, obtain one of the following proofs:

- Every remaining V1 attribute has been migrated via a controlled process.
- An absolute session lifetime exists, and that lifetime plus a cleanup margin has elapsed.
- All V1 sessions have been invalidated under an approved plan.
- A reliable inventory proves no V1 payloads remain in the namespace.

Never assume all attributes changed format merely because a Redis key TTL was extended or JDBC `EXPIRY_TIME` updated.

## 10. Testing Two Independent Application Versions

Tests must run two independent applications or processes sharing a single Redis/JDBC test store. Two Spring contexts in the same JVM can help, yet do not always reflect real classpath, dependency, and serializer differences between two artifacts.

Test model:

```mermaid
flowchart TD
    T[Test harness] --> A[App N: legacy serializer]
    T --> B[App N+1: dual reader / JSON]
    A --> R[(Shared Redis or JDBC)]
    B --> R
    T -->|Create session + cookie| A
    T -->|Reuse cookie| B
    T -->|Read/write cross-version| A
```

The test harness must target ports A and B independently, capture cookies from responses, and send the same cookies to the other node. Both apps must share the same namespace/schema, cookie name, and session repository. Each app should return an `INSTANCE_ID` from a test-only endpoint to prove requests actually reached the intended node.

Do not verify merely that both applications start up. The critical test is that bytes written by one version's serializer are accurately read by the other version's serializer with identical semantics.

## 11. Compatibility Test Matrix

| Writer | Reader | Result to Verify |
|---|---|---|
| N/V1 | N/V1 | Legacy baseline works |
| N/V1 | N+1/dual-reader | N+1 reads legacy payloads |
| N+1/dual-reader writing V1 | N/V1 | N still reads during transition |
| N+1 writing V2 | N+1/dual-reader | V2 round-trip succeeds |
| N+1 writing V2 | N/V1 | Fails predictably; never route traffic to N/V1 after cutover |
| N+1 writing V2 | rollback bridge | Bridge reads both V2 and V1 |
| V1 principal | V2 principal | Accurate mapping of subject, tenant, and authorities |
| V1 SecurityContext | V2 SecurityContext | Authentication restores with exact semantics |

Test both read and write directions in every phase required by the rollout. If the architecture only supports V1 writer and V2 reader prior to cutover, do not assume V1 can read V2; instead, guarantee V1 is drained before enabling the V2 writer.

## 12. Concrete Test Scenarios

1. **V1 writes, V2 reads:** log in via N, keep cookie, call a protected endpoint via N+1; verify principal and authorities.
2. **V2 dual-reader writes V1:** update an attribute via N+1 while write mode is still V1; call N and verify readability.
3. **V2 writes V2:** once only compatible readers remain, enable the V2 writer; verify N+1 reads the new payload back.
4. **Principal conversion:** check subject, tenant, authorities, null/default fields, and schema version.
5. **SecurityContext:** check authenticated state, authentication name, authority list, and required authentication details.
6. **Session ID:** confirm cookie/session ID is not altered outside session fixation policy.
7. **Logout:** log out via one version, send the old cookie to the other version, and confirm the session is no longer valid.
8. **Expiration:** logically expired sessions must be rejected even if physical cleanup has not finished.
9. **Unknown format:** payloads lacking a valid marker must trigger a classified serialization error rather than a session miss.
10. **Corrupt payload:** truncated/corrupted bytes must be rejected and observed via metrics.
11. **Rolling dependencies:** run artifacts N and N+1 with their exact separate dependencies and classpaths.
12. **Rollback:** verify the rollback bridge reads existing formats before permitting rollback.

## 13. Fixtures Generated by the Legacy Artifact

V1 fixtures must be created by the actual legacy serializer and artifact. A test can run a small tool using artifact N to serialize a test principal/`SecurityContext` and save the bytes in `src/test/resources/legacy-session/` of the test project.

Never generate a “legacy fixture” with the new serializer and rename the file. Never use real production sessions, real cookies, or real user data as fixtures. Fixture data must be synthetic, small, and free of real credentials or tokens.

Fixtures should include:

- A minimal V1 principal.
- A `SecurityContext` with `Authentication` and authorities.
- A simple business attribute.
- A payload missing an optional field if testing defaults.
- A malformed payload to verify rejection.

When fixtures change, record the serializer version and artifact version that generated them. New tests must continue reading legacy fixtures until V1 reader retirement is complete.

## 14. Testing with Testcontainers Redis

A shared Redis container across both applications tests the real repository:

```java
@Testcontainers
class CrossVersionSessionIT {

    @Container
    static final GenericContainer<?> REDIS =
            new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(6379);

    // Launch app N and N+1 via test harness or separate processes.
    // Both receive the same host, mapped port, and namespace.
}
```

This is a skeleton; launching two artifacts can use a process builder, test application launcher, or dedicated integration environment. Redis property names must match the Spring Boot version in use. When testing events/expiration, configure notifications per repository requirements and verify the matching test topology.

Do not spin up two separate Redis containers for a session-sharing test: the two applications would not share a store. Conversely, if testing namespace isolation, you can share one container with different namespaces and verify sessions are not shared.

## 15. Testing JDBC Across Two Application Versions

With JDBC, share a single database container between N and N+1:

- Both use the same schema and Spring Session tables.
- The schema is created once via version-matched migrations/scripts.
- Both versions share the table names and conversion contract during the compatibility window.
- Verify the attributes column can hold the new payload.
- Verify transactions commit before the other node reads.
- Check that repository queries/updates are not broken across an entire session by one legacy-formatted record.

If the serializer change alters payload size, inspect column types and database limits. When migrating data in batches, updating session rows and attributes must remain consistent while preserving expiry and related indexes.

Never update BLOBs directly in Spring Session tables via handwritten SQL without full control over internal schemas and metadata relationships. Prefer repository/converter paths or tested migration tools. Never test experimental migrations on production databases.

## 16. Testing Spring Security Jackson Modules

If V2 uses Jackson, confirm Spring Security modules are registered on the exact `ObjectMapper` used by the serializer. Another mapper configured for MVC does not mean Spring Session's mapper is configured.

Tests must:

- Serialize and deserialize `SecurityContext`.
- Verify concrete `Authentication` implementations.
- Verify principal classes and fields.
- Verify `GrantedAuthority` and authority ordering/semantics where meaningful.
- Verify required details types.
- Verify Java Time/Kotlin/custom modules if used in the object graph.
- Reject type IDs outside the allowlist.
- Confirm all instances share identical module configuration and dependency versions.

Never enable broad polymorphic default typing for all packages just to make tests pass. The session store must be protected with ACLs/TLS, yet the serializer still needs strict type and input validation.

## 17. SaveMode, FlushMode, and When Data Is Converted

Spring Session saves attributes according to `SaveMode` and `FlushMode`. When migrating serializers, understand which attributes actually get re-serialized.

If the V2 writer only serializes re-set attributes, untouched older attributes can remain in V1. Consequently, simply loading a session and saving metadata does not prove all attributes migrated.

Handling options:

- Convert on read and re-mark modified attributes via the session API.
- Run bounded batch migrations for remaining V1 attributes.
- Keep the dual-reader until legacy sessions/attributes expire under proven policy.
- Invalidate legacy sessions if safe migration is impractical.

Never mutate an object in place and assume the repository detects the change. To force re-writing an attribute, use `setAttribute` per repository semantics and inspect stored bytes afterward.

## 18. Handling Concurrent Migration and User Requests

A migration job and a live request can update the same session concurrently. A broken sequence:

1. Migration reads V1 snapshot.
2. User request updates `locale` and saves the new session.
3. Migration writes back the converted stale snapshot.
4. The user's `locale` change is lost.

To prevent overwrites:

- Use optimistic versioning or compare-and-set if supported by the repository/schema.
- Scope migrations by session ID and verify version/last-access before saving.
- Perform controlled lazy conversion inside requests without writing stale snapshots.
- Use a maintenance window or pause writes if conflict detection is unavailable.
- Test the read–write–migrate interleaving across two instances.

Never assume serializer migration is atomic simply because `save(session)` succeeded. Define the policy for sessions modified after the job read them.

## 19. When to Use a New Namespace and Require Re-Login

If old and new formats cannot cross-read safely, move to a new namespace:

```text
V1 namespace: portal:session:v1
V2 namespace: portal:session:v2
```

After cutover, the new application reads only V2; cookies may keep the same name, yet old session IDs are not found in the new namespace. Users are prompted to re-login and receive V2 sessions. Clearly define when to clean up the old namespace, avoid deleting another app's data, and communicate the end of old sessions.

This is the right choice when a serializer change coincides with security model or principal semantic changes that prevent verifying old payloads safely. Never preserve sessions just to avoid re-logins if doing so forces trusting unverifiable data.

## 20. Rollback After Switching the Writer

Before cutover, rolling back to N is safe while all nodes still write V1. Once the V2 writer is active, rolling back to an N-only reader can render V2 sessions unreadable.

The rollback plan must specify:

- Whether the rollback release includes a V1/V2 dual-reader.
- Whether the writer can revert to V1 and whether V2-only fields remain intact.
- Whether the V2 reader must stay in a bridge release.
- Whether changing namespaces and requiring re-login is viable during an emergency rollback.
- How V2 sessions written during cutover are handled.

Never roll back binaries while ignoring persisted data. Application artifacts and session formats must be versioned together in release plans.

## 21. Metrics and Logs for Serializer Transitions

Monitor at minimum:

| Metric | Purpose |
|---|---|
| Deserialize count by V1/V2 format | Track how many legacy payloads remain |
| Serialize count by format | Confirm writers switched at the intended time |
| Deserialize failures by class/type/version | Detect incompatibilities |
| Session load/save latency p95/p99 | Monitor performance impact |
| Session misses and authentication failures | Spot errors mistakenly falling back to anonymous |
| Login rate and logout rate | Detect unexpected spikes in forced re-logins |
| Session migration backlog | Track migration progress |
| Expired/cleanup counts | Verify legacy data lifecycle |

Logs should include only application version, serializer version, format marker, operation, exception class, and correlation ID. Never log session IDs, cookies, serialized bytes, principal payloads, passwords, or tokens.

Alert if node N+1 sees rising deserialization failures, if legacy nodes receive V2 payloads, or if login rates spike unexpectedly after cutover. Format markers can be sampled to verify inventory while avoiding exposing session data.

## 22. Error Testing and Data Safety

Beyond the happy path, test:

- Payloads missing an identifying header.
- Unsupported header versions.
- Truncated or syntactically invalid JSON.
- Type IDs outside the allowlist.
- Disallowed Java serialization stream classes.
- Principals missing mandatory subject or tenant fields.
- Invalid or revoked authorities.
- Redis/JDBC timeouts during deserialization or saving.
- Migration jobs interrupted mid-batch and restarted.
- Session expiration or logout occurring mid-migration.

The outcome must be a classified error, never silently constructing an empty `Authentication` and treating the request like a routine login failure. If `SecurityContext` cannot be verified, protected endpoints must fail closed.

## 23. Transition Strategy Decision Table

| Condition | Strategy |
|---|---|
| Legacy format can be identified and deserialized safely | Dual-read, single-write |
| Rolling deployment with old-only nodes still active | Keep writer on V1 until all old-only readers drain |
| Rollback needed after enabling V2 | Prepare a bridge release reading V1/V2 |
| V1 attributes persist for a long time | Batch/lazy migration or keep dual-reader longer |
| Principal/authorities cannot be safely converted | New namespace and re-authentication |
| Legacy serializer is unhardened native Java serialization | Minimize support window; controlled migration/invalidation |
| Redis/JDBC schema also changes | Separate schema and serializer migrations into independently tested steps |

## 24. Practice Completion Checklist

| Item | Acceptance Criterion |
|---|---|
| Baseline | Fixture generated by artifact N exists |
| Format contract | Version marker and allowed format list defined |
| Reader | New release reads both V1 and V2 payloads |
| Writer phase | No V2 writes while V1-only nodes remain |
| Principal | Subject, tenant, and authorities preserve exact semantics |
| SecurityContext | Round-trip preserves `Authentication` and authorities |
| Redis/JDBC | Serializer/converter matches repository and identical across nodes |
| Two-app test | Two independent artifacts share store and cookie |
| Negative tests | Unknown/corrupt payloads rejected explicitly |
| Migration | Does not overwrite newer request updates |
| Rollback | Bridge or namespace/re-auth strategy ready |
| Cleanup | V1 reader removed only when zero V1 payloads remain |
| Observability | Format usage and errors measured without logging sensitive data |

## 25. End-to-End Execution Procedure

1. Identify the actual V1 serializer, repository backend, and types stored in sessions.
2. Create V1 fixtures using the exact legacy artifact in a test environment.
3. Design the V2 format with a marker/version and new serializer.
4. Build a V1/V2-compatible reader while keeping the writer on V1.
5. Test V1 writes / V2 reads and V2 writing V1 while the writer remains on V1.
6. Launch two independent artifacts pointing to the same Redis/JDBC and namespace; share cookies to test cross-version reading and writing.
7. Test `SecurityContext`, principals, authorities, logout, expiration, and payload errors.
8. Drain all V1-only reader instances and verify the rollback bridge is ready.
9. Enable the V2 writer uniformly; monitor format metrics and deserialization failures.
10. Migrate or wait out remaining V1 attributes; never rely solely on inactivity timeouts if sessions can continually refresh.
11. Remove the V1 reader only once inventory proves no legacy payloads remain.
12. Update runbooks, rollback plans, and regression fixtures for future releases.

## 26. Official Documentation for Reference

Bean names, serializer APIs, and Jackson modules vary across Spring Session, Spring Security, and Spring Data Redis versions. Always cross-check documentation matching your running dependencies:

- [Spring Session — Redis configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Security — Jackson support](https://docs.spring.io/spring-security/reference/features/integrations/jackson.html)
- [Spring Security — SecurityContext persistence](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Data Redis — Serialization](https://docs.spring.io/spring-data/redis/reference/redis/template.html)

Changing the serializer between two application versions alters the data format of existing sessions. Build a compatible reader first, keep the old writer while old instances remain, and switch the writer only after draining all incompatible readers. Test using two independent artifacts on the same Redis/JDBC store, cookie, and namespace; verify principals, `SecurityContext`, authorities, logout, expiration, payload errors, and rollback. Only retire the old serializer once you have proven no legacy-formatted attributes remain or have intentionally terminated those sessions.
