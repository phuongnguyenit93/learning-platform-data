# Diagnosing Incorrect Serialization Declarations with JFR When Maintaining Compatibility with Existing Data

> Updated November 29, 2026 for JDK 27. The JFR Deserialization Event (`jdk.Deserialization`) has existed since Java 17 and works in JDK 27 without preview or incubator flags. The Serialization Filter API (`ObjectInputFilter`) has been stable since Java 9. Filtering is not enabled by default: applications must configure it explicitly. This guide uses JFR to observe deserialization activity and serial filters to restrict classes and object-graph complexity; the two mechanisms serve different purposes.

When an application must read files, caches, messages, or Java Serialization records created years ago, class changes can trigger `InvalidClassException`, `ClassNotFoundException`, `StreamCorruptedException`, or validation errors. At the same time, broadening an allow-list to read legacy data can widen the deserialization attack surface.

JFR helps answer questions such as: which classes is the process deserializing, is a filter configured, did the filter allow or reject a class, how deep is the object graph, and how many bytes has the stream read. These insights help pinpoint root causes without logging object contents or byte streams. However, JFR does not determine historical `serialVersionUID` values, verify field correctness, or replace compatibility testing.

## 1. Distinguishing JFR Diagnostics from Serial Filter Protection

Both mechanisms are typically used together, yet neither replaces the other:

| Mechanism | Role | Questions Answered |
| --- | --- | --- |
| JFR `jdk.Deserialization` | Observes runtime deserialization activity | Which classes are read? Is a filter configured? Is the decision `ALLOWED` or `REJECTED`? How deep and large is the graph? |
| `ObjectInputFilter` | Controls classes and object-graph resources before objects are accepted | Is this class in the allowed set? Do array length, depth, references, or bytes exceed limits? |
| `java.io.serialization` logger | Diagnoses serial filter decisions | How did the filter initialize, and which objects were rejected or allowed? |
| Compatibility testing | Verifies historical data can be read and restored accurately | Are fields, class hierarchy, `serialVersionUID`, and business data compatible? |

JFR is an observation tool. It neither enables filters nor blocks dangerous classes. A serial filter is an enforcement control. It does not prove that read data is business-valid afterward. To diagnose while staying protected, record JFR and configure filters independently.

## 2. What Does the JFR Deserialization Event Record?

Since Java 17, JFR provides the `jdk.Deserialization` event for `java.io.ObjectInputStream` operations. An event is emitted for each new object read from the stream while reconstructing the object graph. A single `readObject()` call can emit multiple events because a root object may reference many nested objects.

Key event fields:

| Field | Meaning |
| --- | --- |
| `filterConfigured` | Whether a serial filter is configured for the stream |
| `filterStatus` | Filter outcome: typically `ALLOWED`, `REJECTED`, `UNDECIDED`, or `N/A` when no filter is set |
| `type` | Class of the object being deserialized, typically with class loader details |
| `arrayLength` | Element count if the object is an array; `-1` if not an array |
| `objectReferences` | Number of object references read so far at event time |
| `depth` | Current depth of the object graph |
| `bytesRead` | Bytes read from the stream at event time |
| `exceptionType`, `exceptionMessage` | Details of an exception thrown by the serial filter itself, if any |
| `eventThread` | Thread performing deserialization |
| `stackTrace` | Stack trace if stack-trace recording is enabled |

Events are emitted regardless of whether a filter is active. Thus, `filterConfigured=false` does not mean JFR missed deserialization; it means the stream had no filter configured. When a filter is configured, `filterStatus` reports the decision for the evaluated object.

Important limitations:

- The event monitors Java Object Serialization via `ObjectInputStream` only. It does not automatically observe JSON, XML, Protocol Buffers, Kryo, or custom library decoders.
- Events are emitted for new objects in the stream; back-references to previously read objects are not new objects.
- The event does not record field values, object contents, serialized byte arrays, or raw payloads.
- The event is not a complete report of all `ObjectInputStream` exceptions. `exceptionType` and `exceptionMessage` describe exceptions thrown by the filter; do not use them to conclude no `InvalidClassException` or decoding failure occurred.
- JFR does not directly record the stream's and local class's `serialVersionUID`. Correlate events with application-handled exceptions and class descriptor metadata.

