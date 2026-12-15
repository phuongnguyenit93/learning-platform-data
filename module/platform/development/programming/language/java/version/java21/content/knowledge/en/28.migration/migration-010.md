# Preserving Data Contracts, Serialization, and System Interoperability Compatibility

When upgrading an application to Java 21, clean compilation and successful JVM startup are not enough to declare the migration safe. The application must still read data persisted by previous versions, exchange valid formats with other services, and maintain contracts relied upon by consumers. Risks frequently lie in `serialVersionUID`, class model changes, the UTF-8 default charset since JDK 18, serialization libraries reflecting into JDK internals, and how systems handle new fields or unknown values.

A key principle is decoupling external data contracts from internal Java class structures. For inter-service communication or long-term persistence, prefer schema-based formats with explicit versioning rules such as JSON with schemas, Protocol Buffers, or Avro. Use Java Object Serialization only within controlled boundaries with a compatibility plan and deserialization filtering policies.

## 1. Identifying Compatibility Layers to Protect

A JDK upgrade can impact multiple distinct contracts. Do not lump them all into a single "application starts" check.

| Compatibility Layer | Question to Answer | Example Verification |
|---|---|---|
| Binary/API compatibility | Are classes and methods depended upon by compiled code still accessible? | Run application and libraries on JDK 21; check for linkage errors |
| Serialized-data compatibility | Can the new version read files/blobs written by previous versions? | Read serialization fixtures created by prior releases |
| Wire-contract compatibility | Do producers and consumers on different versions understand the same messages? | Test old producer -> new consumer and new producer -> old consumer |
| Text/encoding compatibility | Are bytes decoded into the right characters across all environments? | Test UTF-8, config files, CSVs, logs, and text messages |
| Semantic compatibility | Do null values, missing fields, new enums, timestamps, and decimals preserve the same meaning? | Contract tests and boundary data tests |
| Security compatibility | Do serializers, parsers, and deserializers work under new module and filter policies? | Test filters, reflective permissions, and malformed payloads |

Binary compatibility of Java classes does not equal compatibility of serialized data. A class may compile fine yet fail to read legacy blobs; conversely, a JSON payload may parse validly while a new consumer misinterprets it due to changed defaults or timezones.

## 2. Keeping Data Contracts Independent of Java Classes

Java classes are implementation details. Class names, packages, fields, and object layouts may evolve during refactoring; contracts exchanged with other services must remain more stable.

Example of a JSON event with an explicit schema version:

```json
{
  "schemaVersion": 2,
  "eventType": "order.created",
  "eventId": "evt-7f31",
  "occurredAt": "2026-11-16T09:30:00Z",
  "orderId": "ORD-1042",
  "currency": "VND",
  "total": "125000.00"
}
```

Fields in the message represent contract names and types. They do not need to match Java class or field names. The application can map messages to separate DTOs, records, or domain models.

A solid contract clearly defines:

- Field names, data types, units, and business meaning.
- Required fields, optional fields, and defaults when fields are absent.
- Differences between an absent field, a `null` value, and an empty value.
- How consumers handle unknown fields and new enum values.
- Formats for timestamps, timezones, decimals, and encodings.
- Versioning rules, deprecation windows for old versions, and field removal procedures.

Do not use Java class names as message discriminators unless a protocol is specifically designed for it. Do not allow internal package moves or class renames to accidentally become wire contract changes.

## 3. Evolving Schemas Compatibly

With JSON, Avro, Protocol Buffers, or schema-governed formats, additive changes are usually safer to roll out than breaking changes. However, a new field is truly compatible only when both producer and consumer have explicit handling rules.

| Change | Risk | Handling Strategy |
|---|---|---|
| Add optional field | Older consumers may reject unknown fields | Configure consumers per schema to ignore unknown fields or upgrade consumers first |
| Add required field | Older consumers omit it; older producers fail to supply it | Provide compatible defaults or deploy in multiple stages |
| Rename field | Old and new consumers expect different names | During transition, read both old and new names; stop writing the old name only after consumers upgrade |
| Remove field | Older consumers still depend on it | Deprecate first, measure usage, then remove after a compatibility window |
| Change field type | May cause data loss or parse failures | Add a new field with a new name/version and migrate in a controlled manner |
| Add enum value | Older consumers may fail on unknown values | Design an unknown/other branch or keep extensible string codes |
| Change field meaning while keeping the same name | Payloads still parse but business logic breaks | Introduce a new field/version and document semantics clearly |

