# Format Migration Strategies and Handling Unreadable Sessions

Spring Session sessions typically outlive a single request and can be read by multiple application versions during rolling updates. Consequently, changing Java classes, DTO structures, serializers, or JSON formats can prevent a new instance from reading sessions written by an old version, or prevent an old instance from reading newly written sessions.

When deserialization fails, requests can break even while Redis/JDBC remains reachable and session data is still present in the store. This is a data compatibility problem, distinct from session expiration or Redis disconnection. A sound strategy defines an evolvable format, rolls out changes in phases, tests data across versions, and handles corrupted or incompatible sessions safely.

In `SPRING_SESSION`, sessions reside in a shared store such as Redis or JDBC so independent Spring instances can share state. The session format is therefore part of the protocol among concurrently running application versions. Never treat changing a serializer as a simple internal change confined to one instance.

## 1. Why Can Session Formats Break?

A session can contain many kinds of objects: strings, numbers, collections, application DTOs, authentication details, or workflow state. When the repository saves a session, these values are converted into bytes or a storage representation via a serializer/converter. When the next request reads the session, the active application version must decode and reconstruct the right data types.

Changes that commonly break compatibility:

- Renaming a class or package of a DTO stored in sessions.
- Deleting an old class while legacy sessions remain alive.
- Modifying `serialVersionUID` or Java serialization class layout incompatibly.
- Renaming JSON fields, changing data types, or altering enum representations.
- Enabling/disabling type metadata or changing polymorphic deserialization strategies.
- Switching from Java serialization to JSON, CBOR, or a custom serializer.
- Changing the serializer on one instance while other instances still use the old format.
- Storing an attribute whose object graph contains classes from an upgraded or removed dependency.

For example: version A saves `com.example.checkout.CartDraft` using Java serialization. Version B moves the class to `com.example.order.CartDraftV2` and deletes the old class. A session created before deploying B fails to deserialize on B because the old stream references the old class name. Changing `serialVersionUID` does not fix a vanished class name.

## 2. Identify the Actual Serializer Before Changing Formats

Before making changes, determine exactly how the repository stores data. Never assume every Spring Session application uses the same serializer or extension point.

| Store | What to Verify |
|---|---|
| Redis | Which `RedisSerializer` handles session attributes, which keys/values are serialized, whether type metadata is included, and whether the repository picks up a custom serializer bean |
| JDBC | How the repository converts session attributes into schema data, storage column types, configured converters/serializers, and legacy data readability |
| Custom repository | Byte format, version markers, encoding, schema, and backward/forward compatibility |

With Spring Session Redis, configuration can typically provide a `RedisSerializer<Object>` bean named `springSessionDefaultRedisSerializer` to customize session attribute serialization. Illustrative example using a JSON serializer:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;

@Configuration
public class SessionSerializationConfiguration {

    @Bean(name = "springSessionDefaultRedisSerializer")
    public RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        return new GenericJackson2JsonRedisSerializer();
    }
}
```

This is a configuration example for Spring Session Redis; confirm APIs and configuration details for your exact Spring Data Redis/Spring Session version. `GenericJackson2JsonRedisSerializer` can store type information to reconstruct polymorphic objects. Never enable broad polymorphic type handling for untrusted data; restrict allowed types and prefer concrete DTOs. Swapping this serializer bean while old sessions remain active can render legacy data unreadable.

A serializer bean for Redis does not automatically configure Spring Session JDBC serialization. For JDBC or other repositories, use the extension points provided by that implementation and inspect the actual storage schema.

## 3. Choose an Evolvable Data Format

A sound session format should be stable, compact, and easy to transform. Store dedicated session DTOs rather than directly persisting entities, proxies, or large object graphs from third-party libraries.

Example DTO with clear structure:

```java
import java.io.Serializable;
import java.util.List;

public final class CartSessionData implements Serializable {

    private static final long serialVersionUID = 1L;

    private int schemaVersion;
    private String cartId;
    private List<String> itemIds;

    public CartSessionData() {
    }

    public CartSessionData(
            int schemaVersion,
            String cartId,
            List<String> itemIds) {
        this.schemaVersion = schemaVersion;
        this.cartId = cartId;
        this.itemIds = itemIds;
    }

