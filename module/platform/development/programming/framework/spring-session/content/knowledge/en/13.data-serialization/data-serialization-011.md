# Testing Reading Sessions Created by Older Application Versions

Spring Session sessions often outlive a single request and can span multiple application deployments. When a new version is released, the Redis or JDBC repository may still hold sessions written by the previous version. The new instance must be able to read that data if the user has not logged out and the session has not expired.

This problem is not merely about whether Java can serialize a class. A session can hold many kinds of attributes: application DTOs, Spring Security principals and `Authentication`, collections, enums, library-generated data, or types that changed between two releases. If the serializer, class name, field layout, or dependencies change, the first request after deployment can fail with deserialization errors.

This article explains how to test reading legacy sessions before releasing a new version. The focus is on generating test data from the actual old version, verifying serializers and attribute structures, testing rolling deployments, defining compatibility policies, and handling unreadable sessions safely.

## 1. Why Might Old Sessions Become Unreadable?

Sessions are stored in the repository as metadata and serialized attributes. Metadata such as ID, creation time, last accessed time, and max inactive interval is managed by Spring Session. Application attributes can contain Java objects or data converted by the configured serializer.

A new version can fail to read an old session because:

- An attribute's class changed package or fully qualified name.
- A field's data type changed, such as `String` to `UUID` or `int` to another type.
- Inheritance hierarchy, class name, or `serialVersionUID` is no longer compatible with Java serialization.
- An enum value stored in an old session was deleted or renamed.
- A Spring Security principal or `Authentication` class changed across dependency versions.
- The serializer was changed—for example, from Java serialization to JSON—while old data remains in the previous format.
- Jackson configuration or type metadata changed so old JSON no longer maps to the right type.
- The new version no longer includes a class or library required to decode an old attribute.
- An old instance and a new instance read/write sessions concurrently during a rolling deployment without understanding the same format.

For example, version 1 stores the attribute:

~~~java
public class CheckoutDraft implements Serializable {
    private String cartId;
    private String shippingCode;
}
~~~

Version 2 changes `shippingCode` to another type:

~~~java
public class CheckoutDraft implements Serializable {
    private String cartId;
    private ShippingMethod shippingCode;
}
~~~

If an old session holds a string like `"EXPRESS"`, the new version may fail to convert that value into `ShippingMethod`, depending on the serializer and how the class is serialized. Compiling cleanly does not prove previously persisted sessions can be read.

## 2. Distinguishing Compatibility of Repository, Serializer, and Attribute Classes

When investigating errors, separate the problem into distinct layers:

| Layer | What Must Be Compatible | Example Failure |
|---|---|---|
| Repository | Same lookup/save mechanism, matching schema/keyspace and namespace | New version queries a different Redis namespace or mismatched JDBC schema |
| Serializer | Byte or JSON format used to encode/decode attributes | Java-serialized bytes read by a JSON serializer |
| Data types | Classes, fields, enums, collections, and class relationships | Old class missing or field type changed |
| Framework/security | Types stored in session by Spring Security or libraries | `SecurityContext` or principal fails to deserialize |
| Session policy | TTL, cookies, session ID, and authentication rules | Cookie remains, yet session expired or was revoked |

A session read error can occur at any layer. Do not merely check that the repository connects to Redis/JDBC and conclude compatibility. The repository may locate the record while the serializer fails when decoding an attribute.

Conversely, a non-existent session ID is normally treated by the repository as session not found. That differs from a deserialization failure: the key may still exist, yet its contents cannot be converted into current objects.

## 3. Identifying Session Data That Truly Needs to Survive Deployment

Before writing tests, inventory the attributes that may exist in active sessions:

| Attribute | Source | Upgrade Importance | Behavior if Unreadable |
|---|---|---|---|
| `SPRING_SECURITY_CONTEXT` | Spring Security | Very high for logged-in sessions | Require re-authentication; never ignore error and grant access |
| `app.activeCartId` | Application | Recoverable from business data | Clear invalid reference or reload cart |
| `app.checkoutDraft` | Application | Depends on checkout flow | Convert format or prompt user to resume step |
| `app.uiLocale` | Application | Low | Fall back to default locale |
| `app.recentItems` | Application | Usually low | Re-initialize |
| Library-added attributes | Dependencies | Depends on library and version | Test with exact framework versions |

