# Data Class and Serializer Compatibility Across Nodes

In a multi-instance Spring Session deployment, every node typically reads from and writes sessions to a single data store such as Redis or JDBC. A load balancer may route a user's next request from node A to node B. Therefore, B must be able to decode the data written by A, understand the semantics of every attribute properly, and continue updating the session.

Connecting all nodes to the same Redis instance or database is not enough to guarantee compatibility. Nodes must also agree on the serialization format, stored classes, library versions, conversion rules, and business meaning of the data. A change to a class or serializer can make sessions readable only on certain nodes, especially during rolling deployments when two application versions run simultaneously.

## 1. Compatibility Layers to Guarantee

A session may hold Spring Session metadata, application-defined attributes, and the `SecurityContext` stored by Spring Security. During serialization, these values are converted into bytes or JSON; during deserialization, another node must reconstruct objects with the proper types and meanings.

Four compatibility layers must be considered:

1. **Byte-format compatibility:** the reading node's serializer must understand the format produced by the writing node. Java serialization, JSON, CBOR, or custom formats are not automatically interoperable.
2. **Class and schema compatibility:** classes, fields, constructors, enums, packages, and type metadata must be interpreted compatibly across versions.
3. **Semantic compatibility:** even if deserialization succeeds, nodes must interpret values under the same rules. For example, `status=1` cannot mean "in progress" on node A while meaning "completed" on node B.
4. **Dependency/runtime compatibility:** Spring Session, Spring Security, Jackson, Java, and custom classes must support the same data while different versions run side by side.

A failure in any layer can cause requests to fail or produce corrupted state. Consequently, testing "serialize and then deserialize on the same node" is insufficient for multi-instance systems.

## 2. Data Flow Across Nodes

`SessionRepositoryFilter` in a Servlet application or `WebSessionManager` in WebFlux bridges the session API to the repository. The repository uses a serializer/converter to write attributes to the data store. Another node performs the reverse operation when receiving a request carrying the corresponding session ID.

```mermaid
sequenceDiagram
    participant Client as Browser
    participant A as Node A - old version
    participant Store as Redis / JDBC
    participant B as Node B - new version

    Client->>A: Request with session cookie
    A->>Store: Read session and deserialize
    Store-->>A: Restored attributes
    A->>A: Update attribute using model A
    A->>Store: Serialize and save session
    Store-->>A: Write succeeded
    Client->>B: Next request with same cookie
    B->>Store: Read session written by A
    Store-->>B: Serialized data
    B->>B: Deserialize using model/serializer B
    B-->>Client: Process request if data is compatible
```

The diagram illustrates a scenario where nodes A and B may be running different versions. If B does not understand the data A wrote, failures often appear only after the load balancer switches nodes. If B can read A's data but writes a format A does not understand, failures can appear on a subsequent request routed back to A.

## 3. Choosing Suitable Data Types to Store in a Session

Session attributes should be small, stable, and well-defined. Never store full business-layer entities or deep object graphs directly.

Example of a DTO with a stable schema:

```java
import java.io.Serializable;

public final class CartSessionState implements Serializable {

    private static final long serialVersionUID = 1L;

    private final int schemaVersion;
    private final String cartId;
    private final int itemCount;

    public CartSessionState(int schemaVersion, String cartId, int itemCount) {
        this.schemaVersion = schemaVersion;
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public int getSchemaVersion() {
        return schemaVersion;
    }

    public String getCartId() {
        return cartId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
```

This DTO holds a cart ID, item count, and schema version. Detailed cart contents remain in the business database; the session retains only what is needed to associate the request with the cart.

Types to avoid storing directly:

- JPA entities with lazy proxies, bidirectional relationships, or heavy associations.
- `HttpServletRequest`, `HttpServletResponse`, `WebSession`, or request-lifecycle-bound objects.
- Services, repositories, connections, transactions, sockets, streams, threads, or open resources.
- Large, complex mutable objects or classes that change continuously with every release.
- Credentials, access tokens, or unnecessary secret data.

