# Changing Object Structures Across Application Versions

Spring Session stores `HttpSession` attributes in a repository such as Redis or JDBC so subsequent requests—even on another instance—can restore the same data. That data often outlives a single application run. Consequently, when deploying a new version, Java class structures or data schemas may have changed while the session store still holds objects written by the previous version.

This is a serialization compatibility problem. A new application version must be able to read old session data during the transition window, or have a controlled plan to migrate or retire legacy sessions. Otherwise, requests can fail when deserializing attributes, lose partial state, or unexpectedly force users to log in again.

This lesson focuses on changing object structures stored in Spring Session during application upgrades, particularly in multi-instance environments and rolling or blue-green deployments. The core principle is treating session data as a data contract that persists across software releases.

## 1. Why Can Class Changes Break Old Sessions?

A session may hold application-defined Java objects, such as `Cart`, `UserPreferences`, or checkout workflow state. When a request completes, Spring Session writes those attributes through the repository's serializer. A later request reads the data back and restores the objects.

Suppose version 1 stores:

~~~java
public class UserPreferences implements Serializable {
    private String theme;
    private String language;
}
~~~

In version 2, the team renames the class, changes field types, or changes nested structures:

~~~java
public class UserPreferences implements Serializable {
    private Theme theme;
    private Locale language;
    private boolean compactLayout;
}
~~~

Bytes saved by version 1 do not automatically transform into the new structure. The outcome depends on the serializer and compatibility between the two schemas. With Java native serialization, an incompatible change can trigger `InvalidClassException` or field restoration errors. With JSON, the data may parse, yet old fields, missing fields, or type metadata can cause mapping failures or produce unintended default values.

Common causes include:

- Renaming a class or package recorded in type metadata.
- Changing `serialVersionUID` or letting Java auto-compute the UID and inadvertently altering it.
- Changing a field's type, such as `String` to an enum or complex object.
- Renaming a field so the serializer can no longer map legacy data.
- Removing a field that new business logic still assumes is populated.
- Changing a collection structure or its element types.
- Switching serializers, `ObjectMapper` setups, or polymorphic type policies between versions.
- Classpath changes so the old class no longer exists during deserialization.

Not every change breaks compatibility. Adding a field can be compatible with some serializers if the new field can take a default value. However, technical compatibility does not equal business compatibility: default values like `null`, `false`, or `0` can corrupt workflows if new code assumes the field was explicitly set.

## 2. Where the Serializer Sits in Spring Session

Spring Session manages the session lifecycle and delegates persistence and retrieval to the repository. The serializer converts session attributes between JVM objects and stored data formats.

High-level flow:

    Controller / Spring Security
              |
              | setAttribute(...)
              v
          HttpSession
              |
              v
      SessionRepositoryFilter
              |
              v
       SessionRepository
              |
              | serialize attributes
              v
          Redis / JDBC
              |
              | deserialize on read
              v
       Object in JVM

Specific repository and serializer classes depend on module, version, and configuration:

| Component | What to Identify |
|---|---|
| Spring Session Redis | The serializer used for session data and individual session attributes |
| Spring Session JDBC | How attributes are converted into data stored in the corresponding column |
| Custom serializer | Format, type metadata, compatibility rules, and legacy data handling |
| Application | The actual classes placed into `HttpSession` and their lifecycles |

Never assume Redis and JDBC share the same serializer or storage format. Nor should you rely on internal key names, column names, or internal byte layouts as a stable contract across all versions. Before upgrading, verify the actual repository and serializer running via application configuration and version-matched documentation.

## 3. Compatibility of Java Native Serialization

Java serialization can write `Serializable` objects as byte streams. When restoring, the JVM inspects class metadata, including class name and `serialVersionUID`.

Example explicit UID declaration:

~~~java
public class CartSnapshot implements Serializable {

    private static final long serialVersionUID = 1L;

    private List<String> productCodes;
    private String currency;
}
~~~

Without an explicit `serialVersionUID`, Java computes a value from class structure. When a class changes, the computed UID can change and legacy data may fail to deserialize. Declaring the UID explicitly lets you govern serialization version identity.

However, keeping `serialVersionUID` unchanged does not automatically make all changes compatible. The JVM still has to reconcile differences in fields and data types. Some changes are supported under Java serialization rules, whereas changing field types, changing class identity, or altering object graph structure can cause errors or data loss.

Guidelines when using Java serialization:

- Declare `serialVersionUID` explicitly on classes stored in sessions.
- Never arbitrarily change types or rename classes/packages while legacy data remains live.
- When adding a field, define its default value and how legacy data is converted.
- When removing a field, confirm new code no longer depends on it.
- For complex changes, use `readObject`/`readResolve` or tested converter classes; never use them to mask an unclear schema.
- Retain old classes on the classpath during the window where old data must be read if required by your migration strategy.