A rolling deployment is usually safer when consumers are upgraded first: new consumers can read both old and new payloads; producers are upgraded afterward to emit new fields. Remove legacy fields only once no consumer depends on them.

### Distinguishing Missing, Null, and Empty

These three states are not necessarily equivalent:

```json
{}
```

```json
{ "note": null }
```

```json
{ "note": "" }
```

They can respectively mean "producer did not send the field", "producer knows no value exists", and "a value exists and is empty." Contracts must define their meanings, and consumers should not collapse all three states if business logic distinguishes them.

### Enums Need a Strategy for New Values

If consumers map every string directly to a Java `enum`, a new enum value can break deserialization. For extensible protocols, retain the raw value as a string in DTOs and map known values to internal enums, routing unknown values to an explicit handling branch.

Do not default unknown values to a safe business state. For example, a payment consumer should not interpret an unknown status as `SUCCESS` or automatically proceed with a transaction. The unknown branch must enforce an explicit business decision: reject, quarantine, log, or route to manual handling.

## 4. Java Object Serialization and serialVersionUID

`Serializable` allows Java to write object graphs to a serialization stream and reconstruct them later. The runtime uses `serialVersionUID` (SUID) to verify whether the writing class and reading class are serialization-compatible.

For ordinary classes implementing `Serializable`, declare an explicit SUID:

```java
import java.io.Serial;
import java.io.Serializable;

final class CustomerSnapshot implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private String customerId;
    private String displayName;
}
```

If omitted, the JVM computes a default SUID from numerous class details such as name, interfaces, fields, methods, and constructors. Structural edits or compiler differences can alter the computed value and trigger `InvalidClassException` when reading old streams.

An explicit SUID keeps the serialization version identifier stable; it does not make arbitrary class changes compatible. Changing field types, hierarchy positions, or custom serialization formats can still render streams unreadable even with an identical SUID.

### Common Field Changes

| Class Change | New Class Reading Old Stream | Old Class Reading New Stream |
|---|---|---|
| Add instance field | New field gets its type's default value if absent in stream | Old class ignores the extra field in the stream |
| Remove instance field | Old field data in stream is discarded | Field expected by old class gets a default value because new stream omits it |
| Change primitive field type | Can be incompatible with the type recorded in the stream | Can be incompatible in the reverse direction |
| Change `static`/`transient` affecting serialized fields | May lose data or receive defaults | May lose data or receive defaults |
| Change class position in hierarchy | May cause stream structure mismatch | May cause stream structure mismatch |

Compatibility is directional. When storing long-lived blobs or performing rolling upgrades, test both old writer -> new reader and new writer -> old reader if both directions must work. Never assume "adding a field is always safe" without checking default values and object invariants.

If a new field requires a value other than default `null`, `0`, or `false`, compatibility recovery logic in `readObject` may be needed for normal classes. That logic must be tested against streams from every supported release.

## 5. Considerations When Using Records as Serializable Types

Records have distinct serialization semantics. A record can implement `Serializable`, and object reconstruction invokes the canonical constructor after components are read. Consequently, constructor validation still executes during deserialization.

```java
import java.io.Serializable;

record PaymentSnapshot(String paymentId, long amountMinorUnits)
        implements Serializable {

    PaymentSnapshot {
        if (paymentId == null || paymentId.isBlank()) {
            throw new IllegalArgumentException("paymentId is required");
        }
        if (amountMinorUnits < 0) {
            throw new IllegalArgumentException("amountMinorUnits must be non-negative");
        }
    }
}
```

Key considerations when records are serialized data:

- A record's default SUID is `0L`; the requirement that SUIDs match on both sides is waived for records under the serialization specification.
- Components are restored via the canonical constructor.
- New components absent in older streams receive their type's default value before being passed to the canonical constructor.
- Custom `writeObject`, `readObject`, `readObjectNoData`, `writeExternal`, and `readExternal` methods on records are ignored during serialization.
- `writeReplace` and `readResolve` can still be used under record serialization rules.

If the canonical constructor rejects data during reconstruction, deserialization fails with `InvalidObjectException`. Adding new invariants to a record can therefore invalidate legacy payloads; test historical fixtures before deploying.

Converting a legacy DTO class into a record can alter object reconstruction, invariants, and component layouts. If records are stored in long-lived files or messages, test against fixtures written by older releases; do not test only round-trips within the same build.

## 6. Protecting Java Deserialization with ObjectInputFilter