    public int getSchemaVersion() { return schemaVersion; }
    public String getCartId() { return cartId; }
    public List<String> getItemIds() { return itemIds; }
}
```

This DTO stores only the cart ID and list of item IDs without embedding full entities. The `schemaVersion` field lets code recognize payload layout after the serializer reconstructs the object. It does not by itself resolve deserialization failures occurring before code can inspect the version field.

Design principles:

- Keep session attributes small; prefer IDs or data reconstructible from primary sources.
- Use stable, namespaced session attribute names such as `app.checkout.cart`.
- Keep class/package names stable when using Java serialization or class-name-based type metadata.
- With JSON, explicitly define fields, types, default values, and unknown-field policies.
- When adding fields, prefer optional fields with sensible defaults.
- When changing field types or semantics, introduce a new schema version with explicit conversion.
- Avoid enums susceptible to renaming if stored directly; consider stable string codes and a parser with fallback.
- Never store objects tied to classloaders, transactions, persistence contexts, sockets, threads, or open resources.

## 4. Java Serialization and Class Compatibility

Java serialization can be convenient for storing Java objects directly, yet the stream format couples tightly to class names, class layouts, and serialization metadata. `serialVersionUID` verifies class version compatibility.

```java
public final class UserSessionContext implements Serializable {

    private static final long serialVersionUID = 1L;

    private String userId;
    private String tenantId;

    // Constructor, getters, and required methods.
}
```

Keeping `serialVersionUID` stable allows certain field changes to remain compatible under Java serialization rules, though it is no guarantee that all changes are safe. Removing fields drops data; adding fields initializes defaults when reading legacy streams; changing field types or class hierarchies can fail; renaming classes/packages triggers `ClassNotFoundException` or compatibility errors.

If using Java serialization:

1. Declare explicit `serialVersionUID` values on long-lived session DTOs.
2. Avoid renaming or moving classes while old sessions remain active unless a compatibility strategy is in place.
3. Test deserializing fixtures recorded from each supported application version.
4. Never serialize Hibernate entities/proxies or object graphs coupled to classloaders and fast-changing libraries.
5. Plan for expiring or migrating old sessions before removing legacy classes.

Java serialization is unsuitable for data shared across multiple languages or heterogeneous systems. If you need a schema independent of Java classes, consider JSON or an explicit schema format while still designing type mapping and input validation.

## 5. JSON Serialization and Schema Evolution

JSON is easy to inspect and less coupled to Java class names when payloads represent pure data structures. However, JSON does not automatically guarantee compatibility. Changing fields, types, enums, or type metadata can still prevent the new version from reading legacy payloads.

Example versioned payload:

```json
{
  "schemaVersion": 2,
  "cartId": "cart-742",
  "itemIds": ["sku-10", "sku-22"],
  "currency": "VND"
}
```

Reader code can convert older versions to the current structure:

```java
public CartSessionData migrateCartPayload(JsonNode payload) {
    int version = payload.path("schemaVersion").asInt(1);

    return switch (version) {
        case 1 -> new CartSessionData(
                2,
                payload.path("cartId").asText(),
                readItemIds(payload.path("items"))
        );
        case 2 -> new CartSessionData(
                2,
                payload.path("cartId").asText(),
                readItemIds(payload.path("itemIds"))
        );
        default -> throw new UnsupportedSessionSchemaException(version);
    };
}
```

This snippet illustrates conversion logic after JSON parses into a `JsonNode`; helpers and exceptions must be defined in the application. As schemas evolve, define behavior for missing fields, extra fields, invalid types, and future versions.

JSON compatibility guidelines:

- Adding optional fields is usually easier to keep compatible than renaming or changing types of existing fields.
- Read legacy fields during transition; remove legacy fields only after all writers stop emitting them and old sessions expire or migrate.
- Do not rely on "ignore unknown properties" as the sole compatibility strategy; unknown fields may carry data needed by another version.
- Use stable enum codes rather than relying on Java enum constant names if names might change.
- If the serializer embeds class names/type metadata, class renames can still break data despite using JSON.
- Control type metadata and polymorphic deserialization; permit only the types the application actually needs.

## 6. Adding Version Markers and Migrating Attributes

A practical technique is wrapping each complex attribute in a versioned structure. This is especially helpful when transforming data per attribute rather than replacing the entire session format at once.

Example logical envelope:

```java
public record VersionedCartPayload(
        int schemaVersion,
        JsonNode payload) {
}
```

When reading `app.checkout.cart`, the service inspects `schemaVersion`, transforms the payload to the current DTO, and optionally writes back the new version:

```java
CartSessionData cart = cartSessionConverter.read(rawValue);