If a node needs the latest data, store an ID or small snapshot DTO and query the business data source. This reduces coupling between sessions and each service's internal model.

## 4. Java Serialization and Class Changes

If the repository uses Java serialization, objects and their entire object graphs must be serializable. Classes must be present on the reading node and remain compatible with the structure that was written.

`serialVersionUID` identifies the serialized class version. Always declare an explicit UID for long-lived session classes:

```java
private static final long serialVersionUID = 1L;
```

Keeping the same UID can allow certain compatible changes such as adding a field that accepts a default value. However, it does not guarantee a class change is safe. Removing or changing a field type, altering inheritance hierarchies, renaming enum constants, or changing how values are interpreted can cause failures or silent semantic bugs even when deserialization throws no exception.

For instance, an old version stores:

```java
class UserSessionState implements Serializable {
    private static final long serialVersionUID = 1L;
    private String userId;
    private String displayName;
}
```

The new version changes `userId` from `String` to a dedicated ID type. Even if new code can convert IDs, the old byte stream may not deserialize directly into the new class. A better approach is to keep the persisted DTO stable and convert from the DTO to the new domain model at the application layer.

Do not use inner classes or anonymous classes for session schemas. Compiler-generated class names can vary across builds and are hard to keep compatible.

## 5. JSON and Versioned Schemas

JSON makes formats easier to inspect and supports clearer schemas, but JSON does not automatically solve Java type restoration. The serializer must know the target type and how to interpret fields. For polymorphic data, use application-managed type IDs and an allowlist of permitted classes; never let arbitrary payloads dictate class names to instantiate.

A JSON envelope can carry type and version information:

```json
{
  "type": "cart-session-state",
  "version": 2,
  "value": {
    "cartId": "CART-42",
    "itemCount": 3,
    "currency": "VND"
  }
}
```

The converter reads `type` and `version`, then selects the matching DTO or migration function. For example, version 1 lacks `currency`; a version 2 reader can supply a default based on agreed business rules. Do not arbitrarily assign default values to fields affecting pricing, access permissions, or transaction state without a deliberate business decision.

Schema design rules:

- Use stable field names and type IDs rather than relying on Java class names unnecessarily.
- Clearly define required fields, optional fields, nulls, and default values.
- Do not change the meaning of an existing field; if semantics change, introduce a new field/version.
- For enums, do not delete or rename constants while legacy data may still exist; use stable string codes and explicit mapping.
- Define how unknown fields are handled so newer or older readers handle evolving payloads safely.
- Check timezones, timestamp formats, decimal precision, and encoding across nodes.

## 6. Consistent Serializer Configuration Across Every Node

With Spring Session Data Redis, the serializer for session attributes is usually provided via a Spring Session-recognized bean, commonly `springSessionDefaultRedisSerializer`. With Spring Session JDBC, converting `Object` to `byte[]` and back is performed through `ConversionService`; custom configuration typically uses a `springSessionConversionService` bean as supported by your version.

Conceptual JSON configuration example for Redis:

```java
@Bean(name = "springSessionDefaultRedisSerializer")
RedisSerializer<Object> sessionSerializer(ObjectMapper sessionObjectMapper) {
    return new GenericJackson2JsonRedisSerializer(sessionObjectMapper);
}
```

The example above assumes the project uses Jackson 2 and a Spring Data Redis version providing that constructor. Serializer APIs can change across major versions; use the exact API of the dependency managed in your project. `ObjectMapper` must be configured uniformly, including modules for stored types, type metadata, and appropriate validators.

With JDBC, `ConversionService` must support both directions:

- `Object` to `byte[]` when writing `SPRING_SESSION_ATTRIBUTES.ATTRIBUTE_BYTES`.
- `byte[]` to object when reading attributes.

Do not let node A use Java serialization while node B uses JSON on the same namespace/table, unless the converter is explicitly designed to read both formats and distinguish them unambiguously. Otherwise, deserialization failures will depend on which node handles the request.

Every node must align on:

- Serializer implementation and mapper configuration.
- Jackson version or other serialization library version.
- Required Spring Security modules for `SecurityContext`/Authentication.
- Type IDs, allowlists, and custom serializers/deserializers.
- Custom principals, DTOs, and classes stored in sessions.
- Compression rules, encryption, key versions, and key rotation if used.

## 7. Spring Security and SecurityContext

If the application stores `SecurityContext` in the session, contained objects may include Authentication tokens, principals, and authorities. One node may authenticate a user with a custom principal class and save it; other nodes must have the same class or a compatible converter to restore it.

With Jackson 2, Spring Security provides Jackson modules that can be registered via `SecurityJackson2Modules` in supported versions. These modules handle the built-in Spring Security types they support. They do not automatically handle every custom principal, third-party token, or application-defined class.

Points to check:

1. All nodes run compatible major/minor Spring Security versions.
2. Custom principals exist on every node and have stable schemas.
3. Authorities share the same representation and meaning.
4. Type metadata/validators allow exactly the required classes.
5. Do not serialize unnecessary credentials or sensitive tokens.
6. Test real login on one node and read `SecurityContext` on another node, rather than faking objects in unit tests.

When upgrading Jackson or Spring Security major versions, re-verify modules, serializer APIs, and legacy session data. Do not mix Jackson 2 modules arbitrarily with a Jackson 3 mapper.

## 8. Rolling Deployments: Read and Write Matrix

During a rolling deployment, old and new versions run concurrently for some period. It is important to ask not only "can the new node read old data?" but also "can the old node read new data?".

| Writer | Reader | Requirement |
|---|---|---|
| Old version | Old version | Existing behavior must continue working |
| Old version | New version | Required if new nodes receive sessions written by old nodes |
| New version | New version | Required once the upgrade completes |
| New version | Old version | Required if old nodes still serve requests or rollback is needed |

If the new-writer/old-reader direction cannot be supported, do not enable writing the new format while old nodes remain in the pool or might be restored. Establish a clear deployment strategy.

## 9. The Expand-Migrate-Contract Strategy

A safe way to roll out serializer changes is splitting the rollout into phases:

**Phase 1 — Expand reader:** release a version able to read both old and new formats, while still writing the old format. Deploy to all nodes. During this phase, existing data continues to be interpreted as before.

**Phase 2 — Switch writer:** after every node supports reading the new format, enable writing the new format. Because all readers understand both formats, new sessions can be read on any node.

**Phase 3 — Migrate or wait for expiration:** old-format data can be converted on read/rewritten, migrated via a controlled job, or left to expire naturally via idle/absolute timeout. Migration is unnecessary if old session volume is small and lifetimes are appropriately bounded.

**Phase 4 — Contract:** once no legacy data remains and no node can write the legacy format, remove the legacy reader in a subsequent release.

```mermaid
flowchart TD
    A[Running old version: read/write V1] --> B[Deploy V1 + V2 reader, writer still V1]
    B --> C[All nodes can read V1 and V2]
    C --> D[Switch writer to V2]
    D --> E[Migrate or wait for V1 sessions to expire]
    E --> F[No V1 payloads remaining]
    F --> G[Remove V1 reader in later release]
```

If rollback may be required, keep the V1 reader and ensure the V2 writer is not enabled until the old version can be retired completely or the rollback build is designed to understand V2. A forward-only compatibility strategy is not enough for safe rollbacks.

## 10. Incompatible Changes and How to Handle Them

Certain changes carry high risk for session data:

| Change | Risk | Mitigation |
|---|---|---|
| Renaming Java class package/name | Java serialization or type metadata cannot find the old class | Keep compatibility classes/aliases or switch to DTOs with stable type IDs |
| Changing field type | Deserialization fails or casts incorrectly | Introduce a new schema version and explicit migration |
| Deleting enum constant | Old payloads cannot map the constant | Keep old constants during the compatibility window or use code mapping |
| Renaming JSON property | Old/new readers miss the field | Support aliases or read both old and new names during transition |
| Replacing Java serializer with JSON | Completely different byte format | Deploy a dual-format reader before switching the writer |
| Changing Spring Security module | SecurityContext/Authentication may change type or structure | Test version-specific fixtures and modules |
| Enabling encryption or rotating encryption key | Other nodes cannot decrypt ciphertext | Include key ID/version and support multiple keys during rotation |
| Changing timezone/number format | Values deserialize but carry wrong meaning | Standardize on UTC, precision, and explicit formats |