Deserializing untrusted data is inherently dangerous. Object graphs can contain unexpected classes, deeply nested structures, massive reference counts, or huge arrays. Never call `ObjectInputStream.readObject()` directly on data from clients, message brokers, or uncontrolled files.

Java 21 provides `ObjectInputFilter` to constrain permitted classes and object-graph bounds. Filters can be configured per stream:

```java
import java.io.ObjectInputFilter;
import java.io.InvalidObjectException;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.InputStream;
import java.util.Set;

static PaymentSnapshot readSnapshot(InputStream source)
        throws IOException, ClassNotFoundException {
    Set<Class<?>> allowed = Set.of(
            PaymentSnapshot.class,
            String.class
    );

    ObjectInputFilter filter = info -> {
        if (info.depth() > 20
                || info.references() > 10_000
                || info.streamBytes() > 1_000_000
                || info.arrayLength() > 100_000) {
            return ObjectInputFilter.Status.REJECTED;
        }

        Class<?> type = info.serialClass();
        if (type == null) {
            return ObjectInputFilter.Status.UNDECIDED;
        }

        return allowed.contains(type)
                ? ObjectInputFilter.Status.ALLOWED
                : ObjectInputFilter.Status.REJECTED;
    };

    try (ObjectInputStream input = new ObjectInputStream(source)) {
        input.setObjectInputFilter(filter);
        Object value = input.readObject();
        if (value instanceof PaymentSnapshot snapshot) {
            return snapshot;
        }
        throw new InvalidObjectException("Unexpected root object type");
    }
}
```

The class list in the example is an illustrative allowlist for a small object graph; real applications must list every required type, including component types, superclasses, and arrays if present in payloads. Do not widen an allowlist to the entire classpath merely to make an arbitrary payload readable.

Filters constrain classes and object-graph structure; they do not replace business data validation after reconstruction. After `readObject()`, still validate ranges, string lengths, states, ownership, and data invariants.

### JVM-Wide and Context-Specific Filters

For applications with multiple deserialization paths, configure a JVM-wide filter via `jdk.serialFilter` or `ObjectInputFilter.Config.setSerialFilter(...)`. JDK 17+ also provides context-specific filter factories under JEP 415; applications can select or combine filters per `ObjectInputStream` based on call path, module, class loader, or defined context.

Tailor policies to each use case. Overly permissive filters reduce protection; overly narrow filters can break valid payloads after library upgrades. Test filters with valid fixtures, malformed payloads, and oversized object graphs.

## 7. Preferring Schema-Based Formats for Inter-System Communication

Java Object Serialization binds data to Java class descriptors and rules. It is not a language-independent wire contract. When producers and consumers are written in different languages, or when data must persist across multiple application generations, schema-based formats are easier to govern.

| Need | Approach |
|---|---|
| Inter-service HTTP APIs | JSON with OpenAPI/JSON Schema or equivalent API contracts |
| Events/messages with evolving schemas | Avro or Protocol Buffers with checked compatibility rules |
| Cross-language data interchange files | Public formats with explicitly defined schemas, versions, and encodings |
| Short-lived internal object storage within one app | Java serialization only with clear justification, filters, and version tests |
| Clearable and rebuildable caches | Prefer cache formats with explicit versions/key namespaces; avoid long-lived Java serialization blobs unless needed |

No format guarantees compatibility automatically. JSON can still break consumers if fields, types, or semantics change. Schema registries do not replace contract tests either. What matters is keeping contracts independent of Java classes and enforcing compatibility checks in CI.

## 8. Checking UTF-8 When Upgrading from JDK 17 or Earlier

Since JDK 18, UTF-8 is the default charset of Java SE APIs across all operating systems. In JDK 17 and earlier, the default charset depended on the OS and locale; for instance, Windows could use code pages such as `windows-1252` or `windows-31j`.

If an application uses constructors without specifying a charset, the same file can decode into different characters after a JDK upgrade. APIs to audit include `FileReader`, `FileWriter`, `InputStreamReader`, `OutputStreamWriter`, `Scanner`, and `Formatter` when calling constructors relying on the default charset.

For files or protocols with defined encodings, specify the charset right at the boundary:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUtf8(Path path) throws IOException {
    return Files.readString(path, StandardCharsets.UTF_8);
}