Avoid storing full JPA entities, proxy-bearing objects, or large object graphs in sessions. Those objects heighten compatibility risk whenever schemas, mappings, or dependencies change. Sessions should hold small, stable values like IDs, status codes, UI preferences, or deliberately designed DTOs.

For business data that must survive beyond deployment lifecycles, persist it in the business database and keep only reference IDs in the session. This minimizes the data that must be migrated during upgrades.

## 4. Java Serialization and Class Changes

If the serializer uses Java serialization, reading old data depends on the classes loaded in the new version and Java serialization's compatibility rules.

### serialVersionUID

A `Serializable` class can declare `serialVersionUID` explicitly:

~~~java
public class CheckoutDraft implements Serializable {

    private static final long serialVersionUID = 1L;

    private String cartId;
    private String shippingCode;
}
~~~

Declaring a stable `serialVersionUID` prevents Java from computing a new UID due to minor structural edits. However, keeping the same UID does not guarantee all changes are compatible. Changing a field type, class structure, or data semantics can still break deserialization or produce business-invalid objects.

Key principles:

- Adding a new field can be compatible; the new field normally receives its default value when reading an old stream if no custom conversion exists.
- Removing a field normally discards the old field's data, provided the application tolerates losing that information.
- Changing a field type can cause `InvalidClassException` or conversion errors.
- Renaming a class or package causes the class name in the stream to no longer match the new class.
- Changing a class hierarchy or enum must be tested with real payloads from the old version.
- Do not change `serialVersionUID` arbitrarily if you still want to read old streams; likewise, do not keep the UID mechanically when the new structure is incompatible.

Never treat compilation success as the sole criterion. Deserialize fixtures produced by the old artifact in tests running on the new version's classpath.

### readObject and readResolve

Java serialization provides hooks like `readObject` or `readResolve` to control object reading. They can assist with class-level migration, with caution:

- Hooks must handle missing fields or default values from old streams.
- Never execute network calls or database queries inside `readObject`.
- Never depend on Spring beans during deserialization.
- Validate object invariants after reading.
- Never use hooks to silently swallow invalid data and construct objects in an insecure state.

If migration requires calling services or querying business data, perform it after deserialization at the application layer, where dependencies and error handling are explicit.

## 5. JSON Serializers and Schema Evolution

Some applications choose JSON for observability, multi-language support, or reduced coupling to Java class names. JSON still requires compatibility rules.

Example stored DTO:

~~~json
{
  "schemaVersion": 1,
  "cartId": "cart-123",
  "shippingCode": "EXPRESS"
}
~~~

The new version might introduce nested structure:

~~~json
{
  "schemaVersion": 2,
  "cartId": "cart-123",
  "shipping": {
    "method": "EXPRESS"
  }
}
~~~

If the new version understands only `schemaVersion` 2, it may fail to read or misinterpret version 1 data. A solid strategy uses an explicit converter:

~~~java
CheckoutDraftV2 upgrade(CheckoutDraftV1 oldValue) {
    return new CheckoutDraftV2(
        oldValue.cartId(),
        ShippingMethod.fromLegacyCode(oldValue.shippingCode())
    );
}
~~~

This snippet shows explicit, testable conversion. Define behavior for unrecognized legacy codes: reject the draft, mark it for user confirmation, or require restarting the step.

When using Jackson:

- Decide explicitly how unknown and missing properties are handled.
- Set deliberate default values for new fields.
- Control enum values and property names.
- Avoid enabling broad polymorphic default typing on untrusted data.
- If type metadata is required, use a safe type allowlist and test with legacy payloads.
- Attach a schema version to long-lived DTOs.
- Never treat ignoring unknown properties as sufficient for business compatibility.

JSON that deserializes cleanly can still carry wrong semantics. For instance, if the old `shippingCode` field is ignored without conversion, the new object instantiates yet loses the shipping choice. Tests must verify both values and meaning after conversion.

## 6. Designing Session Attributes That Stay Stable Across Versions

Risk can be reduced by defining small, rarely changing session DTOs decoupled from business entities.

Example:

~~~java
public record ActiveCartReference(
        String cartId,
        int schemaVersion
) implements Serializable {
}
~~~

When using Java records or newer language types, confirm support across your serializer and Java/framework versions. With Java serialization, records must also be tested empirically; do not assume every record modification stays compatible.

Design guidelines:

- Store reference IDs instead of full business objects.
- Use `String` or scalar types with stable formats where suitable.
- Use stable status codes rather than enum ordinals.
- Avoid storing library objects whose lifecycle and versioning you do not control.
- Namespace attribute names such as `app.checkoutDraft`.
- If migration is needed, version the attribute name or payload.
- Keep conversion logic in a dedicated mapper class and test it against legacy fixtures.

Never persist enum ordinals as durable data. If enum order changes, the same integer takes on a different meaning. Store names or stable codes, paired with rules mapping legacy values.

## 7. Testing with Fixtures Created by the Old Version

One of the most reliable methods is preserving session fixtures created by the actual old artifact. Fixtures must reflect real output from that version's serializer and dependencies.

Two common approaches exist:

### Approach A: Running Two Application Versions Sequentially

1. Start the old version with a dedicated test Redis/JDBC store.
2. Create a session via the login flow or test API.
3. Save attributes representative of production data, using synthetic values.
4. Record the session ID and keep data intact in the store.
5. Stop the old version.
6. Start the new version against the same repository, namespace/schema, and compatible serializer.
7. Send a request with the old cookie/session ID or invoke repository `findById`.
8. Verify the session and critical attributes read accurately.

This tests both writing on the old version and reading on the new version, including framework, serializer, and repository behavior.

### Approach B: Saving Serialized Fixtures

The old version can output byte or JSON fixtures representing session attributes. Fixtures are stored in test resources alongside provenance metadata:

~~~text
src/test/resources/session-fixtures/
  release-1.8/
    checkout-draft.bin
    fixture-metadata.json
~~~

Fixture metadata should record:

- Application version that generated the fixture.
- Java version.
- Spring Session and Spring Security versions.
- Serializer and relevant configuration.
- Stored class/attribute names.
- Test purpose and schema version.
- Confirmation that data is synthetic or stripped of personal info.

Never take production cookies/session IDs or real user data and commit them to the repository. Fixtures must use synthetic IDs and synthetic data without real tokens, passwords, personal data, or production `SecurityContext` payloads.

Serialized fixtures must be produced by the real old artifact. Constructing objects with new classes and serializing them only tests the new version reading its own output—it does not prove backward compatibility.

## 8. Testing the Repository with Legacy Sessions

With Spring Session Redis, test the repository using the same test Redis instance and namespace. With JDBC, use the application's matching session schema and tables.

Conceptual test:

~~~java
@Test
void readsSessionWrittenByPreviousRelease() {
    String sessionId = legacyFixtureLoader.loadIntoTestRepository();

    Session session = repository.findById(sessionId);

    assertThat(session).isNotNull();
    assertThat(session.getAttribute("app.activeCartId"))
            .isEqualTo("cart-123");
}
~~~

This is a conceptual example; loading fixtures depends on serializer and repository. With Redis, fixtures can be seeded by the old version or a test utility running the old serializer. With JDBC, fixtures must match the old version's schema and attribute serialization.

Do not merely assert that the session is non-null. Verify:

- Required security attributes read cleanly and have the expected types.
- The principal retains the expected name and authorities.
- Reference IDs remain valid against test business data.
- Enum/status code values map accurately.
- New fields receive proper defaults.
- Removed fields do not break logic.
- TTL and `lastAccessedTime` remain valid.
- The session can be updated and re-saved by the new version.

If the new version reads a session cleanly yet the next save corrupts data for older nodes, rolling deployment is still unsafe. Test both reading and writing while both versions run together.

## 9. Testing Legacy Spring Security and Principals

Authenticated sessions normally carry `SecurityContext`. Contents may include `Authentication`, principal, authorities, and authentication details. These classes can change when upgrading Spring Security or application principal classes.

A test suite should verify:

1. The old version creates a session upon login.
2. The session holds `SecurityContext` matching the active configuration.
3. The new version reads the session and identifies the principal accurately.
4. Authorities remain interpreted accurately.
5. Protected requests still enforce authentication as expected.
6. Logout and invalidation work on legacy sessions.
7. If the principal class changed, migration or forced re-login executes deliberately.

Do not check only that `SecurityContext` deserializes. Verify effective permissions after reading. An `Authentication` might deserialize without error while authorities are missing or malformed, causing severe authorization defects.

If the principal is a custom class, keep its serialization layout stable or adopt a small principal DTO with stable identifiers. Avoid placing entire user entities into the principal unnecessarily.

