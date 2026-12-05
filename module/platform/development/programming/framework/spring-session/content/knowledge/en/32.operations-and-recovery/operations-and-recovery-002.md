# Deserialization Errors, Class Not Found, and Attribute Structure Changes

Spring Session stores sessions in a repository outside the JVM, typically Redis or JDBC. Session attributes must be converted from Java objects into storable data and then restored when a subsequent request loads the session. This process depends on the serializer, classpath, application version, and the structure of each attribute. Because a session can outlive a deployment, a session written by an older application version may be read by a newer version, or vice versa during a rolling deployment.

Deserialization errors usually occur when the repository finds a session but cannot convert the payload into an object that the current application understands. Causes can include a renamed/deleted package or class, an incompatible `serialVersionUID`, a changed field type, a changed serializer, or JSON type metadata pointing to a class missing from the classpath. It is also possible for deserialization to succeed while code accessing the attribute performs an invalid cast or misunderstands the old schema.

Therefore, changes to session attribute structure must be managed like lifecycle-bound data schema changes. You need backward compatibility, forward compatibility when required, a rollout plan, and a recovery strategy when old sessions can no longer be read. Never treat a deserialization error as a routine request error and silently create a new session, as doing so can lose login state or user data without an audit trail.

## 1. How Do Session Attributes Flow Through the Serializer?

In the Servlet stack, the application reads and writes attributes via `HttpSession`. Spring Session replaces the container session with an implementation managed by `SessionRepository`. The repository saves metadata and attributes into Redis/JDBC; the serializer converts objects into bytes or a storable data format.

```mermaid
flowchart TD
    A[Controller / Spring Security] --> B[HttpSession attribute]
    B --> C[Spring Session Session]
    C --> D[Serializer / Converter]
    D --> E[(Redis or JDBC)]
    E --> F[Serializer / Converter]
    F --> G[Current Java object]
    G --> H[Code using attribute]
```

The exact path depends on the repository and configuration. A Redis repository has a serializer for session data; a JDBC repository has a mechanism for converting attributes into column storage format. Spring Session versions, Spring Data versions, and custom serializers can alter details. When investigating, identify the exact repository bean and serializer running rather than inferring from Redis/JDBC dependencies alone.

### An Attribute Is Not Just a Map Value

For example:

```java
session.setAttribute("cart", cart);
session.setAttribute("locale", "vi-VN");
session.setAttribute("checkout", checkoutState);
```

Each value has a runtime type and may reference many other classes. If `cart` contains `CartItem`, `Money`, an enum, or a custom collection implementation, every type needed for deserialization must be compatible. Even a simple field changing type can render the entire attribute unreadable.

Do not store JPA entities, Hibernate proxies, streams, connections, request objects, or large object graphs in the session. Such objects are typically tied to the runtime, database schema, or specific libraries and break easily on upgrades.

## 2. Common Error Categories

| Error category | Examples | Common cause |
|---|---|---|
| Class not found | `ClassNotFoundException` | The serialized class is no longer on the classpath or its package changed |
| Incompatible serialized form | `InvalidClassException` | `serialVersionUID` or Java serialization structure mismatch |
| Malformed payload | `StreamCorruptedException`, JSON parse error | Corrupted data, serializer changed, or payload not in expected format |
| Type mapping failure | Jackson/JSON mapping exception | Type metadata, module, or DTO is no longer compatible |
| Cast failure after deserialization | `ClassCastException` | Object was restored as a different type than current code expects |
| Valid structure but wrong semantics | `NullPointerException`, validation or logic error | New field lacks a value, new enum constant unhandled, or old value meant something else |

Errors can occur inside `findById`, when accessing a specific attribute, or in the application layer after the repository finishes deserializing. Read the full exception chain and identify the failing stage; do not blame every session-related error on "Redis corruption" or "database data loss".

## 3. `ClassNotFoundException`: Old Class Missing from Classpath

Suppose version A saves an attribute using:

```java
package com.example.shop.session;

public class CartState implements java.io.Serializable {
    private String cartId;
    private int itemCount;
}
```

After refactoring, version B moves the class to package `com.example.shop.web.CartState` or replaces it with `ShoppingCartSnapshot`. If old sessions still contain serialized objects of the old class, version B's JVM may fail to find that class during deserialization.