Do not work around errors by catching exceptions and returning `null` for session attributes. That hides compatibility bugs and can drop authentication or business state. If a payload cannot be read safely, handle it according to an explicit policy: reject the session, require re-login, or run a controlled migration.

## 11. Encryption and Compression Are Also Part of the Format

If session payloads are compressed or encrypted before storage, nodes must agree on processing order, algorithms, encoding, and version metadata. For example, if node A compresses then encrypts while node B attempts to decompress before decrypting, B cannot read the payload.

When rotating encryption keys:

- Attach a key identifier or version to the envelope so the reader knows which key to use.
- During transition, readers can decrypt with both the active key and permitted legacy keys.
- Writers switch to the new key only after all nodes can read with that key.
- Retire the old key once legacy payloads expire or are migrated.
- Test backup/restore and rollback; losing a key can render sessions unrecoverable.

Never embed encryption keys in sessions, source code, or logs. Use a secret manager/KMS and scope key access per instance. Compression is not a security control; encryption likewise does not replace Redis/JDBC access controls.

## 12. Multiple Repositories and Namespaces

Nodes must use the same repository implementation and the same data region. With Redis, align endpoint/cluster, database or namespace, and serializer. With JDBC, align database/schema, schema version, binary columns, and conversion service.

Do not let node A write to namespace `app:sessions:v1` while node B reads `app:sessions:v2` without an explicit migration or dual-read mechanism. Likewise, do not point nodes at different database schemas while serving the same sessions.

If you want to switch namespaces to isolate a new format, decide how existing sessions are handled. One option is accepting that users re-authenticate after the namespace cutover; another is reading both old and new namespaces during the transition. Weigh session volume, UX impact, and rollback needs.

## 13. Cross-Node Compatibility Testing

Tests should simulate at least two serializer versions or two differently configured instances during an upgrade window. Key tests:

1. **Same-version round-trip:** node A writes, node A reads back.
2. **Cross-read:** node A writes payload, node B reads it; reverse with B writing and A reading if rollback is supported.
3. **Legacy fixtures:** read payloads captured from the previous release, covering classes and attributes present in production sessions.
4. **Missing fields:** verify readers handle newly added or absent fields according to schema version.
5. **Changed field types or enums:** verify incompatible data is detected deliberately.
6. **Custom principal/SecurityContext:** perform real login on node A, then read principal and authorities on node B.
7. **Mixed deployment:** run two application versions behind a load balancer and alternate requests using the same cookie.
8. **Writer compatibility:** confirm legacy nodes are never sent new payloads if they do not yet support the new format.
9. **Serializer mismatch:** intentionally configure a mismatched serializer on one node and confirm health checks/deployment validation catch the drift.
10. **Encryption rotation:** read payloads encrypted with an old key and write payloads with a new key during transition.
11. **Rollback:** deploy the new version, create new sessions, then run the old version again and confirm data remains readable if rollback is required.

Keep serialization fixtures synthetic with no real personal data or credentials. With Redis/JDBC, use Testcontainers or a dedicated integration environment to test real repositories. Unit-testing a converter does not replace cross-node request testing.

## 14. Health Checks and Observing Serializer Configuration

Do not wait until users hit errors to discover a node is running a different serializer. Publish safe deployment metadata in startup logs or an internal management endpoint:

- Application build/version.
- Session repository type.
- Serializer/converter identifier and schema version.
- Jackson/Spring Security major versions.
- Secret-free namespace or database schema identifier.
- Current compatibility mode: reading V1/V2, writing V1 or V2.