static void writeUtf8(Path path, String content) throws IOException {
    Files.writeString(path, content, StandardCharsets.UTF_8);
}
```

For byte streams:

```java
Reader reader = new InputStreamReader(inputStream, StandardCharsets.UTF_8);
Writer writer = new OutputStreamWriter(outputStream, StandardCharsets.UTF_8);
byte[] payload = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(payload, StandardCharsets.UTF_8);
```

Do not rely on `Charset.defaultCharset()` to define wire formats. Default charset is a runtime setting; protocol encoding must be part of the contract.

### Console Does Not Use the Default Charset Like File APIs

`System.out` and `System.err` use the console charset, which is not necessarily `Charset.defaultCharset()`. When diagnosing encoding issues, distinguish file/protocol bytes from terminal display rendering. A garbled terminal display does not prove data was written incorrectly.

### Special Note on Properties

JEP 400 did not alter the dedicated encoding rules of `Properties`:

- `Properties.load(InputStream)` and `store(OutputStream, ...)` use ISO-8859-1 with Unicode escapes per API contract.
- `Properties.load(Reader)` and `store(Writer, ...)` operate on character streams; the Reader/Writer determines the charset.
- `loadFromXML` and `storeToXML` support UTF-8 and UTF-16 per API specification.

If an application's `.properties` files are defined as UTF-8, construct explicit Readers/Writers:

```java
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties properties = new Properties();

try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    properties.load(reader);
}

try (Writer writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    properties.store(writer, "Application settings");
}
```

Do not switch from `load(InputStream)` to `load(Reader)` or vice versa without verifying the actual encoding of existing files. Preserve compatibility with legacy config files or perform a verified one-time conversion.

## 9. Keeping Timestamps, Locales, and Numbers Stable on the Wire

Some migration bugs stem not from serializers, but from applications using display-oriented formatting for machine communication data.

### Timestamps and Timezones

Do not send `LocalDateTime` when consumers need an absolute instant without timezone context. Use an instant with an explicit offset, typically normalized to UTC:

```java
import java.time.Instant;
import java.time.format.DateTimeFormatter;

Instant occurredAt = Instant.now();
String wireValue = DateTimeFormatter.ISO_INSTANT.format(occurredAt);
```

Example wire value: `2026-11-16T09:30:00Z`. If business logic requires local wall-clock time, transmit region/offset per contract; never depend on the server's default timezone.

### Locale and Number Formatting

Do not serialize outputs of `NumberFormat` or `DateTimeFormatter` formatted with a server locale as machine-parseable values. Decimal separators, grouping separators, month names, and currency displays can vary with JDK locale data. Use well-defined machine-readable types and formats, such as schema decimals or ISO-8601 strings for timestamps.

For monetary values, specify currency codes and scale/rounding rules. If using JSON numbers, verify whether consumers preserve decimal precision; some runtimes convert numbers into binary floating point. You can use schema-defined decimal strings or a decimal representation explicitly supported on both sides.

## 10. Serializer Libraries and Strong Encapsulation

JDK 17 and later strongly encapsulate many internal APIs. Older serializer, ORM, or mapper libraries may use reflection to access private fields or methods of `java.*` and throw `InaccessibleObjectException` on Java 21.

When upgrading an application:

1. Update serializers, ORMs, HTTP frameworks, JDBC drivers, and message clients to JDK 21-compatible versions.
2. Inspect stack traces to identify which library attempts reflective access and into which package.
3. Prefer public APIs, constructors, accessors, or extension hooks supported by the library.
4. If `--add-opens` is needed transitionally, open only the exact module/package to the exact target module and record the dependency to remove.
5. Do not rely on `--illegal-access`; it no longer restores legacy reflection access on JDK 17+.

Example syntax for a specific package; consider this only after pinpointing the exact library and package requiring access:

```bash
java \
  --add-opens java.base/java.util=ALL-UNNAMED \
  -jar application.jar