A similar error occurs when:

- The class lived in a JAR module removed from the new artifact.
- The class moved into a dependency not yet packaged on the new node.
- An application shares Redis without having the principal/attribute contract library of the writer application.
- The application's classloader or module layer cannot see the class.
- An older node writes a type not yet supported by a newer node, or vice versa.

### How to Handle It

1. Identify the class name in the exception and the artifact/version that wrote the data.
2. Check whether the class still exists in the running artifact.
3. If old sessions must be read, keep a compatible class during a transition period or provide a migration converter.
4. Deploy the compatible reader across all nodes before starting to write the new format.
5. Wait for old sessions to expire by TTL or perform a controlled migration before removing the old class.

Do not add an empty class with the same name just to make JVM deserialization succeed. The object might be restored, but its semantics, fields, and access checks could be wrong. If a compatibility class is needed, preserve the contract and test against real payloads produced by the previous version.

## 4. `serialVersionUID` and Java Serialization

With Java serialization, a class can declare `serialVersionUID` to identify its serialized form version. If omitted, the JVM computes a default value from the class structure. Modifying the class can change that default value and trigger `InvalidClassException` when reading old objects.

For example:

```java
public final class CartSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private String cartId;
    private int itemCount;

    // constructor, getters, and other methods
}
```

Declaring a fixed UID provides partial compatibility control, but it does not guarantee that every field change is business-safe. For example, changing a field from `int` to `String` can be incompatible; adding a field can leave old values restored as `null` or `0`; removing a field can silently discard old data.

Do not bump the UID on every build if the goal is to read old data. Conversely, do not keep the UID unchanged mechanically across incompatible changes. Every change must be evaluated against Java serialization rules and tested with payloads from the previous version.

### Java Serialization Changes to Evaluate

| Change | Behavior to evaluate |
|---|---|
| Adding a field | Old data lacks the field; value defaults to type default |
| Removing a field | Old data has the field but the new class does not; field may be ignored |
| Renaming a field | Old field does not automatically map to the new name |
| Changing a field type | May throw `InvalidClassException` or fail value assignment |
| Changing package/class name | May throw `ClassNotFoundException` |
| Changing superclass or hierarchy | May make serialized form incompatible |
| Changing enum constants | Old values may fail to map if a constant was removed/renamed |

Even when an object deserializes, code must still handle missing new fields and legacy values that are no longer valid.

## 5. JSON Serializers and Type Metadata

JSON can make data more inspectable than Java serialization, but it does not solve compatibility automatically. A payload may carry a full class name or type discriminator. If the package/class changes, mapping can fail even when JSON fields remain identical.

Illustrative payload:

```json
{
  "_type": "com.example.shop.session.CartState",
  "cartId": "cart-2048",
  "itemCount": 3
}
```

If the new application renames the class to `ShoppingCartSnapshot`, the serializer needs to map the old type to the new DTO or read a neutral schema. Avoid relying long-term on internal class names inside payloads when multiple applications or multiple versions share the data.

### Polymorphic Deserialization and Security Risks

Serializers supporting polymorphic types can instantiate objects based on type metadata in the payload. If broad default typing is enabled or arbitrary types are allowed, tampered data in Redis/JDBC could trigger instantiation of unintended classes. Risk increases if the session store has multiple writers or overly broad access permissions.

Mitigations:

- Use explicit DTOs/schemas and allowlist the types permitted for deserialization.
- Do not enable broad polymorphic default typing without understanding the security impact.
- Protect Redis/JDBC with ACLs, least-privilege credentials, and appropriate TLS.
- Do not allow users or untrusted systems to write arbitrary session payloads.
- Test payloads with wrong types, unknown types, and truncated data.
- When changing serializers, plan how to read old data and retire incompatible entries.

## 6. Attribute Structure Changes

Not every change breaks deserialization. Some changes allow the object to be restored while causing the application to misinterpret it.

For example, the old version stores:

```java
class CheckoutState implements Serializable {
    private int step;
    private String couponCode;
}
```

The new version changes to:

```java
class CheckoutState implements Serializable {
    private String step;
    private Coupon coupon;
}
```

Even with a converter or custom serializer, legacy data such as `step=2` and `couponCode="SAVE10"` must be transformed into the new structure. Merely changing Java field names or types without migration loses information or causes runtime errors when code uses the attribute.