Never log payloads, session IDs, cookies, or encryption keys. A health check can compare a node's serializer identifier against expected deployment configuration. There is no need to serialize a live user session inside a health endpoint; use a synthetic DTO and run round-trip validation at startup.

Metrics to track:

| Metric | Signal |
|---|---|
| Serialize failures | Node cannot write new attributes |
| Deserialize failures by node/version | A node cannot read data written by another node |
| Rising session lookup misses | Possible mismatch in namespace, repository, or cookie resolver |
| Authentication restore failures | Incompatible `SecurityContext` or principal |
| Session size/attribute count | Unexpected payload growth after a release |
| Rolling deployment version mix | Number of nodes running each version |

Do not use session IDs, usernames, or principal names as metric labels because of high cardinality and potential data exposure.

## 15. Rollout Workflow for Model/Serializer Changes

Before a release that alters session data, follow these steps:

1. Inventory stored session attributes and the concrete runtime type of each attribute.
2. Identify the current serializer, modules, type metadata, and schema version.
3. Evaluate class/field/enum/package changes and determine required read/write compatibility directions.
4. Create synthetic fixtures from the old format and verify the new converter reads them.
5. Deploy compatible readers to every node before enabling the new writer.
6. Confirm all nodes share the same serializer configuration and classpath.
7. Switch the writer in phases; monitor deserialization errors and session restoration.
8. Wait for legacy payloads to expire or migrate them in a controlled way.
9. Remove legacy readers only once no rollback nodes and no legacy payloads remain.
10. Re-test after the rolling deployment finishes and verify requests can traverse any node.

If a change cannot be made compatible, execute an explicit cutover: switch namespaces, invalidate sessions, or plan for users to re-authenticate. Never leave some nodes silently reading a new format while others read an old format on the same session store.

## 16. Common Errors and Investigation Guide

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Requests fail only when switching nodes | Different classpath or serializer | Compare build/version, serializer ID, and dependency versions |
| `InvalidClassException` | Incompatible Java serialized class | Inspect `serialVersionUID`, fields, and legacy fixtures |
| `ClassNotFoundException` | Reading node lacks a class used by the writing node | Sync artifacts and custom classes across all nodes |
| `InvalidTypeIdException` | Unrecognized JSON type ID or blocked by validator | Check schema version, type registry, and allowlist |
| `SecurityContext` fails to restore | Missing Spring Security module or mismatched custom principal | Check Jackson modules, Authentication types, and run cross-node login tests |
| Users hit session errors after rollback | Old node cannot read format written by new node | Check writer cutover and backward compatibility |
| Only some sessions fail | Older sessions contain classes/fields from a prior release | Use fixtures and migration/expiration policies |
| Sessions lost after namespace change | Nodes read new namespace while old sessions reside in old namespace | Verify migration or intentional re-login policy |
| Decryption errors after key rotation | Node lacks matching old/new key or wrong key ID | Check key versions and roll out key readers before writers |

When investigating, log the exception type, application version, node, serializer ID, and schema version. Never write session IDs, cookies, `SecurityContext`, or raw serialized bytes to logs.

## 17. Key Principles to Remember

- Every node sharing a session store must be able to read data written by other nodes during the same deployment window.
- Compatibility spans byte format, class/schema, data semantics, and dependencies/runtime.
- Store small, stable DTOs; avoid entities, proxies, and objects tied to runtime resources.
- Java serialization requires managing `serialVersionUID` and testing legacy fixtures; JSON requires clear schema/type IDs and field rules.
- Serializer configuration, Spring Security modules, custom principals, and conversion services must match across nodes.
- Rolling deployments must test both new nodes reading old data and old nodes reading new data when rollback is needed.
- Use expand-migrate-contract: expand readers first, switch writers later, and retire old readers last.
- Encryption, compression, namespaces, and database schemas are all part of the data contract.
- Test cross-node reads, mixed-version deployments, `SecurityContext`, rollbacks, and fixture data.
- Never mask deserialization errors by returning `null`; never log session IDs, cookies, or sensitive payloads.