```

This is a syntax example, not a default option to add to every application. `ALL-UNNAMED` opens the package to all classpath code, making its scope quite broad; if the library lives in a named module, specify that target module. The long-term fix is upgrading the library so it no longer accesses JDK internals.

Run `jdeps -jdkinternals` on application artifacts and internal libraries to catch references to JDK internal APIs. Static analysis does not find every reflective access, so integration tests and runtime log inspection remain necessary.

## 11. Testing Compatibility Before and After Upgrading the JDK

A migration test suite should retain real payloads from currently running versions rather than generating new fixtures solely with new classes.

| Test | Objective |
|---|---|
| Old writer -> new reader | Java 21 release reads files/blobs written by old release |
| New writer -> old reader | Old consumers read new payloads during rolling deployment if backward compatibility is required |
| Old producer -> new consumer | New consumers still process legacy events |
| New producer -> old consumer | New producers do not break old consumers during transition |
| Missing optional field | Defaults and invariants apply properly |
| Unknown field/enum value | Consumer ignores, preserves, or rejects per business rules |
| Null, empty, and malformed data | Validation does not confuse states or fail uncontrollably |
| Non-ASCII UTF-8 | Vietnamese text, supplementary characters, and multilingual data stay intact |
| Deserialization filter | Valid payloads load; disallowed classes and object graphs are rejected |
| Library reflection | Serializers/mappers run on JDK 21 without unnecessary broad access grants |

### Using Golden Fixtures from Legacy Versions

Archive sample payloads produced by every supported release. In new tests, read those files using current code and verify business data after reconstruction. Do not regenerate all fixtures with new classes in the same test run, as that only proves same-version round-tripping.

For wire contracts, store sample JSON/Avro/Protobuf fixtures in test repositories or run contract tests between producers and consumers. Every schema change should pass compatibility checks before deployment.

## 12. Rollout Process When Producers and Consumers Upgrade Separately

Distributed systems usually cannot upgrade every service simultaneously. The expand-and-contract workflow reduces risk:

1. **Expand consumer:** deploy new consumers capable of reading both old and new payloads while producers do not yet emit new fields.
2. **Expand schema:** add optional fields or new versions per schema registry/API contracts without removing old fields.
3. **Expand producer:** deploy producers emitting new fields after all required consumers support them.
4. **Observe:** monitor parse errors, unknown values, retries, dead-letter queues, and metrics per schema version.
5. **Contract:** remove legacy fields only after confirming no consumers or persisted records depend on them.

Apply the same principle to databases: add nullable columns or columns with compatible defaults first; deploy code reading/writing both if needed; backfill data; and drop legacy columns only once all application versions stop using them.

Do not use a Java 21 deployment to simultaneously alter schemas, swap serializers, change timezones, and migrate database layouts unless strictly necessary. Isolating changes makes root-cause analysis clear when contract tests or production behavior fail.

## 13. Data and Integration Migration Checklist

1. Inventory every place the application reads/writes data: files, database blobs, caches, HTTP, message brokers, and RPCs.
2. Identify format, schema version, charset, timezone, and owner for each contract.
3. Archive fixtures from older versions; test old writer -> new reader and reverse direction where required.
4. For Java serialization, verify `serialVersionUID`, field types, class hierarchies, custom serialization, and record semantics.
5. Never deserialize untrusted data; configure `ObjectInputFilter` per use case and object-graph bounds.
6. Prefer schema-based formats for inter-service messaging or long-term storage.
7. Define rules for optional/required fields, missing/null/empty, unknown enums, and schema evolution.
8. Specify UTF-8 or the protocol's charset at every boundary; verify `Properties.load(InputStream)` separately.
9. Standardize timestamps, timezones, locales, currencies, and decimal precision in wire formats.
10. Upgrade serializers, ORMs, JDBC drivers, and client libraries for Java 21; check strong encapsulation.
11. Run `jdeps -jdkinternals` and integration tests; remember dynamic reflection may not appear in `jdeps` output.
12. Deploy consumers before producers when rolling compatibility is needed; remove old fields only after dependencies expire.
13. Monitor parse errors, `InvalidClassException`, `InaccessibleObjectException`, encoding mismatches, and dead-letter queues after rollout.

## Official References

- [Oracle Java SE 21 Migration Guide — Preparing for Migration](https://docs.oracle.com/en/java/javase/21/migrate/preparing-migration.html)
- [Oracle Java SE 21 Migration Guide — Strong Encapsulation](https://docs.oracle.com/en/java/javase/21/migrate/migrating-jdk-8-later-jdk-releases.html)
- [Java Object Serialization Specification — Versioning of Serializable Objects](https://docs.oracle.com/en/java/javase/21/docs/specs/serialization/version.html)
- [Java Object Serialization Specification — Serialization of Records](https://docs.oracle.com/en/java/javase/21/docs/specs/serialization/serial-arch.html)
- [Java SE 21 API — Serializable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Serializable.html)
- [Java SE 21 API — ObjectInputFilter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/ObjectInputFilter.html)
- [OpenJDK JEP 290 — Filter Incoming Serialization Data](https://openjdk.org/jeps/290)
- [OpenJDK JEP 415 — Context-Specific Deserialization Filters](https://openjdk.org/jeps/415)
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400)
- [Java SE 21 API — Properties](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Properties.html)