## 10. Rolling Deployments: Testing Both Read and Write Directions

During rolling deployments, old nodes and new nodes serve traffic concurrently for a window. Testing only the new version reading old data is therefore insufficient.

Evaluate the matrix:

| Writer | Reader | Goal |
|---|---|---|
| Old version | New version | Mandatory if old sessions survive deployment |
| New version | New version | Mandatory for normal operation |
| New version | Old version | Required if old nodes still serve during rolling window |
| Old version | Old version | Ensures rollback keeps working during the allowed window |

An expand-contract process is usually safer:

**Phase 1 — Expand reader:** release a version capable of reading both old and new formats, while still writing the old format compatible with remaining nodes.

**Phase 2 — Drain old nodes:** wait until old nodes leave the load balancer and no request can write sessions in the old format.

**Phase 3 — Switch writer:** enable writing the new format once every active node can read the new format.

**Phase 4 — Contract:** after old sessions expire by TTL or are migrated, remove legacy-format reading code in a later release.

Never deploy a version writing a new format while old nodes remain active if old nodes cannot read the new data. A request can write a session on a new node and the next request route to an old node, causing errors.

### Rollback Must Also Be Planned

If the new version has written session data in the new format, rolling back to the old version may render those sessions unreadable. Before releasing, decide:

- Does rollback need to preserve current sessions?
- Can the old version read data written by the new version?
- Can the writer temporarily remain on the old format?
- If compatibility is impossible, is requiring users to re-login after rollback acceptable?

Rolling back application binaries does not roll back session payloads already written into Redis/JDBC.

## 11. Changing Serializers and Namespaces

Switching serializers changes the storage format. For instance, the old version uses Java serialization while the new version switches to JSON. If old data remains, the new serializer cannot read old bytes.

Three common strategies apply:

| Strategy | Description | When Appropriate |
|---|---|---|
| Keep old serializer | Leave session format unchanged | When preserving sessions across upgrades without format change |
| Read two formats, write new format only after rollout | Transitional serializer accepts old and new data | When a clear migration plan exists and both formats are controlled |
| Use a new namespace | Separate keyspace and require fresh sessions | When revoking old sessions is acceptable or compatibility is impossible |

If you change namespaces, the new repository will not find sessions in the old keyspace. This can serve as an intentional session cutover, though it usually forces users to log in again. A new namespace does not automatically convert old data.

If using a transitional serializer, check a format marker or schema version to pick the decoder. Never arbitrarily try deserializing with every serializer in sequence; that masks data corruption, creates non-deterministic behavior, and widens the attack surface.

## 12. When Old Sessions Cannot Be Read

Do not silently turn every deserialization failure into an anonymous session. Distinguish:

- Non-existent or expired session: repository finds no valid session.
- Session exists but an attribute fails to read: data/serializer error.
- Repository unreachable: infrastructure error.
- Session reads cleanly yet referenced business data is missing: business state or stale-reference error.

Handling policy depends on the attribute type:

| Failing Attribute | Possible Action |
|---|---|
| Locale or UI preference | Drop attribute and use default |
| Recent items list | Re-initialize if non-critical |
| Cart referenced by ID | Reload from business source or ask user to re-select |
| Checkout draft | Convert cleanly or ask user to restart |
| `SecurityContext`/`Authentication` | Do not grant access; require re-authentication per policy |
| Tokens or credentials | Revoke/re-login per security policy; never auto-recover from corrupted data |

If deserializing the entire session fails inside the repository, the app may not be able to inspect individual attributes. Never catch a broad exception in a filter and proceed as anonymous if doing so masks Redis/JDBC outages or subverts security flows. Let errors be recorded clearly, return appropriate responses, and run a defined procedure to revoke broken sessions.

If deciding to delete a broken session, identify the exact session ID and delete only that session via the repository API after distinguishing transient infrastructure errors. Never run wildcard key deletions to clear bulk deserialization errors.

## 13. What Cases Should a Compatibility Test Suite Cover?

A pre-release test matrix can include:

| Test Case | Input Data | What to Verify |
|---|---|---|
| Minimal legacy session | Only metadata and one simple attribute | New repository locates and reads it |
| Full legacy session | Typical production attributes | All critical attributes deserialize accurately |
| Legacy `SecurityContext` | Authentication/principal from previous version | Principal and authorities restore accurately |
| Added field | Old payload lacking new field | New default is valid |
| Removed field | Old payload with obsolete field | Causes no error or business bug |
| Changed enum | Payload containing legacy enum code | Legacy value maps cleanly |
| Package-moved class | Payload referencing old class name | Deliberate migration or fallback |
| Changed serializer | Bytes/JSON in old format | Transitional reader handles cleanly or rejects deterministically |
| Expired session | Legacy data past TTL | Expired session is not restored |
| Logged-out session | Deleted legacy ID | Request is no longer authenticated |
| Rolling deployment | Old and new nodes reading/writing concurrently | No node writes a format another cannot read |
| Rollback | Old version reading data written post-upgrade | Rollback continues or forces re-login as planned |

Beyond data-layer tests, test through the HTTP filter chain. A test invoking only `ObjectMapper` or `ObjectInputStream` does not prove Spring Session's repository and Spring Security can read live sessions.

## 14. Example Two-Version Test Using a Redis Test Store

An integration test workflow can be organized as follows:

~~~text
1. Start a Redis test container with a dedicated namespace.
2. Run the helper or artifact of the old release.
3. Log in with a test principal and create a session.
4. Save the session ID along with fixture metadata.
5. Stop the old helper while keeping Redis intact.
6. Start the new application version with the same Redis/namespace.
7. Send a request with the old session cookie.
8. Verify principal, authorities, and application attributes.
9. Update an attribute with the new version.
10. If rollback is supported, run the old reader and confirm the format remains readable.
11. Tear down the test store after completion.
~~~

Sample HTTP test:

~~~java
mockMvc.perform(get("/account")
        .cookie(new Cookie("SESSION", legacySessionId)))
    .andExpect(status().isOk())
    .andExpect(authenticated().withUsername("test-user"));
~~~

This snippet only illustrates sending an old cookie through the filter chain. The test requires an application configured with Spring Session, a real test repository, and an appropriately protected endpoint. Using `MockHttpSession` directly bypasses Redis/JDBC deserialization and fails to prove legacy data compatibility.

With JDBC, the workflow is similar, preserving the session schema and attribute data created by the old version. If the schema changes, test schema migration separately from attribute data migration.

## 15. Automating Pre-Release Checks

Retain fixtures for major releases and execute them as part of your upgrade test pipeline:

- Each release can generate representative session fixtures.
- The new release's pipeline runs tests reading all fixtures still within the support window.
- Test both serializers and HTTP authentication flows.
- Verify logs contain no session IDs or credentials.
- Set a failure gate: unreadable critical fixtures block release or require an explicit session-revocation decision.
- Record fixture version and serializer metadata so it is clear what data is tested.
- Retire old fixtures once maximum session lifetimes pass and support policy no longer requires reading them.

You do not need fixtures for every commit. Select release milestones that alter serializers, principal classes, Spring Security, Java, or session attribute structures. The more realistic the fixtures, the more valuable the tests.

## 16. Safe Upgrade Checklist

Before deploying a new version, verify:

- Session attributes that may still exist from the prior release are inventoried.
- The old version's actual serializer and dependencies are known.
- Fixtures generated by the old artifact exist, not just fixtures created by new classes.
- Java serialization UIDs, class names, field types, and enums are checked.
- JSON schemas, type metadata, and default values are checked.
- Legacy `SecurityContext`, principals, and authorities are tested.
- Reading legacy sessions is tested through the repository and HTTP filter chain.
- Writing new data and reading it back—plus cross-reading between old/new nodes in rolling deployments—are tested.
- Whether rollback can read new session data or requires forced re-login is decided.
- A policy for broken sessions is defined: recover, drop non-critical attributes, prompt re-authentication, or revoke.
- Metrics/logs exist to distinguish missing sessions, deserialization failures, and repository outages.
- No real user data is used in fixtures and no session IDs are logged.

An old session stays readable only when the repository, serializer, attribute classes, and framework all agree on the stored format. Test with payloads genuinely created by the old version, verify both business data and security authorities, and rehearse mixed-version rolling windows and rollbacks. When compatibility cannot be preserved, pick an intentional moment to revoke sessions and prompt re-authentication instead of letting deserialization errors surface randomly in production.

## References

- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Java Object Serialization Specification](https://docs.oracle.com/en/java/javase/21/docs/specs/serialization/)
- [Jackson Databind — Deserialization Features](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/DeserializationFeature.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