## 3. Enabling the `jdk.Deserialization` Event in JFR

Do not assume every JFR recording enables this event. Enable it explicitly in a `.jfc` configuration file. You can create a minimal configuration collecting only the diagnostic event needed:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration version="2.0" description="Deserialization diagnostics">
    <event name="jdk.Deserialization">
        <setting name="enabled">true</setting>
        <setting name="stackTrace">true</setting>
    </event>
</configuration>
```

Save the configuration as `deserialization.jfc`. `stackTrace=true` helps trace call paths creating `ObjectInputStream`, though it enlarges recordings and can expose class names, packages, or internal structure. Enable stack traces only during active investigation and protect recording files as internal operational data.

Example launching an application in Windows PowerShell on JDK 27:

```powershell
java `
  -XX:StartFlightRecording=filename=deserialization.jfr,settings=deserialization.jfc,duration=10m `
  -jar app.jar
```

JFR begins recording at JVM startup and automatically stops after 10 minutes. For an already running application, control recordings with `jcmd`:

```powershell
jcmd <pid> JFR.start name=Deserialization settings=deserialization.jfc
jcmd <pid> JFR.dump name=Deserialization filename=deserialization.jfr
jcmd <pid> JFR.stop name=Deserialization
```

Replace `<pid>` with the target JVM PID. When multiple application instances run, identify the exact process and recording name. Do not write recordings to public or broadly readable directories.

## 4. Reading Events with the `jfr` Tool

JDK 27 provides `jfr print`, `jfr summary`, and `jfr metadata` for inspecting recordings:

```powershell
jfr summary deserialization.jfr
jfr metadata --events jdk.Deserialization deserialization.jfr
jfr print --events jdk.Deserialization deserialization.jfr
```

`jfr print --events jdk.Deserialization` limits output to deserialization events, avoiding printing the whole recording. To export JSON for internal tooling:

```powershell
jfr print --json --events jdk.Deserialization deserialization.jfr
```

Example event where a configured filter rejects a class:

```text
jdk.Deserialization {
  filterConfigured = true
  filterStatus = "REJECTED"
  type = com.example.legacy.LegacyOrder (classLoader = app)
  arrayLength = -1
  objectReferences = 18
  depth = 4
  bytesRead = 1260
  exceptionType = N/A
  exceptionMessage = N/A
  eventThread = "legacy-import-worker"
}
```

This is diagnostic metadata, not the contents of `LegacyOrder`. Use `type`, `filterStatus`, `depth`, `objectReferences`, `bytesRead`, and `eventThread` to pinpoint rejected classes and graph complexity.

If the recording contains no events, do not conclude the application performs no deserialization. Verify that the event was enabled in `.jfc`, the recording covered the actual data-loading window, the process uses `ObjectInputStream`, and the recording came from the right JDK/process.

## 5. Configuring a Serial Filter: Never Leave Deserialization in Its Default State

In JDK 27, serial filtering is not enabled by default. Without setting a system property, Security Property, or filter via `ObjectInputFilter`, `ObjectInputStream` can read classes with no application-defined filter policy.

You can set a JVM-wide filter via a system property at startup:

```powershell
java `
  "-Djdk.serialFilter=maxdepth=16;maxrefs=10000;maxbytes=1048576;maxarray=100000;com.example.legacy.LegacyOrder;com.example.legacy.OrderLine;java.lang.String;java.lang.Integer;java.util.ArrayList;!*" `
  -jar app.jar
