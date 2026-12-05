# Verifying Serializer Compatibility Between Two Application Versions

During a rolling deployment, Spring Session instances running the old version and the new version may read from and write to the same session store concurrently for a period of time. If the two versions serialize or deserialize session attributes in incompatible formats, a request hitting a new node may succeed while the next request routed back to an old node fails. Users may get logged out, requests may return `5xx`, or an attribute may be lost during deserialization.

Serializer compatibility testing must verify both directions: whether payloads written by the old version are read accurately by the new version, and whether payloads written by the new version are read accurately by the old version. In rolling deployments, the second direction is often overlooked because old nodes continue receiving traffic after new nodes begin writing data. This lesson builds a testing strategy for Redis- or JDBC-backed sessions, from DTO contracts to side-by-side two-version testing and safe upgrade procedures.

## 1. Why Is the Serializer Part of the Session Contract?

Spring Session persists session metadata and attributes in a repository. The repository manages saving and restoring sessions, while the serializer/converter determines how attribute objects are represented as bytes or backend storage values.

A session may hold:

- UI preferences and user settings.
- Shopping cart references or multi-step workflow state.
- Principal and `SecurityContext` managed by Spring Security.
- Attributes added by application code or libraries.

When node A writes a session, node B must understand the format and object types A stored. Sharing a Redis namespace or JDBC tables only guarantees both nodes see the same data; it does not guarantee they can deserialize the same data.

Components that must stay compatible:

1. Repository implementation and key/table layout.
2. Configured serializer or `ConversionService`.
3. Class names, packages, fields, type metadata, and DTO contracts.
4. Library/framework versions for objects stored inside sessions.
5. Default rules for new fields, missing fields, new enums, and `null`.
6. Handling policies for legacy payloads, corrupted payloads, and expired sessions.

Never change the serializer or DTO structure independently on one node while other nodes still read the same session store, unless bidirectional compatibility has been verified.

## 2. Distinguishing the Repository from the Serializer

The repository manages session lifecycle: create, find, save, delete, and expiration. The serializer manages how attributes are encoded/decoded. These two concepts are related yet distinct layers.

| Component | Responsibility | Example breaking change |
| --- | --- | --- |
| Session ID resolver | Reading/writing session ID via cookie or header | Different cookie name/path stops clients from sending the ID |
| Session repository | Persisting and restoring metadata/attributes | Two nodes use different namespaces or tables |
| Serializer/converter | Converting attributes to bytes and back | Different Java serialization UID or JSON type metadata |
| DTO contract | Defining application data stored in sessions | Renaming fields, packages, enums, or field types |
| Framework security types | Persisting `Authentication`/`SecurityContext` | Two versions of a class fail to deserialize compatibly |

When a test fails, isolate which layer broke. Never blame the serializer for every session-restoration failure: missing cookies, mismatched namespaces, or expired records can also prevent the new node from finding the session.

## 3. Native Java Serialization and Compatibility Constraints

Some Spring Session Redis configurations use Java serialization by default for session attributes. Check the actual serializer used by your Spring Session/Spring Boot version, since configuration may have been customized. With Java serialization, classes generally need to implement `Serializable` and declare a stable `serialVersionUID`.

Example DTO:

~~~java
package com.example.session.contract;

import java.io.Serializable;

public final class PreferencesV1 implements Serializable {

    private static final long serialVersionUID = 1L;

    private final String theme;
    private final String locale;

    public PreferencesV1(String theme, String locale) {
        this.theme = theme;
        this.locale = locale;
    }

    public String getTheme() {
        return theme;
    }

    public String getLocale() {
        return locale;
    }
}
~~~

When deserializing a Java payload, the JVM must locate the corresponding class and verify serialization metadata. Common failures:

- `ClassNotFoundException`: the reading node lacks a class referenced by the payload.
- `InvalidClassException`: incompatible `serialVersionUID`.
- `ClassCastException`: code expects a different type than the restored object's type.
- Errors in `readObject`/`readResolve` or incompatible nested classes in the object graph.

Adding a field can often remain compatible under Java serialization rules if the UID stays unchanged and the new field's default value is acceptable. However, changing field types, altering class hierarchies, changing the UID, or altering semantics can render old payloads unreadable or produce incomplete objects. Renaming packages/classes generally breaks readers because the class cannot be found.

Never rely on the compiler generating `serialVersionUID` automatically. Structural class changes can alter the generated UID. If forced to use Java serialization, declare the UID explicitly, keep classes compatible for as long as old sessions remain alive, and test payloads written by old artifacts.