`serialVersionUID` is part of the serialization contract, not an application release number. Do not bump the UID out of habit on every code edit if you still need to read legacy data; conversely, do not mechanically retain the old UID when the structure has changed incompatibly.

## 4. Compatibility with JSON or Schema-Based Serializers

JSON is generally easier to inspect and works better across diverse clients/services than Java byte streams, yet it still requires a schema policy. Legacy JSON might contain:

~~~json
{
  "theme": "dark",
  "language": "vi"
}
~~~

The new version might expect:

~~~json
{
  "theme": {
    "mode": "DARK",
    "contrast": "NORMAL"
  },
  "localeTag": "vi-VN",
  "compactLayout": false
}
~~~

This is a major schema change: `theme` turned from a string into an object, `language` was renamed, and `compactLayout` was added. A JSON serializer cannot infer all new semantics from legacy data alone. An explicit conversion step is needed.

With JSON, favor stable DTOs, well-defined fields, and explicit schema versions. You can handle missing new fields with sensible defaults, provided you distinguish old data missing a field from a user intentionally selecting an empty value.

When using Jackson or serializers with type metadata:

- Keep type/schema names stable if data lives long.
- Never let Java package names become an uncontrolled storage contract.
- Configure handling for unknown and missing fields deliberately.
- Never enable broad polymorphic default typing for untrusted data.
- Test old JSON payloads using the exact `ObjectMapper` and modules being deployed.
- Consider per-DTO serializers instead of directly serializing entities or framework objects.

JSON being human-readable does not automatically make it safer. Type metadata introduces risk if data is untrusted and the deserializer allows arbitrary type instantiation. Protect the session store's access and network transport; never treat Redis/JDBC data as inherently trusted just because it sits server-side.

## 5. Embedding Schema Versions in Session Data

When attribute structures evolve across multiple deployments, add a version field to the DTO or an envelope stored in the session.

Example:

~~~java
public class CartState implements Serializable {

    private static final long serialVersionUID = 1L;

    private int schemaVersion;
    private List<CartLineState> lines;
    private String currency;
}
~~~

When reading data, the application checks `schemaVersion` and converts to the current structure. Example conversion flow:

~~~java
CartState migrate(CartState state) {
    if (state.getSchemaVersion() == 1) {
        state.setCurrency("VND");
        state.setSchemaVersion(2);
    }

    if (state.getSchemaVersion() == 2) {
        // Apply changes from schema 2 to schema 3.
        state.setSchemaVersion(3);
    }

    return state;
}
~~~

This code illustrates a step-by-step upgrade path. In real applications, prefer separate DTO types per legacy schema with strongly typed converter functions rather than mutating old objects in place when structures change significantly.

Another design is an envelope:

~~~json
{
  "schemaVersion": 3,
  "payload": {
    "currency": "VND",
    "lines": []
  }
}
~~~

An envelope identifies the format before binding the payload. If sessions store multiple data types, you can version each attribute type independently instead of using a single global version for the whole session.

Never store the version in a place the serializer cannot read before deserializing the old class. With Java native serialization, if the class is already incompatible, deserialization fails before migration code ever receives the object. In that case, keep the class compatible, use an intermediate serializer capable of reading old data, or proactively retire legacy sessions.

## 6. Expand-Contract Strategy for Rolling Deployments

In multi-instance deployments, old and new versions serve requests simultaneously for a period. This is when read/write compatibility matters most.

Suppose V1 writes schema 1 and V2 writes schema 2. If V2 writes schema 2 while V1 instances can still read the same session, V1 may fail deserialization or drop new data. Therefore, do not let the new version write a format the old version cannot read until old instances are drained from the request path.

The expand-contract strategy consists of phases:

1. **Expand reader:** deploy an intermediate version that reads both old and new schemas, while still writing the old schema or a format compatible with both versions.
2. **Complete reader rollout:** ensure every active instance understands the new format.
3. **Switch writer:** enable writing the new schema once no old-only readers remain.
4. **Migrate data:** convert surviving session data lazily on read or via a controlled job if the repository supports it.
5. **Contract:** after old data has expired or been migrated, remove old-schema reading code and retire old classes/fields.

Summary table:

| Phase | Running Instances | Can Read | Writes |
|---|---|---|---|
| Pre-rollout | V1 | Schema 1 | Schema 1 |
| Expand | V1 + V1-compatible reader | Schema 1 | Schema 1 |
| Reader rollout complete | Reader-compatible V2 | Schema 1 and 2 | Temporarily schema 1 |
| Switch writer | V2 | Schema 1 and 2 | Schema 2 |
| Contract complete | Clean V2 | Schema 2 | Schema 2 |