if (cart.needsUpgrade()) {
    session.setAttribute("app.checkout.cart", cart.toCurrentFormat());
}
```

This is a design pattern; `rawValue` and converter behavior depend on the serializer in use. Not every serializer passes raw JSON to application code; deserialization errors sometimes occur as soon as the repository loads the session. An inner version marker is therefore useful only when the outer serialization format remains readable.

When upgrading an attribute, you can follow a lazy migration workflow:

1. Read the old value with a compatible reader.
2. Convert to the current DTO.
3. Validate converted data.
4. Rewrite the attribute in the new format via `setAttribute`.
5. Ensure `SaveMode` and `FlushMode` persist the change.
6. Monitor counts of sessions/attributes remaining on the old format to know when the old reader can be retired.

Lazy migration spreads conversion load across real traffic, though unvisited sessions may never convert. Set a cutoff for retiring old-format support based on session timeouts and operational requirements.

## 7. Rolling Deployment Strategy: Safe Dual Reading

During multi-instance deployments, old and new versions access Redis/JDBC concurrently. A frequent mistake is letting the new version immediately write the new format upon startup while old instances can still serve requests and read those sessions.

A safe strategy usually follows **expand – migrate – contract**:

### Phase 1: Expand Reading Capability

Release an intermediate version that reads both old and new formats while still writing the old format. In this phase, all old and new instances can read data produced by active writers.

### Phase 2: Drain Old Instances

Wait for the rolling deployment to finish and verify no old instances remain handling requests or background tasks that read sessions. Check workers, schedulers, and admin tasks sharing the repository.

### Phase 3: Switch Writers to the New Format

Once every reader supports the new format, enable the new writer. During this phase, compatible readers continue handling unmigrated legacy sessions.

### Phase 4: Migrate or Wait for Legacy Expiration

Convert legacy sessions on access, or run a controlled migration task. When sessions have short lifetimes and re-login is acceptable, legacy sessions can simply expire by policy.

### Phase 5: Contract Reading Capability

Once metrics confirm legacy format payloads are gone, remove old readers and compatibility classes in a subsequent release.

```mermaid
flowchart LR
    A[Transitional release: reads old + new, writes old] --> B[Drain old instances]
    B --> C[Switch writer to new format]
    C --> D[Migrate old sessions or wait for TTL]
    D --> E[Later release: remove old reader]