## 4. JSON Serialization Also Needs Versioning

JSON is easier to inspect than binary serialization, but it is not automatically backward-compatible. Changes that can break older readers:

- Renaming properties or changing data types.
- Converting a field from a scalar to an object or vice versa.
- Adding a required field unknown to older readers.
- Removing an enum constant or renaming an enum.
- Changing date/time formats, timezones, or numeric precision.
- Changing type discriminators or class metadata.
- Changing policies for `null`, missing fields, and defaults.

Example JSON contract:

~~~json
{
  "schemaVersion": 1,
  "theme": "DARK",
  "locale": "vi",
  "compactMode": true
}
~~~

A new field can be added compatibly if older readers ignore unknown fields and newer writers keep supplying existing fields in the old format. Conversely, if a new reader requires a new field absent from old sessions, the new reader must apply a default or migrate on read.

When using Jackson, verify `ObjectMapper`, naming strategies, modules, date/time settings, enum handling, and type metadata match across nodes. Avoid enabling global polymorphic default typing for arbitrary objects; unrestricted type metadata widens the deserialization gadget surface. Prefer explicit DTOs, concrete types, and an allowlist of permitted types.

## 5. Do Not Store Internal Application Objects in Sessions

Session attributes outlive individual deployments. The following objects are tightly coupled to a specific application build:

- ORM entities with proxies/lazy relationships.
- Spring Data projections or Hibernate proxies.
- Requests, responses, servlet objects, streams, or connections.
- Internal framework objects and implementation classes that are not stable APIs.
- Lambdas, anonymous classes, or dynamically generated classes.
- Objects with large graphs, circular references, or non-serializable resources.

Instead, define small DTO contracts in a shared package or module. DTOs should use simple data types, fields with stable meanings, and explicit versioning. Store identifiers rather than whole entities whenever data can be fetched from a service or database.

Example:

~~~java
package com.example.session.contract;

import java.io.Serializable;

public record UserSessionPreferences(
        int schemaVersion,
        String theme,
        String locale,
        boolean compactMode
) implements Serializable {
    private static final long serialVersionUID = 1L;
}
~~~

This record illustrates a compact contract. If the serializer uses Java serialization, verify how records are supported on your target Java runtime. If using JSON, verify constructors/creators and naming policies. Do not assume a DTO is automatically compatible merely because it implements `Serializable`.

## 6. Organizing Session Attributes with Namespaces and Versions

Attribute names are also part of the contract. Avoid generic keys like `user`, `preferences`, or `cart` when multiple modules or applications write to the session.

Example:

~~~java
static final String PREFERENCES_V1 =
        "com.example.portal.preferences.v1";
~~~

Namespaced keys reduce collisions; version suffixes let the application recognize the format. When moving to V2, you can read both V1 and V2 during the transition window:

~~~java
Object value = session.getAttribute(PREFERENCES_V2);
if (value == null) {
    value = session.getAttribute(PREFERENCES_V1);
}
~~~

This is only the key-selection step. You must validate the type, `schemaVersion`, and data after retrieval; never cast an untrusted object directly. If V1 is read successfully, convert it to the current internal model and write V2 according to your chosen migration strategy.

Do not delete the V1 key the moment new nodes deploy. Old nodes may still need to read it, and old sessions can survive until their TTL expires.

## 7. Designing a V1-to-V2 Transition

Suppose V1 stores `theme` and `locale`:

~~~json
{
  "schemaVersion": 1,
  "theme": "DARK",
  "locale": "vi"
}
~~~

V2 adds `compactMode` and `timeZone`:

~~~json
{
  "schemaVersion": 2,
  "theme": "DARK",
  "locale": "vi",
  "compactMode": true,
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

A V2 reader must read V1 and assign intentional defaults to new fields. A V1 reader does not know `compactMode`/`timeZone`; if a V2 writer emits payloads that the V1 serializer cannot ignore, requests routed back to V1 nodes will fail. Thus, merely adding a JSON field is not guaranteed safe if older readers enforce strict schemas or type metadata changes.

A safe rollout strategy keeps writing V1 payloads while old nodes remain running, or deploys V1/V2-compatible readers across all nodes before allowing writers to emit V2. If old readers cannot understand V2, delay writing V2 until zero old nodes receive traffic.

## 8. Mandatory Compatibility Matrix

For two application artifacts, A (old) and B (new), test at least:

| Writer | Reader | Objective | Expected result |
| --- | --- | --- | --- |
| A | A | Old baseline | Reads old payload accurately |
| A | B | Forward compatibility | New node reads existing sessions |
| B | B | New baseline | Reads new payload accurately |
| B | A | Backward compatibility | Old node reads during rolling phase if still receiving traffic |

The A→B and B→A tests matter most while both versions run concurrently. If B→A is unsupported, your deployment strategy must guarantee node A never reads payloads written by B.

Additional cases:

- Payloads missing new fields.
- Payloads containing unknown fields.
- Fields with `null` values.
- New or deprecated enum values.
- Payloads from sessions holding `SecurityContext`.
- Sessions created before the most recent deployment.
- Sessions containing attributes written by another module.
- Corrupted/truncated payloads or invalid type metadata.

## 9. Testing with Two Real Artifacts

Do not create two classes in the same source tree and simulate version names across two test methods. A test classpath can only load one definition per class; when both versions share the same fully qualified class name, the test may fail to reproduce real differences.

Effective testing approaches:

1. Build artifact A from the previous release and artifact B from the new source/version.
2. Start two independent applications, each with its own classpath.
3. Point both to the same test Redis instance and namespace.
4. Create a session via A; hold the cookie/session ID in the test harness.
5. Send a request via B with the same ID and verify attributes.
6. Create or update a session via B.
7. Send a request back through A and verify deserialization.
8. Repeat with JDBC using the same database/schema/tables.

If two applications cannot run simultaneously, generate payload fixtures from artifact A and read them with B, and vice versa. Fixtures must be built from non-sensitive DTOs and stored with test metadata covering version and serializer; never use production sessions or real user cookies as fixtures.

## 10. Testing Through the Spring Session Repository and HTTP Filter

Maintain two layers of tests:

**Repository/serializer contract tests**

- Save a fully populated session.
- Read it back via the other version's serializer/repository.
- Compare types, fields, nulls/defaults, and semantics.
- Verify expired sessions still cannot be restored.
- Verify deserialization errors do not silently turn into session misses.

**HTTP integration tests**

- Start node A and node B.
- Send a session-creation request to A.
- Capture the cookie in test memory without logging it.
- Send a request with that cookie to B.
- Confirm B reads the same attributes and returns the expected result.
- Update attributes on B.
- Read the session back on A per compatibility policy.
- Test logout and session ID rotation.

HTTP tests matter because they verify the resolver, filter, repository, serializer, and response cookies working together. Calling `ObjectMapper` directly does not prove Spring Session is actually using that `ObjectMapper`.

## 11. Testing Redis Serializers

With Spring Session Redis, the default serializer and configuration hooks depend on the version. If the application declares a bean like `springSessionDefaultRedisSerializer`, every node sharing the namespace needs compatible configuration. Do not just compare bean names; verify actual payload reads and writes.

Redis tests should:

1. Use an isolated Redis via Testcontainers or a dedicated test service.
2. Use a dedicated test namespace.
3. Start artifacts A and B with the same Redis endpoint/namespace.
4. Write a session via A, read via B.
5. Write a session via B, read via A.
6. Verify TTLs, invalidation, and auxiliary keys per repository implementation.
7. Confirm serializer configs do not unintentionally diverge between nodes.

Never hardcode Spring Session's internal key layout into business code. If a test inspects payloads or keys for diagnostics, keep that inside integration tests tied to that exact repository version rather than treating it as a public contract.

## 12. Testing JDBC Serializers/Converters

Spring Session JDBC uses the repository's own schema and attribute conversion mechanism. Depending on version and configuration, serialization may go through a `ConversionService` or provided converters. Never assume Redis and JDBC serializers share the same format merely because both store the same DTO.

JDBC tests need to:

- Use a database engine/version close to production.
- Create the schema using matching migrations.
- Start artifacts A and B against the same database/schema/tables.
- Write attributes on A, read on B; then reverse direction.
- Verify column types accommodate payload sizes and encodings.
- Confirm runtime permissions and ensure cleanup does not wipe active test data.

If both Redis and JDBC are supported in your system, run the contract suite against both backends. Never share sessions between a Redis node and a JDBC node without an explicit synchronization/conversion mechanism; two separate backends do not automatically form one shared repository.

## 13. Custom Serializers for Redis

Spring Session Redis allows customizing the serializer via version-supported mechanisms, commonly through a bean named `springSessionDefaultRedisSerializer`. When choosing a JSON serializer, clearly decide:

- Whether type metadata is required and how it is represented.
- Which types are permitted for deserialization.
- Which DTO contracts are stable.
- How unknown properties, missing properties, and unknown enums are handled.
- How compatibility with existing payloads is preserved.

Illustrative bean structure where the serializer factory is implemented by the application with a type allowlist:

~~~java
@Bean
RedisSerializer<Object> springSessionDefaultRedisSerializer() {
    return sessionAttributeSerializer();
}
~~~

Here `sessionAttributeSerializer()` is a project-implemented factory configuring `ObjectMapper`, type allowlists, and DTO contracts. Do not treat this snippet as a complete implementation. Concrete serializer construction depends on your Spring Data Redis/Spring Session version and may need to support `SecurityContext` as well as framework attributes.

Never enable default typing for all classpath classes just to deserialize `Object`. If polymorphic type metadata is used, restrict allowed types with a strict allowlist and write negative tests for disallowed payloads. Better yet, avoid storing arbitrary object types; store concrete DTOs or envelopes with controlled discriminators.

## 14. `SecurityContext` and Spring Security

Application sessions may contain `SecurityContext`, `Authentication`, principals, and custom objects. This area carries high compatibility risk because classes may depend on the Spring Security version, custom `UserDetails`, or authority implementations.

When upgrading application versions, specifically test:

- Whether `Authentication` created by the old version is readable by the new version.
- Whether custom principal classes keep the same package/type contract.
- Whether `GrantedAuthority` and custom attributes serialize compatibly.
- Whether old nodes can read `SecurityContext` written by new nodes.
- Whether session fixation protection rotates IDs properly and clients receive the new ID.
- Whether logout/invalidation on one node takes effect on the other node.

Do not skip `SecurityContext` in tests just because user-preference DTOs are compatible. A session holds multiple attributes; failure to deserialize even one attribute can break restoring the entire session.

When sharing sessions across two applications with different security stacks or trust boundaries, consider SSO with OpenID Connect instead of serializing a shared `SecurityContext`. Each application can then build its own security context from verified tokens.

## 15. Rolling Deployment with Expand/Contract Strategy

A safe strategy usually follows these phases:

**Phase 1 — Expand reader**

Deploy a version that can read both old and new formats while still writing the old format. During this phase, all running nodes understand current payloads.

**Phase 2 — Drain old nodes**

Confirm zero old instances still receive traffic. Also check whether workers, scheduled jobs, consumers, or sidecar services read the session store.

**Phase 3 — Switch writer**

Allow the new version to write the new format. Only support rolling back to the old version if old readers understand new payloads or your rollback plan accepts dropping/not reusing old sessions.

**Phase 4 — Migrate old data**

Migrate on read/write or via a controlled job if needed. You do not have to rewrite every session if TTLs are short and old data expires naturally, provided new readers understand old payloads until end-of-life.

**Phase 5 — Contract reader**

Drop support for the old format only after old sessions have passed their TTL plus a grace buffer, no old writers remain, and zero old payloads remain to be read.

~~~mermaid
flowchart LR
    A[Deploy reader V1+V2, writer V1] --> B[Remove all old nodes]
    B --> C[Enable writer V2]
    C --> D[Wait or migrate V1 sessions]
    D --> E[Remove V1 reader after TTL + grace]
~~~

If old nodes cannot read the new format and new writers cannot be delayed, isolate namespaces/repositories by version or perform a planned session invalidation. Never let two versions write incompatible formats into the same namespace.

## 16. Session Lifetime Dictates Compatibility Window Duration

Sessions can outlive the rolling deployment window. With a 12-hour timeout, V1 payloads may still arrive at new nodes many hours after deployment completes. Without an absolute session lifetime, continuously active users can extend idle lifetimes further.

When planning removal of old-format support, account for:

- Maximum idle timeout.
- Absolute lifetime if enforced by the application.
- Client-side cookie/session retention.
- Redis/JDBC cleanup lag.
- Whether replica lag or backup/restore could reintroduce old payloads.
- Whether continuously active users' sessions can keep refreshing.

Relying solely on deployment completion timestamps to delete V1 reader code is unsafe. Monitor the count of V1 sessions still being read; remove the old reader only after that count stays at zero for longer than the designed TTL plus grace period.

## 17. Handling Deserialization Failures Safely

If a payload cannot be read, never return an empty session and proceed as an unauthenticated user without recording the error. For sessions carrying `SecurityContext`, ignoring errors can corrupt authentication state.

Policy must specify:

- Distinguishing nonexistent/expired records from payload deserialization failures.
- Never silently turning datastore or serializer errors into session misses.
- Never using partial objects or default authentication when deserialization fails.
- Emitting metrics/logs with exception class, application version, and serializer version—without logging payloads or session IDs.
- Considering selectively invalidating the corrupted session or prompting re-login per policy.
- Preserving diagnostic evidence without storing credentials in logs.

Never wipe an entire Redis namespace or session table just because some payloads fail. Identify the affected sessions/attributes and scope before cleaning up.

## 18. Detailed Compatibility Test Matrix

| Data/path | Old version writes | New version reads | New version writes | Old version reads |
| --- | --- | --- | --- | --- |
| Preferences DTO V1 | Baseline payload | Reads and converts | — | — |
| Preferences DTO V2 | — | — | New payload | Reads if backward-compatible |
| Optional new field | Field absent | Correct default | Field present | Safely ignores or reads per contract |
| New enum | Old enum | Deliberate mapping/default | New value | No error while old nodes run |
| Date/time | Old format | Reads instant/zone accurately | New format | Reads accurately while supported |
| `SecurityContext` | Old framework | Restores principal/authorities | New framework | Restorable if rollback is needed |
| Unexpected attribute type | Payload with non-allowlisted type | Safely rejected | — | — |
| Corrupted payload | — | Error classified | — | Error classified |

Beyond the primary payload, test:

- Sessions missing optional attributes.
- Sessions with `null` attributes.
- Sessions holding legacy attributes written several releases ago.
- Sessions expiring mid-rolling deployment.
- Logout while both versions run concurrently.
- Concurrent requests writing attributes across different versions.
- Session ID rotation after authentication.

## 19. Bidirectional Test Fixture Example

You can store JSON fixtures or serialized bytes generated by an older build in test resources. Fixtures must hold only synthetic data and explicit metadata:

~~~text
src/test/resources/session-fixtures/
    app-v1-preferences.json
    app-v1-session.bin
    fixture-manifest.txt
~~~

The manifest should record:

- Artifact/version that produced the fixture.
- Serializer and serializer configuration.
- DTO schema version.
- Attributes included in the fixture.
- Java/Spring/Spring Security versions if they affect serialization.

Tests in the new build read V1 fixtures to verify forward compatibility. The old build is tested against V2 fixtures in a dedicated compatibility pipeline to verify backward compatibility. Never put production session IDs, cookies, real usernames, or production `SecurityContext` data into fixtures.

Fixtures must be generated by real build artifacts—never hand-crafted bytes or guessed JSON. Whenever the serializer changes, generate new fixtures while keeping old ones until support for that version is retired.

## 20. DTO Schema Evolution Tests

A contract test can verify transformation rules:

~~~java
@Test
void v1PayloadMapsToCurrentPreferences() {
    UserPreferences current = compatibilityReader.read(v1Fixture);

    assertThat(current.theme()).isEqualTo("DARK");
    assertThat(current.locale()).isEqualTo("vi");
    assertThat(current.compactMode()).isFalse();
}
~~~

This test illustrates the concept; `compatibilityReader` and `v1Fixture` are test utilities supplied by your project. The test must run through the real serializer used by the Spring Session repository or an identically configured adapter. Using an `ObjectMapper` configured differently from the production bean can pass tests while production still fails.

Add the reverse test:

~~~java
@Test
void v2PayloadCanBeReadByPreviousRelease() {
    byte[] v2Payload = currentSerializer.serialize(v2Preferences);

    PreviousReleaseReader oldReader = previousReleaseReader();
    UserPreferencesV1 oldValue = oldReader.deserialize(v2Payload);

    assertThat(oldValue.theme()).isEqualTo("DARK");
}
~~~

This test typically needs to run the previous release reader in a separate process/artifact because two versions of a class with the same name cannot safely coexist in one standard classloader. Use separate processes/containers or a pipeline running two independent builds.

## 21. Testing Two Nodes Sharing a Redis Namespace

An integration scenario:

1. Start an isolated Redis test instance.
2. Start app V1 on its own port with a fixed test namespace.
3. Start app V2 on a different port with the same namespace and serializer contract.
4. Call the session-creation endpoint via V1; store the cookie in test memory.
5. Send the cookie to V2; confirm V1 attributes are read.
6. Update attributes via V2.
7. Send the cookie to V1; confirm V1 reads the V2 payload if rolling policy requires it.
8. Call logout on V2; confirm V1 cannot restore the old session.
9. Collect serializer failure metrics from both nodes.

Do not enable sticky routing in this test if the goal is proving two nodes share the repository. Target each port directly or configure the test load balancer to route requests deterministically.

## 22. Testing Two Versions with JDBC

Repeat the scenario above against a test database using the production engine. Both artifacts must share the same schema/tables and migration state. Check:

- Old attribute payloads are read by the new version.
- New payloads are read by the old version while old nodes remain.
- Schema migrations remain compatible during the rolling phase.
- Runtime database accounts for both versions have required permissions.
- No column type change truncates or breaks older payloads.
- Transaction/update semantics do not cause lost updates when both nodes write concurrently.

Never use H2 as the sole proof of PostgreSQL/MySQL/SQL Server compatibility. Differences in SQL dialect, BLOB types, transaction isolation, and locking can hide bugs.

## 23. Changing the Serializer Is a Data Migration

Switching from Java serialization to JSON, or changing `ObjectMapper`/type metadata, leaves existing data in the repository. Deploying the new serializer can prevent new nodes from reading old sessions even if DTO code did not change.

Procedure:

1. Identify the active serializer from beans/config/runtime—never guess from dependencies.
2. Generate fixtures with the old serializer.
3. Try reading old fixtures with the new serializer.
4. If unreadable, build a dual-reader or migration.
5. Enable the new writer only after every active reader understands the new format.
6. Retain the old reader for at least maximum session lifetime plus grace buffer.
7. Remove the old serializer in a separate release once zero old payloads remain.

Avoid changing the serializer, DTO schema, and repository layout all at once if avoidable. Breaking changes into steps helps isolate root causes if a rollout fails.

## 24. Observability for Serializer Compatibility

Track:

- Serialization/deserialization success and failure counts.
- Exception classes such as `InvalidClassException`, `ClassNotFoundException`, `JsonMappingException`, or converter errors.
- DTO schema version (never use session IDs as labels).
- Application version/node ID and serializer version.
- Count of V1 sessions still being read post-deployment.
- Rate of requests falling back from V2 to V1.
- Rate of sessions forced to re-login due to corrupted payloads.

Never write session IDs, cookies, raw serialized bytes, access tokens, or `SecurityContext` into logs. When tracing is needed, use request correlation IDs and non-sensitive payload version identifiers.

Alerts should distinguish spikes in compatibility errors from normal session misses. Session misses can result from expired/stale cookies; deserialization failures indicate readers cannot understand payloads or data is corrupted.

## 25. Pre-Rolling-Deployment Checklist

- [ ] Identified the actual serializer for Redis/JDBC and per-node configuration.
- [ ] Session attributes use small, stable DTO contracts without arbitrary entities/proxies/framework internals.
- [ ] Version/`schemaVersion` and namespaced keys exist for attributes needing evolution.
- [ ] Fixtures generated by the previous artifact exist.
- [ ] A→B and B→A tests ran against real artifacts.
- [ ] Tested `SecurityContext`/custom principals if sessions include Spring Security.
- [ ] Tested unknown fields, missing fields, nulls, new enums, and type metadata.
- [ ] Nodes use identical repository namespaces/schemas and serializer-compatible configs.
- [ ] New readers support old payloads before new writers emit new payloads.
- [ ] No old nodes remain before enabling incompatible writers.
- [ ] Plan exists to keep old readers through TTL + grace or perform controlled migration/invalidation.
- [ ] Metrics/alerts exist for deserialization failures and session versions.
- [ ] Session credentials and sensitive payloads are never logged.

## 26. Conclusion

Serializer compatibility between two application versions is essential for Spring Session stability during rolling deployments. Sharing a repository is not enough: both versions must understand the same attribute formats, class/type metadata, DTO contracts, and framework objects stored in sessions. The decisive checks are confirming payloads written by the old version are readable by the new version and payloads written by the new version remain readable by the old version while both serve traffic.

Design versioned DTOs, keep readers compatible before switching writers, test two real artifacts against a Redis/JDBC test backend, and retire legacy formats only after old sessions finish their lifecycle. If bidirectional compatibility cannot be maintained, split namespaces/repositories by version or intentionally force re-authentication under a clear plan. Every deserialization error must be observed and handled explicitly—never silently turned into a session miss or used as a reason to wipe the entire session store.