"V1-compatible reader" in the table denotes an intermediate capability, not necessarily a separate release artifact. What matters is that at every moment when multiple instances can read the same session, every writer produces data that all active readers can process.

If building a backward-compatible reader is impractical, consider a maintenance window, switching the session store namespace, and requiring users to re-authenticate. This impacts user experience but is often safer than intermittent request failures mid-rollout.

## 7. Lazy Migration on Session Read

A common approach to migrating sessions is lazy migration. When a request reads an old session, the application detects the schema version, converts it to the current structure, and saves it back.

Flow:

    Request loads session
            |
            v
      Read schemaVersion
            |
       +----+----+
       |         |
     Latest     Old
       |         |
       v         v
      Use     Convert
       |         |
       |         v
       |     Update DTO
       |         |
       +----+----+
            |
            v
       Save session
            |
            v
      Handle request

Lazy migration works well when many sessions exist but only a fraction remain active. Untouched sessions expire naturally by TTL without needing conversion. However, migration must behave safely if concurrent requests read the same session.

A service can encapsulate reading and conversion:

~~~java
public CurrentCartState loadCurrentCart(HttpSession session) {
    Object stored = session.getAttribute("cartState");

    CurrentCartState current = cartStateMapper.toCurrent(stored);

    session.setAttribute("cartState", current);
    return current;
}
~~~

`cartStateMapper` is responsible for identifying old types/schemas and converting them into the current DTO. Calling `setAttribute` again marks the attribute dirty under the appropriate session persistence policy. This snippet is illustrative; the mapper must explicitly handle supported versions and reject unconvertible payloads.

Avoid running migration on every request if the session is already on the latest schema. Check the version, migrate only when needed, and emit metrics tracking migrated sessions to monitor progress.

## 8. Proactive Migration and Handling Unreadable Sessions

For some changes, lazy migration is insufficient—for example, converting a large attribute or purging problematic legacy payloads. A proactive migration job may be needed, requiring clear knowledge of the repository and query APIs.

If the repository supports looking up sessions by ID or principal index, a job can process them in batches. Avoid scanning the entire Redis keyspace or manually editing internal structures without an API contract. A job should:

- Read a bounded batch of sessions.
- Inspect the schema version of each attribute.
- Convert data using a tested mapper.
- Save the session through `SessionRepository`.
- Record outcomes, errors, and retry counts.
- Be idempotent so reruns do not corrupt already-migrated data.

If a session cannot be deserialized, standard application migration code cannot always run because the object never instantiates. Options include:

1. Retaining old classes and compatible serializers long enough to read and migrate.
2. Writing a dedicated migration tool that reads the old format and writes the new format via the repository.
3. Flagging or deleting unrecoverable sessions according to an agreed policy.
4. Switching the session store namespace and requiring re-login if old data is low value or migration risk is too high.

Never catch deserialization errors and silently spawn a fresh session in all cases. That hides data corruption, drops carts, or wipes authentication state without observability. When sessions must be discarded, record metrics and log a correlation ID—never raw session IDs.

## 9. Choosing Stable DTOs for Sessions

Do not store full domain or framework object graphs in `HttpSession`. JPA entities, Hibernate proxies, service beans, request objects, connections, lambdas, or internal classes are tied to runtime structures and change rapidly.

Create dedicated DTOs for sessions:

~~~java
public class CheckoutSessionState implements Serializable {

    private static final long serialVersionUID = 1L;

    private int schemaVersion = 1;
    private String cartReference;
    private String currentStep;
    private String localeTag;
}
~~~

DTOs hold only the compact data needed to continue interaction. For instance, instead of storing an entire `Cart` entity with multiple JPA associations, store `cartReference` or a list of product codes. On the next request, the service loads fresh business data from the database.

Benefits:

- Minimal coupling to entities and framework internals.
- Easy schema version control.
- Reduced session size and serialization overhead.
- Simpler cross-version migrations.
- Avoids accidentally persisting sensitive data or stale state.

A stable DTO does not mean it never changes. It establishes a small, deliberate contract so changes can be managed via versioning and migrations.

## 10. Coordinating with TTL and Session Lifecycle

Sessions typically have an inactive timeout. TTL lets old sessions clear automatically, though TTL should not be treated as the sole migration strategy.

If a user stays active frequently, timeouts keep renewing. A session from months ago can survive if the user keeps visiting. Thus, when making an incompatible schema change, waiting for TTL expiry can take longer than anticipated.

Combine approaches:

- Support reading the old schema for a defined period.
- Perform lazy migration as sessions are accessed.
- Track the count of sessions still on the old schema.
- Set a support cutoff for legacy schema versions based on product policy.
- Proactively invalidate overly old sessions if compatibility cannot be maintained.
- When switching serializers or formats completely, consider a new namespace and forced re-authentication.