```

Never enable writing the new format before every active instance can read it. If deploying a compatible reader is not possible, the safest choice may be controlled session expiration requiring users to re-authenticate after cutover.

## 8. Dual-Read, Single-Write, and Fallback Boundaries

A compatible serializer can try reading the new format first, then fall back to the old format when a format marker is recognized. However, fallbacks must have strict boundaries:

- Fall back only on known format errors—never on Redis timeouts, authentication failures, or network errors.
- Distinguish valid legacy data from corrupted or tampered payloads.
- Never loop endlessly trying multiple serializers on the same payload.
- Log format types and conversion outcomes without logging sensitive payloads.
- Upon reading the old format successfully, convert to current objects and persist using the permitted writer version.
- Never write the new format while old instances unable to read it remain live.

Dual-read/single-write does not appear automatically by declaring two serializer beans. When needed, implement a serializer or adapter with explicit format detection, or convert at the attribute layer. Test every branch: old format, new format, missing markers, unsupported versions, corrupted payloads, and datastore errors.

Never catch every `Exception` and try another serializer. A `RedisConnectionFailureException` does not mean the payload is in an old format. Only fall back on accurately classified deserialization exceptions.

## 9. Handling Unreadable Sessions

When the repository loads a session, errors can happen at several layers. Handling must distinguish root causes:

| Error Type | Example | Appropriate Behavior |
|---|---|---|
| Session missing or expired | Repository returns not found | Treat as a new session or prompt login per endpoint |
| Serializer incompatibility | `InvalidClassException`, `ClassNotFoundException`, JSON mapping/type error | Record format error, apply compatible reader, or revoke broken session per procedure |
| Corrupted data | Truncated byte stream, invalid JSON, missing required fields | Quarantine/log safe metadata; never grant access from corrupted data |
| Redis/JDBC unreachable | Timeout, connection refused, authentication failure | Report infrastructure failure; never treat session as expired or auto-delete |
| Application bug consuming attribute | `ClassCastException`, logic unprepared for new version | Fix mapping/logic; never bulk-delete sessions to hide bugs |

If a single session is unreadable due to legacy format or data corruption, you may need to delete that specific session and require the user to log in again. Never delete sessions merely because the repository is temporarily unreachable. Deleting sessions during a Redis outage discards valid data and masks incidents.

### 9.1. Classifying Errors Before Revoking Sessions

A handling workflow should:

1. Determine whether failure occurred connecting to the datastore, reading bytes, deserializing, or consuming the DTO.
2. Flag a session as unreadable only with clear evidence of a format or data error.
3. Never emit raw serialized payloads or full session IDs into logs.
4. If a compatible legacy reader exists, attempt conversion within defined bounds.
5. If unrecoverable, delete the session via the repository/API once the datastore is healthy and require re-authentication.
6. Emit metrics counting failed sessions by format version without recording personal data or payloads.

Do not automatically spawn a new session for every deserialization error inside a filter without classifying the failure. A mapping error can fail a request before the controller executes; catching broadly and proceeding anonymously can mask security bugs or break business flows.

### 9.2. Keeping Datastore Errors Separate from Data Errors

If Redis times out, the application does not know whether the session still exists. That is an unknown state, not an empty session. Depending on the API, return a temporary service error or let application exception handling manage it. Never turn every error into `Mono.empty()`, `null`, or a brand-new session.

With JDBC, database connection failures, transaction rollbacks, or BLOB read failures must similarly stay separate from Java deserialization failures. One unparseable column value does not mean the entire database is down.

## 10. Migrating Session Data When Switching Serializers

Switching serializers on a store containing active sessions is a data migration. Three common options exist:

| Approach | Description | When Appropriate |
|---|---|---|
| Wait for sessions to expire | Keep old reader during transition and let old sessions expire | Short session timeouts and re-login is acceptable |
| Lazy migration | Convert session/attributes as they are read and rewritten | Sessions are accessed frequently and old readers can remain active |
| Batch migration | Read and convert sessions via a controlled admin task | Many sessions need migration or a hard cutoff deadline exists |

Batch migrations must use the proper schema and repository APIs; never write ad-hoc scripts directly mutating bytes in Redis hashes or JDBC BLOBs. If the new serializer cannot read old bytes, the migration tool needs the old decoder. If old data references classes removed from the classpath, the migration tool may need to run with legacy classes or a conversion module holding compatibility classes.

During migration:

- Test against a representative data copy before touching production.
- Rate-limit throughput to avoid overloading Redis/JDBC.
- Support checkpoints and resumability after errors.
- Ensure rewriting sessions preserves TTL, last-accessed time, max inactive interval, principal index, and required metadata.
- Avoid overwriting a session updated concurrently by a live request; use versioning/optimistic checks or a controlled maintenance window.
- Track counts of migrated, remaining legacy, failed, and retired sessions.
- Prepare an application and data rollback plan; new writers may emit formats old versions cannot read.

If no safe migration path exists and sessions hold only temporary state, letting old sessions expire under controlled policy is often less risky than complex byte transformations.

## 11. Security During Deserialization

Session data often holds authentication details or user-associated state. The serializer must be configured as a trust boundary:

- Never enable broad polymorphic deserialization for arbitrary classes if data could be written by untrusted actors.
- Use type allowlists and dedicated DTOs; restrict which classes may be instantiated.
- Protect Redis/JDBC with authentication, least-privilege permissions, network isolation, and TLS where appropriate.
- Never accept raw session payloads from clients and feed them directly to Java deserialization.
- Never store passwords, secret keys, or long-lived tokens in sessions unless strictly necessary.
- Keep serializer/Jackson dependencies updated and track security advisories.
- Never log raw serialized bytes, cookies, or session attributes.

Java native serialization has a well-documented history of risks when deserializing untrusted payloads. With Spring Session, protect the data store so only the application can write to it; meanwhile, still favor small DTOs, type-controlled serializers, and current libraries. Moving to JSON does not automatically secure data if overly broad polymorphic type handling is enabled.

## 12. Cross-Version Compatibility Testing

Serializer tests must go beyond serializing and deserializing current objects in isolation. Maintain fixtures created by previous versions and test reading them in the new version.

| Test | How to Execute | What to Verify |
|---|---|---|
| Current round-trip | Serialize and deserialize DTO in same version | Values remain intact |
| Reading legacy fixtures | Use bytes/JSON generated by prior release | New reader converts cleanly or rejects deterministically |
| Forward compatibility | Old release reads data written by new release during rollout | Enable new writer only once old readers support it |
| New fields | Read legacy payload lacking new fields | Default values are meaningful |
| Renamed/retyped fields | Read legacy-structured payload | Explicit migration exists; no blind casting |
| Class/package rename | Read legacy Java stream or type metadata | Compatibility classes kept or migration handles it |
| Unknown types | Payload contains type outside allowlist | Safely rejected; no arbitrary instantiation |
| Truncated/corrupted payload | Intentionally corrupt bytes or JSON | Error classified; no access granted |
| Redis/JDBC unavailable | Disconnect datastore in tests | Infrastructure failure not treated as expired session |
| Rolling deployment | Run two versions against same repository | Writer/reader compatible across every phase |
| Concurrent migration | Live request updates session during batch job | Newer changes are not overwritten |

Maintain a suite of serialization fixtures in application tests. Whenever changing DTOs, serializers, or dependencies, add fixtures for the new format while keeping older fixtures during their support window. Integration tests against real Redis/JDBC expose discrepancies that standalone serializer unit tests cannot catch.

## 13. Observability and Operations During Format Transitions

Metrics show when legacy format support can be retired and when data errors need intervention. Monitor:

- Deserialization error counts by exception type and application version.
- Read counts of sessions/attributes per schema version if version markers exist.
- Lazy migration success and failure counts.
- Sessions revoked as unrecoverable.
- Redis/JDBC connection errors, timeouts, and latency separately from serializer failures.
- Share of sessions written by each writer version during rolling deployments.

Never use full session IDs as metric labels due to high cardinality and identifier exposure. For log correlation, use non-sensitive correlation IDs or controlled hashes; never log cookies or session payloads.

Before deleting legacy classes or disabling old decoders, verify metrics record zero legacy payloads for at least the maximum session lifetime plus buffer time for background jobs. If sessions use custom timeouts longer than the default, account for the true maximum timeout.

## 14. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| `InvalidClassException` | Incompatible `serialVersionUID` or class structure | Keep DTO compatible, test legacy fixtures, or migrate sessions |
| `ClassNotFoundException` | Legacy class/package removed or renamed | Retain adapter class during transition or migrate via old decoder |
| Jackson fails to map fields | Incompatible field rename/type, constructor, or type metadata | Version schemas, use aliases/migrations, and clarify DTOs |
| Some instances read sessions, others fail | Divergent serializers or classpaths across instances | Synchronize dependencies, classes, and serializer configs |
| Mass user logouts after deploy | New writer emits format old readers cannot parse | Follow expand–migrate–contract and gate writer switchover |
| Fallback turns Redis outage into empty session | Catching all exceptions and returning empty/`null` | Fall back only on classified deserialization errors |
| Migration drops TTL or principal index | Directly writing internal bytes/keys bypassing repository | Use repository APIs and verify metadata post-migration |
| Broken session repeatedly retried | No mechanism to mark/quarantine failing sessions | Record error, revoke specific session once datastore is healthy, stop infinite retries |
| JSON still fails despite leaving Java serialization | Type metadata or schema still coupled to Java classes | Use stable DTOs, type allowlists, and versioned payloads |

## 15. Safe Format Migration Workflow

When changing a serializer or session structure, follow this sequence:

1. Inventory session attributes, data types, serializers, versions, and maximum lifetimes.
2. Identify every instance, background task, and admin tool that may read/write sessions.
3. Choose the target format, stable DTOs, type policy, and version markers.
4. Capture fixtures from legacy-version data and write cross-read tests.
5. Release compatible readers first while keeping writers on the old format.
6. Drain all instances unable to read the new format.
7. Switch writers to the new format and monitor deserialization errors.
8. Perform lazy migration, batch migration, or policy-driven expiration of legacy sessions.
9. Handle broken sessions individually; separate data errors from Redis/JDBC unavailability.
10. Remove legacy classes/decoders only once metrics confirm no sessions still rely on them.

The session format is a data contract spanning requests and application versions. Keeping DTOs compact, versioned, readers backward-compatible, and writers phased makes rolling deployments safer. When a session becomes unreadable, determine whether it is a format mismatch, corrupted payload, or datastore outage before migrating or revoking it; proper classification prevents turning infrastructure incidents into mass logouts and safeguards user authentication state.