### Common Structural Changes

- Renaming an attribute key in the session, e.g., `cart` to `shoppingCart`.
- Changing the attribute's class.
- Changing a field type, e.g., `long` to `BigDecimal`.
- Replacing `List` with `Map` or changing element types.
- Adding a required field that old sessions do not have.
- Changing enum constants or state representations.
- Changing date/time, currency, or identifier formats.
- Moving from an internal DTO to a DTO shared across multiple applications.

For every change, define how old data is read, how new data is written, and the window during which both formats coexist.

## 7. Versioning Attribute Schemas

A clear way to manage evolution is attaching a version to the DTO or payload. For example:

```java
public record CartSnapshot(
        int schemaVersion,
        String cartId,
        int itemCount,
        String currency) implements Serializable {
}
```

When reading:

1. Determine the schema version.
2. If it is the current version, convert to the domain model.
3. If it is a supported legacy version, run the converter/migration.
4. If it is a newer version that the current node does not yet understand, handle it according to an explicit policy; do not guess the structure.
5. If the payload is invalid, log the error and apply the recovery procedure.

The version should describe the data schema, not necessarily match the application version. Multiple application releases may write the same schema version; one release may also read multiple schema versions during a transition.

### Example Converter Between Two Schemas

```java
record CartV1(String cartId, int itemCount, String couponCode) {}
record CartV2(int schemaVersion, String cartId,
              int itemCount, CouponSnapshot coupon) {}
record CouponSnapshot(String code) {}

CartV2 migrate(CartV1 oldValue) {
    CouponSnapshot coupon = oldValue.couponCode() == null
            ? null
            : new CouponSnapshot(oldValue.couponCode());

    return new CartV2(2, oldValue.cartId(),
            oldValue.itemCount(), coupon);
}
```

This example illustrates transforming data after `CartV1` has been deserialized. If the serializer cannot restore the V1 class because the class was removed, this converter cannot run. Therefore, compatibility classes or decoders for the old format must remain present during the migration window.

## 8. Attribute Names Are Also Part of the Schema

The attribute name in `HttpSession` is usually the key code uses to retrieve data. Renaming a key from `cart` to `shoppingCart` can prevent old sessions from being read even when the serialized object inside remains valid.

Compatible reading example:

```java
Object value = session.getAttribute("shoppingCart");
if (value == null) {
    value = session.getAttribute("cart");
}

CartSnapshot cart = convertToCurrentCart(value);
session.setAttribute("shoppingCart", cart);
session.removeAttribute("cart");
```

This strategy reads the new key first, falls back to the old key, and rewrites in the new format. Use it only when the old data type can be deserialized safely and the converter has been tested. If both keys can exist simultaneously, define which source takes precedence to avoid overwriting newer data with older data.

Do not keep the fallback indefinitely. Once old sessions exceed their TTL or are migrated, remove the legacy-key lookup code in a subsequent release.

## 9. Compatibility During Rolling Deployments

When deploying across multiple nodes, old and new nodes can run concurrently. One request may write a session on a new node and the next request may hit an old node. If the old node cannot read the new schema, errors appear intermittently depending on routing.

A safe sequence commonly used is expand/contract:

1. **Expand reader:** deploy a version that can read both the old and new schemas, while still writing the old schema.
2. **Synchronize nodes:** ensure every node in the cluster has the compatible reader.
3. **Switch writer:** begin writing the new schema only after all nodes can read it.
4. **Drain old data:** wait for old sessions to hit TTL or migrate in a controlled manner.
5. **Contract:** remove support for the old schema in a later release once no legacy data remains.

```mermaid
flowchart TD
    A[Release 1: read V1, write V1] --> B[Release 2: read V1+V2, still write V1]
    B --> C[Entire cluster running V1+V2 reader]
    C --> D[Release 3: read V1+V2, write V2]
    D --> E[V1 sessions expire or are migrated]
    E --> F[Release 4: read/write V2 only]
```

Do not begin writing V2 while any node can only read V1. If deploying a compatible reader is impossible, an alternative is actively invalidating sessions during a maintenance window and requiring users to log in again. This loses session state but can be safer than letting requests fail unpredictably.

## 10. Serializer Migration Is a Data Change, Not Just a Config Change