Redis/JDBC TTL governs session record lifetime—it does not guarantee every attribute transforms or disappears at one exact instant. Monitor both active session counts and remaining unmigrated records.

## 11. Changing Serializers and Namespaces

Switching serializers alters the storage contract. For example, an old version writes Java serialization while the new version reads JSON. The two formats cannot understand each other without a translation layer.

Before switching serializers, determine:

- Which serializer wrote existing session data.
- Whether the new serializer can read old data.
- Whether type metadata or class names are embedded in payloads.
- Whether old and new versions read/write concurrently during rollout.
- Whether data can be converted through an intermediate format.
- Maximum lifetime of legacy data.

Namespaces isolate data across applications or schema generations in Redis. Changing namespaces prevents the new version from misreading old-format payloads, though it also means old sessions are not found in the new namespace. This provides a clean cutover when requiring users to create new sessions or re-authenticate is acceptable.

Never change namespaces merely to dodge errors without communicating the impact. Assess active session counts, re-login experience, security policy, and rollback plans. If rolling back to the old version after the new version writes a new format, the old version may fail to read it; rollback must be part of compatibility planning from the outset.

## 12. Security When Deserializing Sessions

Session data typically carries authentication state and potentially personal information. The serializer therefore sits on a security boundary.

Key principles:

- Only the application and authorized components should have read/write access to the session store.
- Secure Redis/JDBC with authentication, network segmentation, and appropriate transport encryption.
- Avoid deserializing untrusted data with mechanisms that allow arbitrary class instantiation.
- If using Java serialization, restrict deserializable classes using filters suited to your JVM and library versions.
- If using JSON polymorphic typing, configure a type allowlist rather than enabling broad default typing.
- Never store passwords, private keys, long-lived access tokens, or unnecessary secrets in sessions.
- Never log session payloads or session IDs when troubleshooting errors.

When changing data structures, never relax deserialization policies just to make old data load. Write a controlled migration or retire old sessions per policy.

## 13. Cross-Version Compatibility Testing

Testing only the new version with brand-new sessions misses failures reading legacy data. You need fixtures generated by the previous version.

A useful test suite covers:

1. Creating sessions with representative attributes using the old version.
2. Storing payloads or session fixtures in a secure test environment.
3. Starting the new version with the same serializer/repository and reading the fixtures.
4. Verifying old fields map accurately and new fields receive valid defaults.
5. Running migration and re-saving sessions under the new schema.
6. Reading them back with the new version to confirm round-trip behavior.
7. Under a rolling strategy, verifying the old version receives no incompatible new data before being drained from traffic.
8. Testing class renames, field renames, type changes, nested objects, and enums if planned.
9. Testing corrupted payloads or unsupported schema versions.
10. Testing session expiration, invalidation, and logout after migration.

Store JSON or byte stream fixtures generated by previous builds in test resources. Do not hand-craft payloads if format depends on serializer internals; real fixtures yield far more reliable evidence.

Beyond unit tests, run an integration test with two instances or two application versions in staging. Create a session on the old instance, read it on the new instance, update it on the new instance, and test reading it back on the old instance during the compatibility phase. This catches mixed-version bugs early that unit tests miss.

## 14. Recommended Schema Upgrade Process

When changing a class stored in sessions, proceed sequentially:

1. **Inventory:** locate session attributes containing the modified class and identify the active repository/serializer.
2. **Assess compatibility:** classify the change as compatible, needing conversion, or unreadable.
3. **Design DTO/schema:** add versioning or create stable DTOs; define defaults and mappers for old data.
4. **Test fixtures:** read data written by the prior version with the new code.
5. **Deploy readers first:** ensure every running instance can read all supported schemas.
6. **Switch writers:** start writing the new schema only after incompatible old readers are gone.
7. **Migrate and observe:** convert lazily or in batches; track legacy session counts, deserialization errors, and migration rates.
8. **Contract:** drop support for legacy schemas once data has migrated or expired by policy.
9. **Prepare rollback:** confirm the rollback version can read newly written data, or prepare an explicit namespace/session-cut plan.

For major incompatible changes, creating a new session namespace and requiring re-authentication is often safest. For smaller changes, versioned DTOs and lazy migration usually preserve a smoother user experience.

## Conclusion

Changing session object structures alters a data contract that spans multiple application versions. Outcomes depend on the serializer, class metadata, schema, and session lifetime. Identify your actual serializer, use small stable DTOs, manage schema versions, write idempotent migrations, and apply expand-contract during rolling deployments. Test with real fixtures produced by the old version, monitor unmigrated sessions, and remove legacy schema support only when you are certain no instance or payload still relies on it.