```

This is an illustrative example, not an allow-list ready to copy unchanged for every application. Replace the classes with the exact types present in your system's valid serialized forms. Include `java.lang.String`, wrappers, collections, and proxy classes only if existing data genuinely requires them.

Components in the example:

- `maxdepth=16`: limits object-graph depth.
- `maxrefs=10000`: limits object reference count.
- `maxbytes=1048576`: limits stream bytes read, here 1 MiB.
- `maxarray=100000`: limits array length.
- Subsequent class names form the illustrative allow-list.
- `!*`: rejects any class not matching a preceding pattern.

Numeric limits should be chosen based on the largest valid payload, graph size, and resource bounds of the application. If set too low, valid historical data may be rejected. If set too high, an object graph can still consume substantial memory or CPU.

## 6. Pattern Rules and Class Allow-Lists

Filter patterns use semicolon-separated entries. Whitespace is significant and treated as part of a pattern.

| Pattern | Meaning |
| --- | --- |
| `com.example.Order` | Matches only the class with this exact name |
| `com.example.dto.*` | Matches classes directly inside package `com.example.dto` |
| `com.example.dto.**` | Matches classes in the package and all subpackages |
| `!com.example.UnsafeType` | Rejects the class matching this name |
| `!*` | Rejects any class not matched by preceding patterns |

Resource limits are evaluated before class patterns. Class patterns are evaluated left to right; the first matching pattern decides `ALLOWED` or `REJECTED`. If no pattern matches, the class is allowed unless a catch-all `!*` is present.

To build a true allow-list, you must include `!*` at the end. Forgetting the catch-all allows any unnamed class to pass. This is a common misconfiguration when authors assume listing a few classes implicitly rejects everything else.

Limitations of pattern filters:

- Patterns do not match against superclasses or implemented interfaces.
- For arrays, the class name is matched against the element type rather than the array type name.
- Patterns cannot specify distinct array limits per class.
- Patterns are stateless and cannot decide based on previously read objects.
- Broad package wildcards like `java.util.*`, `java.base/*`, or `com.example.**` may admit far more types than required.

When distinct use cases need separate policies, prefer explicit class allow-lists. If an application must read multiple serialized formats, a filter factory can select a tailored filter per context instead of maintaining an overly broad JVM-wide allow-list.

## 7. Object-Graph Limits and Reading Metrics

`ObjectInputFilter.FilterInfo` exposes the class, array length, depth, references, and bytes read. The four pattern limits address different dimensions:

| Limit | Measures | Helps Mitigate |
| --- | --- | --- |
| `maxdepth` | Graph depth | Deeply nested graphs, recursion, and hard-to-process structures |
| `maxrefs` | References in the stream | Graphs with excessive objects/references |
| `maxbytes` | Bytes read from the stream | Oversized streams |
| `maxarray` | Elements in an array | Huge arrays causing memory pressure |

For example, if JFR shows `depth` climbing high while `objectReferences` and `bytesRead` rise rapidly, the payload may contain a deeply nested graph or too many objects. If `arrayLength` crosses the threshold, inspect the array class and data source. If `bytesRead` approaches the limit, verify the largest legitimate stream size before adjusting `maxbytes`.

These metrics represent values at the moment the filter/event is invoked, not final totals after reading the entire stream. They help detect trends and hit thresholds, but do not replace checking file/message sizes at the transport or storage layer.

Filters also do not validate field values. For example, a filter may allow `com.example.Account` and bound the graph, yet cannot know whether `account.balance` is negative or `account.role` is valid. Business invariants must still be enforced during object reconstruction or after reading.

## 8. Per-Stream Filters and Filter Factories

A single JVM-wide filter fits when every deserialization path shares the same classes and limits. In larger applications, different modules read different payloads—for example, an internal cache reads `CachedUser`, while legacy import reads only `LegacyOrder` and `LegacyLine`.

The JDK provides `ObjectInputFilter.Config.setSerialFilterFactory(...)` and the system/security property `jdk.serialFilterFactory` to choose or combine filters by context. The factory is invoked when an `ObjectInputStream` is constructed and when a stream-specific filter is set. It can inspect thread context, caller, module, library, or class loader to choose an appropriate policy.

```java
ObjectInputFilter cacheFilter = ObjectInputFilter.Config.createFilter(
        "maxdepth=12;maxrefs=5000;maxbytes=524288;maxarray=20000;"
        + "com.example.cache.CachedUser;java.lang.String;java.util.ArrayList;!*");

ObjectInputFilter legacyImportFilter = ObjectInputFilter.Config.createFilter(
        "maxdepth=20;maxrefs=20000;maxbytes=4194304;maxarray=100000;"
        + "com.example.legacy.LegacyOrder;com.example.legacy.LegacyLine;"
        + "java.lang.String;java.lang.Integer;java.util.ArrayList;!*");
```

This snippet merely illustrates constructing two distinct policies; it neither registers a filter factory nor attaches a filter to a stream. In real applications, the factory needs unambiguous context-detection logic rather than relying on an untrusted thread name or caller string. If configured via `jdk.serialFilterFactory`, the factory class must have a public no-arg constructor and be accessible to the application class loader.

Notes:

- The JVM-wide filter can be set only once. `Config.setSerialFilter(...)` must be called before any `ObjectInputStream` is created.
- Calling `System.setProperty(...)` for `jdk.serialFilter` after `ObjectInputFilter.Config` has initialized has no effect on filter configuration.
- The filter factory can likewise be set only once and must be configured prior to creating any `ObjectInputStream`.
- Never inadvertently replace an existing filter with `null` or a looser filter; the filter factory must preserve rejections from prior filters.
- When using stream-specific filters, understand how the filter factory merges the JVM-wide filter and the per-stream filter.

## 9. Diagnosing Filter Rejections with JFR and the Serialization Logger

When an event shows `filterConfigured=true` and `filterStatus=REJECTED`, start by checking `type` and related metrics. You can enable the dedicated serialization logger to see filter decisions in finer detail.

In `$JAVA_HOME/conf/logging.properties`, add:

```properties
java.io.serialization.level = FINE
```

`FINE` logs rejected checks. When you need to verify both allowed and rejected decisions over a short window, temporarily use:

```properties
java.io.serialization.level = FINEST
```

This logger records serial filter initialization and actions; it is not a payload logger. `FINEST` can produce high log volume because the filter runs repeatedly across an object graph. Enable it only in test environments or short diagnostic windows, then restore an appropriate log level.

Correlation workflow:

1. Use JFR to inspect `type`, `filterStatus`, `depth`, `objectReferences`, `arrayLength`, and `bytesRead` at rejection time.
2. Correlate the same timeframe with the `java.io.serialization` logger to see which pattern or limit triggered the rejection.
3. Determine whether the object legitimately belongs to a supported serialized form or is an unexpected/foreign class.
4. If the class is legitimate, update the allow-list in the proper context and add historical data fixtures to tests.
5. If the graph exceeded limits, inspect the largest valid payload and resource limits before raising thresholds.
6. Re-run tests with the filter enabled and confirm JFR reports `ALLOWED` for required classes while out-of-contract classes remain `REJECTED`.

Never add a class to an allow-list solely because it appeared in a recording. The event tells you the class was read; it does not prove the class is trustworthy or required. Verify the data source, serialized-form contract, and dependent classes before permitting it.

## 10. Distinguishing Filter Rejections from Class Compatibility Errors

A frequent misconception is that `filterStatus=ALLOWED` guarantees deserialization succeeds. The filter decides only class permission and graph bounds; Java Serialization still validates class descriptors, `serialVersionUID`, fields, superclasses, custom serialization methods, and object invariants.

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| `filterStatus=REJECTED` | Class not in allow-list or graph limits exceeded | Patterns, class name, array length, depth, references, bytes |
| `filterConfigured=false` | Stream has no filter | JVM-wide property, stream filter, filter factory, and `ObjectInputStream` creation timing |
| `filterStatus=ALLOWED` but application throws `InvalidClassException` | SUID mismatch, incompatible field/type, invalid superclass, or descriptor error | Sanitized exception message, local SUID, stream descriptor, and older class version |
| `ClassNotFoundException` | Class named in the stream cannot be found | Dependencies, class loaders, module path, and renamed/repackaged classes |
| `StreamCorruptedException` or `EOFException` | Truncated stream, bad header, wrong format, or non-Java-serialization data | File/message source, framing, encoding, producer version |
| `InvalidObjectException` | Object validation or record constructor rejected the state | `readObject`, `readResolve`, validation callbacks, or canonical constructor |

JFR's `exceptionType` and `exceptionMessage` reflect only exceptions thrown by the filter. For instance, if a class passes the filter yet `ObjectInputStream` detects a `serialVersionUID` mismatch, do not expect the filter's exception fields to describe that error. Catch exceptions at the application boundary, log sanitized exception types and class identifiers, and join them with JFR via timestamp, thread, and request correlation ID.

## 11. Verifying Serialization Declarations with `@Serial`

A common bug is declaring `serialVersionUID`, `serialPersistentFields`, or special serialization methods with incorrect signatures. The compiler cannot infer every compatibility intent, yet `@Serial` catches many structural declaration mistakes at compile time.

Example of valid declarations:

```java
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.ObjectStreamException;
import java.io.Serial;
import java.io.Serializable;

public final class LegacyOrder implements Serializable {
    @Serial
    private static final long serialVersionUID = 3L;

    private String orderId;
    private String status;

    @Serial
    private void writeObject(ObjectOutputStream out) throws IOException {
        out.defaultWriteObject();
    }

    @Serial
    private void readObject(ObjectInputStream in)
            throws IOException, ClassNotFoundException {
        in.defaultReadObject();
        if (status == null) {
            status = "PENDING";
        }
    }

    @Serial
    private void readObjectNoData() throws ObjectStreamException {
        status = "PENDING";
    }
}
```

Required special serialization signatures:

| Member | Required Declaration |
| --- | --- |
| `serialVersionUID` | `static final long` |
| `serialPersistentFields` | `private static final ObjectStreamField[]` |
| `writeObject` | `private void writeObject(ObjectOutputStream)` |
| `readObject` | `private void readObject(ObjectInputStream)` |
| `readObjectNoData` | `private void readObjectNoData()` |
| `writeReplace` | `Object writeReplace()` with appropriate access modifier |
| `readResolve` | `Object readResolve()` with appropriate access modifier |

Special methods may declare checked exceptions matching the API contract. Do not rely on parameter names to alter behavior; serialization matches methods by name, parameter types, return type, and modifiers per the specification.

`@Serial` was introduced in Java 14. Compilers are recommended to validate that annotated fields/methods match valid serialization members. This is a structural declaration check; it does not prove that the chosen `serialVersionUID` value matches all historical files.

Notes by class kind:

- `enum` types have a fixed `serialVersionUID` of `0L`; declaring a UID or ordinary special methods has no effect.
- For `Externalizable`, `writeObject`, `readObject`, `readObjectNoData`, and `serialPersistentFields` are not used for format control. The class must implement `writeExternal`/`readExternal` and provide a public no-arg constructor.
- For records, serialization uses the canonical constructor; `readObject`, `writeObject`, and `serialPersistentFields` are ignored. A record's default UID is `0L` and UID matching is waived per the record serialization specification.

## 12. `serialVersionUID` and Data Written by Older Versions

Every serializable class has a version identifier called `serialVersionUID`. When reading, the serialization runtime compares the stream's UID with the loaded class's UID. If they differ, `InvalidClassException` is thrown.

Explicitly declare a UID for ordinary serializable classes:

```java
@Serial
private static final long serialVersionUID = 3L;
```

Do not pick an arbitrary value such as `1L` and add it to a newer class merely to silence an exception. The UID must reflect a deliberate serialized-form compatibility decision. If an older version was shipped and persisted data, obtain the exact UID used when writing that data or define an explicit migration strategy. Keeping the same UID also does not make incompatible field or type changes compatible.

You can inspect the current class's UID via API:

```java
import java.io.ObjectStreamClass;

ObjectStreamClass descriptor = ObjectStreamClass.lookup(LegacyOrder.class);
long localSerialVersionUID = descriptor.getSerialVersionUID();
```

This value is the UID of the running class, not an inspection of legacy UIDs across archived files. To investigate a UID mismatch, examine the sanitized exception, compare the producer class artifact with descriptors in historical data using controlled inspection tools. Never resolve mismatches by removing filters or allowing arbitrary classes.

Default UIDs are computed from numerous class-structure details and can change due to method edits, field edits, modifier changes, or compiler differences. Explicit declaration from version one minimizes surprises across toolchains.

## 13. `serialPersistentFields` and Serialized-Form Evolution

By default, a `Serializable` class's serialized fields are its non-`static`, non-`transient` fields. You can declare `serialPersistentFields` to maintain a stable serialized form even as internal field layout evolves:

```java
import java.io.ObjectStreamField;
import java.io.Serial;

@Serial
private static final ObjectStreamField[] serialPersistentFields = {
        new ObjectStreamField("orderId", String.class),
        new ObjectStreamField("status", String.class),
        new ObjectStreamField("createdAtEpochMillis", long.class)
};
```

This field must have exact modifiers and type. If null, not `ObjectStreamField[]`, or mis-modified, serialization behaves as though it were absent.

When using explicit serialized fields, `writeObject`/`readObject` map between internal representation and the field protocol. `PutField`/`GetField` read and write fields by name:

```java
@Serial
private void writeObject(ObjectOutputStream out) throws IOException {
    ObjectOutputStream.PutField fields = out.putFields();
    fields.put("orderId", orderId);
    fields.put("status", status);
    fields.put("createdAtEpochMillis", createdAt.toEpochMilli());
    out.writeFields();
}

@Serial
private void readObject(ObjectInputStream in)
        throws IOException, ClassNotFoundException {
    ObjectInputStream.GetField fields = in.readFields();
    orderId = (String) fields.get("orderId", null);
    status = (String) fields.get("status", "PENDING");
    long createdAtMillis = fields.get("createdAtEpochMillis", 0L);
    createdAt = Instant.ofEpochMilli(createdAtMillis);
}
```

This snippet illustrates serialized-form mapping; a complete class must declare appropriate fields and types. Once historical data exists, do not rename protocol fields or change their types solely because internal fields were refactored. Preserving a stable serialized form decouples storage schema from current implementation.

## 14. Compatible vs. Incompatible Changes

Java Serialization supports certain forms of class evolution, but does not convert arbitrary data types automatically. Review these rules when reading older versions:

| Class Change | Typical Behavior Reading Legacy Data |
| --- | --- |
| Adding a field | New field absent from stream gets default value; `readObject` can initialize needed business defaults |
| Adding a serializable class to the hierarchy | State for the new class is absent from stream so its fields get defaults; verify invariants |
| Removing a field in the newer class | Newer class reading old stream ignores the removed field's data; older class reading newer stream sets the missing field to its default |
| Changing a primitive field type | Incompatible; primitive data in stream does not match current field type |
| Moving a class within the hierarchy | Incompatible because superclass/subclass data order in the stream changes |
| Switching `Serializable` to `Externalizable` or vice versa | Incompatible due to differing serialized forms |
| Removing `Serializable`/`Externalizable` | Incompatible with older streams requiring class state |
| Adding/removing `writeObject` or `readObject` | Must preserve consistent reading/writing of default fields and optional data; changing optional data order breaks format |
| Adding/removing `writeReplace` or `readResolve` | May be incompatible if replacement object does not match older versions |

When adding fields that need non-`null`, non-`0`, or non-`false` values, `readObject` should invoke `defaultReadObject()` first and then assign compatible defaults. For custom optional data, keep read/write ordering and types consistent across versions.

With `Externalizable`, the class owns the data format and versioning completely. Include an explicit version marker in the format, retain support for previously shipped versions, and add new fields only in ways older/newer paths can distinguish or skip. `serialVersionUID` does not substitute for versioning custom data.

## 15. Using JFR to Triage Errors in Existing Data

When compatibility with legacy files or messages must be maintained, assemble a representative corpus segmented by producer version and source. Read it in an isolated environment with JFR events and serial filters enabled, then triage failures.

### Case A: Valid Class Rejected by Filter

JFR reports `filterConfigured=true`, `filterStatus=REJECTED`, `type=com.example.legacy.LegacyOrder`. Verify whether the class belongs to a supported serialized form. If so, add the class and required dependencies to the legacy import context's allow-list. Do not open entire packages or `java.*` merely to silence errors.

### Case B: Class Allowed, Yet `InvalidClassException`

JFR shows the filter allowed the class, while the application logs `InvalidClassException`. Inspect producer and consumer UIDs, serializable field names and types, class hierarchy, `readObject`, `serialPersistentFields`, and serialization kind (`Serializable`, `Externalizable`, record, or enum). JFR does not replace descriptor/UID inspection.

### Case C: Graph Exceeds Limits

JFR reveals `depth`, `objectReferences`, `arrayLength`, or `bytesRead` reaching filter thresholds. Compare against the largest valid payload and service resource budgets. If the data is legitimate, raise limits deliberately and add a regression fixture. If abnormal, keep rejecting it and investigate the producer.

### Case D: Missing Class or Corrupted Stream

For `ClassNotFoundException`, inspect application artifacts and class loaders rather than expanding the allow-list. For `StreamCorruptedException`, `EOFException`, or header errors, examine framing, truncation, file corruption, or non-Java-serialization payloads. Filters cannot repair malformed stream formats.

## 16. Protecting Secrets During Investigation

The JFR Deserialization Event is helpful because it records class metadata and graph metrics rather than object field values. Even so, recordings can hold sensitive metadata such as internal class names, thread names, stack traces, system properties, or command-line arguments from other events.

JDK 27 introduces JEP 536 — JFR In-Process Data Redaction — to redact sensitive command-line arguments and initial environment variable/system property values before data leaves the process. This mechanism is not a universal filter for all events: it does not automatically scrub payloads inside custom events, exception messages, application logs, or data logged by application code.

Safety principles:

- Never write serialized bytes, Base64/hex payloads, file contents, field values, tokens, passwords, or object `toString()` outputs into JFR or logs.
- Never embed payloads or user data into filter-thrown exception messages. Use fixed error codes and reasons such as `SERIAL_FILTER_REJECTED_CLASS` instead of concatenating object data.
- Log random correlation IDs or PII-free request IDs to join JFR with application logs; never use personal data as thread names.
- Enable stack traces and `FINEST` only for the required window. Turn them off once evidence is collected.
- Restrict read permissions on `.jfr` files, logs, and recording directories; enforce short retention and approval workflows before sharing.
- Use `jfr print --events jdk.Deserialization` to restrict output. Avoid dumping entire recordings unnecessarily.
- `jfr scrub` can strip events/categories/threads from a recording prior to sharing; it is not an arbitrary redactor for application-written fields or payloads.
- Inspect recordings after redaction/scrubbing and before sending them outside controlled environments.

Example of safe application-layer diagnostics:

```java
catch (InvalidClassException e) {
    logger.warn(
            "Legacy deserialization failed: class={}, category={}, correlationId={}",
            safeClassName,
            "SERIAL_VERSION_MISMATCH",
            correlationId);
    throw e;
}
```

`safeClassName` should come from validated metadata and be length-bounded; `correlationId` must contain no user data. Avoid blindly logging `e.getMessage()` if the message might contain filenames, paths, or externally controlled strings. The exception can still propagate for handling; what matters is avoiding copying payloads or secrets into telemetry.

## 17. Compatibility Verification Workflow Before Expanding an Allow-List

A practical sequence:

1. **Inventory:** identify all Java Serialization sources still requiring support, producer versions, root classes, and retention periods.
2. **Build a safe corpus:** gather anonymized copies of historical data or representative test fixtures; never use production payloads containing secrets in uncontrolled environments.
3. **Enable JFR:** turn on `jdk.Deserialization`, record over a bounded window, and enable stack traces when call paths are needed.
4. **Enable filters:** start with context-specific allow-lists and depth/references/bytes/array bounds matching valid data.
5. **Triage rejections:** use JFR and the `java.io.serialization` logger to identify rejected classes and metrics.
6. **Audit declarations:** verify `@Serial`, UIDs, `serialPersistentFields`, special method signatures, superclasses, and serialization kind.
7. **Run compatibility matrix:** read payloads from each producer version with the current consumer; validate fields, defaults, invariants, and business results.
8. **Add regression tests:** keep representative fixtures per format/version; confirm valid classes pass and out-of-contract classes remain rejected.
9. **Canary and monitor:** deploy the filter to a subset of instances, monitoring rejection rates, exception rates, bytes/depth, and performance.
10. **Lock policy:** expand allow-lists or thresholds only with evidence and approval; document rationale and tested datasets.

Never alter `serialVersionUID`, remove filters, or raise all limits simultaneously just to make builds/tests green. Every adjustment should tie to an identified failure and a reproducible fixture.

## 18. API Status and Key Takeaways on JDK 27

| Component | Status on JDK 27 | Notes |
| --- | --- | --- |
| `ObjectInputFilter` | Stable API since Java 9 | Filters classes and bounds object graphs; filtering is off by default |
| `ObjectInputFilter.Config` | Stable since Java 9; filter factory since Java 17 | Provides JVM-wide filters, stream filters, and filter factories |
| JFR `jdk.Deserialization` | Available since Java 17 | Enable in `.jfc` to observe `ObjectInputStream` |
| `java.io.serialization` logger | Current operational API | `FINE` logs rejections; `FINEST` logs all filter results |
| `@Serial` | Stable API since Java 14 | Helps compilers catch malformed serialization declarations |
| JEP 536 — JFR In-Process Data Redaction | Integrated in JDK 27 | Redacts command-line args and initial env/system properties; does not redact arbitrary payloads/logs |

Java Serialization remains present in JDK 27 for compatibility with existing data and protocols. When supporting historical data, apply context-scoped filters, verify schemas/UIDs, test legacy fixtures, and observe via JFR. Never treat a class being allowed or an event being recorded as proof of business-level data compatibility.

## References

- [Oracle JDK 27 — Addressing Deserialization Vulnerabilities](https://docs.oracle.com/en/java/javase/27/core/addressing-serialization-vulnerabilities.html)
- [Oracle Java SE 27 — ObjectInputFilter](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputFilter.html)
- [Oracle Java SE 27 — ObjectInputFilter.Config](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputFilter.Config.html)
- [Oracle JDK 27 — Creating Pattern-Based Filters](https://docs.oracle.com/en/java/javase/27/core/creating-pattern-based-filters.html)
- [Oracle JDK 27 — Creating Custom Filters](https://docs.oracle.com/en/java/javase/27/core/creating-custom-filters.html)
- [Oracle JDK 27 — Logging Filter Actions](https://docs.oracle.com/en/java/javase/27/core/logging-filter-actions.html)
- [Oracle Java SE 27 — Serializable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Serializable.html)
- [Oracle Java SE 27 — Serial](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Serial.html)
- [Java Object Serialization Specification — System Architecture, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/serialization/serial-arch.html)
- [Java Object Serialization Specification — Versioning of Serializable Objects, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/serialization/version.html)
- [The `jfr` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [Monitoring Deserialization to Improve Application Security — Inside Java](https://inside.java/2021/03/02/monitoring-deserialization-activity-in-the-jdk/)
- [JEP 536 — JFR In-Process Data Redaction, JDK 27](https://openjdk.org/jeps/536)