Suppose a Redis repository uses Java serialization and a new version switches to a JSON serializer. Existing keys still contain bytes in the old format. Changing the serializer configuration does not automatically convert existing payloads to JSON.

Strategies to consider:

- **Dual reader:** the reader detects the old/new format and decodes with the matching serializer; the writer switches to the new format only after every node can read both.
- **Offline migration:** stop or isolate writers, read each session with the old serializer, convert to the new schema, and write back in a controlled way.
- **Lazy migration:** when an old session is successfully read, convert and rewrite it in the new format.
- **Invalidate:** delete old sessions and require re-authentication when state need not be preserved or cannot be converted safely.

A dual reader needs reliable format detection—never brute-force a list of serializers against arbitrary payloads and pick the first result. Offline migration requires backups, batching, checkpoints, a rollback plan, and rate limits. Lazy migration must account for multiple nodes reading/writing concurrently and prevent two converters from overwriting each other.

With JDBC, changing serializers may require migrating data in attribute columns; with Redis, you must understand the repository's key layout and serializer. Never edit internal data directly without a tested migration tool or contract.

## 11. Handling Errors at Runtime

When deserialization fails, the application needs a consistent policy. Principles:

- Never continue treating a request as authenticated if a trustworthy `SecurityContext` cannot be restored.
- Never return stack traces, classpaths, or serialized payloads to the client.
- Never automatically wipe the entire repository because of a single corrupt attribute.
- Log the error type, repository, schema version, and correlation ID; never log raw session IDs/cookies.
- Distinguish data-specific errors from infrastructure errors such as Redis timeouts or JDBC connection failures.
- If a session cannot be safely recovered, invalidate that specific session and require re-login per policy.

A deserialization error does not mean the session does not exist. The repository may find the record yet fail to read its attributes. Distinguish `not found`, `expired`, `serialization failure`, `store unavailable`, and `version conflict` to avoid inappropriate handling.

### Fail Closed for Authentication Data

If `SecurityContext` fails to deserialize, never fabricate a default `Authentication` or trust a cookie merely because the session ID exists. Redirect users to login, clear the corrupt cookie/session via a defined procedure, and emit a metric. For APIs, return an authentication or service error per contract; do not return an unexpected HTML redirect.

If the failure occurs in a non-sensitive business attribute, a targeted fallback may be appropriate, such as discarding a cached cart and reloading from the authoritative source. Never apply an "ignore attribute" fallback to `SecurityContext`, tenant context, or access permissions.

## 12. Distinguishing Deserialization Errors from Store Errors

| Symptom | Error category | Investigation direction |
|---|---|---|
| Redis/JDBC timeout before receiving payload | Infrastructure/store | Connections, pools, network, server health |
| Payload received but `ClassNotFoundException` | Classpath | Artifacts, packages, and dependencies |
| `InvalidClassException` | Java serialized form | `serialVersionUID`, hierarchy, and field types |
| JSON parse/mapping exception | Serializer/schema | Type metadata, modules, and payload version |
| Deserialization succeeds, `ClassCastException` afterward | Application contract | Runtime type and casting code |
| New field is null/0 despite old session having similar data | Schema migration | Mapping old fields to new fields |
| Only new or old nodes fail | Mixed-version compatibility | Rollout order and classpath across nodes |

When errors occur only on one node, compare build versions, dependency trees, serializer configurations, JDK versions, and classloaders across nodes. Sharing Redis/JDBC does not guarantee all JVMs have identical deserialization capabilities.

## 13. Inspecting and Observing Session Payloads Safely

Investigations need enough information to isolate the cause without exposing user data. Record:

- Repository type (Redis/JDBC) and logical store name.
- Operation: load, deserialize, convert, save, or delete.
- Filtered exception class and root cause.
- Attribute name or type if non-sensitive.
- Schema version/serializer version if the payload includes metadata.
- Application build/version and node identifier.
- Correlation/trace ID.
- Counts of failed sessions by category, without attaching session IDs as metric labels.

Do not log raw cookies, session IDs, `SecurityContext`, tokens, principal credentials, or full serialized bytes. If sample failing payloads must be retained for analysis, store them in an encrypted, isolated vault with access controls, short retention, and proper data approval.

## 14. Runbook When a Session Fails to Deserialize

An investigation procedure can follow this order:

1. **Determine scope:** one session, one attribute type, one node, or the whole cluster?
2. **Classify the exception:** find the root cause instead of stopping at a `SerializationException` wrapper.
3. **Identify the writer:** which build and serializer created/updated the session, if telemetry records it.
4. **Compare readers:** inspect classpath, dependencies, `serialVersionUID`, type metadata, and schema version.
5. **Check rollout state:** are old and new nodes running concurrently and writing different formats?
6. **Protect users:** never restore authorization from unreadable data; require re-login if needed.
7. **Choose recovery:** converter, dual reader, batch migration, or targeted session invalidation.
8. **Measure impact:** session error rate, re-logins, 5xx requests, and repository load.
9. **Prevent recurrence:** add compatibility tests, deployment gates, and alerts.

Do not run commands to wipe all Redis keys or truncate the entire session table to fix a localized error. If broad invalidation is unavoidable, determine the scope, assess impact, and prepare a communication/recovery plan.

## 15. Recovering a Corrupted Session

If only one attribute fails to read, decide based on the attribute's role:

| Attribute | Potentially appropriate recovery behavior |
|---|---|
| Reloadable UI cache | Drop the corrupted attribute and reload from the authoritative source |
| Pre-checkout shopping cart | Try a converter; if impossible, notify and recover from cart service if available |
| In-progress workflow | Use a verified migration; never invent default steps that alter business state |
| SecurityContext | Do not grant access; invalidate/reauthenticate per policy |
| Tenant/authorization context | Fail closed and re-verify from an authoritative source |
| CSRF state | Regenerate per framework security mechanism and require appropriate flow |

If session metadata is readable but one attribute is corrupted, the default repository may not expose an API to delete that single broken payload after deserialization fails. Handling depends on store layout and repository implementation. Do not run ad-hoc SQL/Redis commands against internal keys/columns; build a tested, least-privilege recovery tool if needed.

## 16. Testing Data Compatibility Across Versions

Serializer tests must use real payloads generated by the previous version, not only serialize and deserialize within the same build.

A test suite should include:

1. Generate session fixtures using application version N.
2. Store payloads via Redis/JDBC or export fixtures safely.
3. Read fixtures using version N+1.
4. Confirm principals, authorities, and business attributes restore accurately.
5. Verify new fields have sensible defaults/migrations.
6. Verify old attributes/keys map to new names.
7. Test enum values, field types, and renamed/moved packages.
8. Test corrupted payloads, missing classes, and invalid type metadata.
9. Test N+1 writing payloads readable by N during mixed-version operation if required by strategy.
10. Verify logout/expiration and cleanup after migration.

Fixtures should be version-controlled alongside tests and contain no real user data. If Java serialization payloads depend on JDK or library internals, record the build/serializer/JDK info used to create the fixture for reproducibility.

### Testing Missing Classes

Generate a fixture from an older artifact and run tests on a new classpath excluding that class to verify the system detects and handles the error properly. Do not merely mock `ClassNotFoundException`; test through the real serializer/repository if this is a production risk.

### Testing Schema Evolution

Test converters against V1 data, V2 data, and data with missing fields. Assertions must verify semantics, not just non-null checks. For example, legacy `couponCode` must map properly to `CouponSnapshot.code`; legacy `checkoutStep` must map according to an explicit conversion table.

## 17. Designing Stable Session DTOs

To reduce coupling, create dedicated session DTOs rather than storing domain entities or module-internal classes. DTOs should:

- Contain only the minimal required fields.
- Include a schema version when long-term migration is needed.
- Use stable, easily serializable data types.
- Contain no services, repositories, proxies, or runtime resources.
- Have converters from DTOs to domain models.
- Have compatibility tests across supported versions.

For example:

```java
public record UserSessionView(
        int schemaVersion,
        String subjectId,
        String displayName,
        String locale) implements Serializable {
}
```

Changing `displayName` or `locale` requires defining defaults for old sessions. If `subjectId` changes semantics, that can be a breaking change requiring migration or forced re-authentication. Never treat renaming a field as an internal-only refactor once the object is persisted long-term in a session store.

## 18. Changing Serializers or Spring Session Libraries

Upgrading Spring Session, Spring Data Redis, Jackson, the JDK, or JDBC drivers can alter how objects are serialized/deserialized. Before upgrading:

- Read release notes covering serialization and repositories.
- Identify the active runtime serializer.
- Capture fixtures from the currently running version.
- Verify fixture readability on the new dependencies.
- Verify old nodes can read data written by new nodes during rolling deployments.
- If the format changes, choose dual-reader, migration, or controlled invalidation.
- Prepare a rollback plan; the old version must read data written by the new version, or you must have a way to isolate/retire sessions.

Rolling back code does not automatically roll back session data. If the new version wrote payloads unreadable by the old version, rolling back the artifact alone can break all newly created sessions. This is why writers must remain on the old schema until every reader is compatible.

## 19. Session Expiration Bounds the Compatibility Window

Sessions typically have an idle timeout; old data disappears after expiration and cleanup completes. Timeouts bound how long legacy schemas must be supported, though they do not guarantee every record is deleted at the exact TTL instant.

When planning removal of old classes/formats:

- Identify the largest configured idle timeout.
- Factor in any absolute lifetime if configured.
- Account for cleanup cadence and data that may linger past expiration.
- Check whether active sessions can be renewed indefinitely.
- Confirm no old nodes remain writing the old schema.
- Remove compatibility code only after evidence confirms legacy data has expired or migrated.

If sessions can remain alive indefinitely through continuous activity, enforce an absolute lifetime or a migration strategy so legacy formats do not have to be maintained forever.

## 20. Common Pitfalls

| Pitfall | Consequence | Proper approach |
|---|---|---|
| Deleting principal/attribute classes immediately during refactor | Old sessions throw `ClassNotFoundException` | Keep compatibility classes or migrate before removal |
| Failing to declare/manage `serialVersionUID` | Serialized form may become incompatible after new builds | Manage UIDs and test previous-version payloads |
| Keeping UID unchanged while changing field types arbitrarily | Deserialization fails or data has wrong semantics | Use schema migration/converters |
| Switching from Java serialization to JSON via config alone | Old payloads cannot be read | Use dual reader or migrate data |
| Renaming session attributes without fallback | New code cannot find old state | Read old key during transition and rewrite |
| Enabling broad polymorphic typing | Increases risk of deserializing unintended objects | Allowlist DTOs/types and secure the store |
| Catching deserialization errors and treating user as anonymous | Can mask widespread bugs or lose state without audit | Classify errors, emit metrics, and enforce reauthentication policy |
| Wiping the entire session store for one corrupt attribute | Mass logouts and data loss | Isolate scope and recover only affected sessions |
| Rolling back app after new format has been written | Old nodes cannot read new sessions | Maintain backward/forward compatibility or have a data rollback plan |

## 21. Operations and Recovery Checklist

- [ ] Know the exact serializer used by the Redis/JDBC repository.
- [ ] Keep principal classes and attribute contracts compatible across session lifetimes.
- [ ] Use small, stable DTOs; avoid entities and runtime-bound objects.
- [ ] Manage `serialVersionUID` if using Java serialization.
- [ ] Version attribute schemas and write converters as needed.
- [ ] Test missing classes, changed field types, renamed enums, and corrupt payloads.
- [ ] Use expand/contract to deploy readers before writers.
- [ ] Verify mixed-version deployments and rollback compatibility.
- [ ] Distinguish deserialization errors from store unavailable and session not-found.
- [ ] Fail closed when `SecurityContext` or permissions cannot be restored.
- [ ] Never log full session IDs, cookies, tokens, or raw serialized payloads.
- [ ] Invalidate strictly within scope; never wipe the whole store to fix one bad session.
- [ ] Track errors by node, serializer version, exception type, and schema version.
- [ ] Maintain compatibility until old sessions hit TTL or are migrated.

Deserialization failures and attribute structure changes are cross-deployment data compatibility problems. Spring Session may locate a session in Redis/JDBC while the application still cannot read the object if classes, serializers, or schemas have changed. Stable DTOs, schema versions, converters, legacy-fixture testing, and expand/contract rollouts enable nodes to read data safely during transitions. When authentication data cannot be recovered safely, fail closed and require re-authentication; when non-sensitive business attributes fail, recover only from authoritative sources per defined policy. Never wipe the session store broadly or ignore errors silently.
