# Reducing Risks When Deserializing Untrusted Java Objects

Java native serialization can reconstruct an object graph from a byte stream. When calling `ObjectInputStream.readObject()`, the program does not merely read a passive data structure: the runtime can instantiate multiple classes, restore references, and invoke serialization hooks defined by classes. If the byte stream originates from an untrusted source, a crafted object graph can trigger unexpected behavior, consume excessive resources, or exploit classes present on the classpath.

The safest approach for long-term persistent data is usually to avoid Java native serialization and use a data format with an explicit schema. When legacy serialized files must be read, bound the input size, install an `ObjectInputFilter` before `readObject()`, allowlist only the exact DTO classes required, limit depth/reference count/array sizes, and validate the data after deserialization. A filter reduces the attack surface, yet it does not turn deserialization into a sandbox.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file-based data persistence in Java with `Path`, `Files`, record formats, and directory organization. Reading object streams must coordinate with integrity controls, versioning, resource limits, file permissions, backups, and recovery so a modified file cannot arbitrarily control data loading.

After this lesson, learners can:

- Explain the risks of deserializing object graphs from untrusted files.
- Identify serialization hooks and gadget-chain risks.
- Distinguish Java native serialization from schema-based data formats.
- Use `ObjectInputFilter` to limit classes, depth, references, stream bytes, and array lengths.
- Install the filter prior to the first `readObject()` call.
- Combine file size limits with filter limits.
- Validate root object type, fields, lengths, and invariants after deserialization.
- Plan migrations away from Java native serialization.
- Write tests for rejected classes, oversized graphs, corrupted files, and invalid business data.

## 1. What Does Java Native Serialization Do?

A class implementing `Serializable` can be written to a byte stream using `ObjectOutputStream`:

    try (ObjectOutputStream out = new ObjectOutputStream(
            Files.newOutputStream(path))) {
        out.writeObject(snapshot);
    }

Reading it back with `ObjectInputStream`:

    try (ObjectInputStream in = new ObjectInputStream(
            Files.newInputStream(path))) {
        Object value = in.readObject();
    }

Serialization records the information needed to reconstruct an object graph, including class descriptors, fields, references, and relationships between objects. When reading, the runtime reconstructs the graph according to stream metadata and class rules.

This is a convenient mechanism for internal Java applications, yet the byte stream is tightly coupled to the Java class model and can trigger class logic during restoration. Never treat a `.ser` file as a harmless data blob simply because it lives inside an application directory.

## 2. Why Can Files on Disk Still Be Untrusted Input?

Data sources are not limited to Internet requests. Files can be altered by:

- Users with write permission to the data directory.
- Other processes running under the same or a different account.
- Import/export or migration tools.
- Backups restored from unverified sources.
- Directory synchronization via shares or storage services.
- Temporary files left behind after a crash.
- Another vulnerability allowing an attacker to write files into the data area.
- Older application versions or plugins producing unexpected data.

Trust boundaries must be based on write permissions and verified provenance, not on file extensions, containing directories, or the fact that the file was once created by the application.

If an attacker can modify the byte stream before the application reads it, treat the stream as untrusted data. Unkeyed checksums or unverified signatures detect only certain changes; they do not make an object graph safe by themselves.

## 3. Object Graph and Gadget Chain Risks

An object graph can contain many nested classes. During deserialization, certain classes can execute logic through special hooks or interact with other classes.

Key points to watch:

- `readObject()` can execute custom logic when an object is restored.
- `readExternal()` is invoked for classes implementing `Externalizable`.
- `readResolve()` can replace a freshly read object with another object.
- `readObjectNoData()` can be invoked in certain hierarchy compatibility scenarios.
- `ObjectInputValidation` provides callbacks after a graph is read.
- Dynamic proxies and handlers can introduce additional behavior into the graph.

A gadget chain is a chain of interactions among classes available on the classpath where restoring an object leads to dangerous behavior. Risk depends on present classes, library versions, and execution paths; the application's own root class does not need to call a dangerous API directly.

Never include exploit code or gadget classes in the application to "test it out." Defensive tests should confirm that classes outside the allowlist are rejected before objects are used.

## 4. Serializable Does Not Mean Safe

`Serializable` merely marks a class as eligible to participate in the serialization mechanism. It does not prove:

- The byte stream came from a trusted writer.
- Fields fall within valid value ranges.
- The object graph has a reasonable size.
- Classes have no side effects in hooks.
- Class versions are compatible.
- Data was not modified after writing.

`serialVersionUID` supports checking serialization version compatibility. It is not a digital signature, checksum, or origin authentication mechanism.

Modifiers like `transient` or `private`, or calling `readUnshared()`, also do not replace filters and validation. They have specific serialization semantics and do not form a complete security boundary.

## 5. Never Deserialize First and Check the Root Class Afterward

Unsafe pattern:

    Object value = in.readObject();
    if (value instanceof UserSnapshot) {
        use((UserSnapshot) value);
    }

Checking after `readObject()` happens after the runtime has processed the graph and potentially invoked serialization hooks. If the graph contains a dangerous class, effects may already occur before the `instanceof` branch runs.

Controls must be configured on `ObjectInputStream` before the first object read. Afterward, still verify the root type and field values as an additional defense layer.

## 6. Prefer Schema-Based Data Formats

For durable persistence, it is generally better to use a data-description format rather than reconstructing arbitrary Java object graphs:

- JSON with an explicit schema and field mapping.
- Protocol Buffers, Avro, or CBOR with schema/versioning rules.
- A custom binary format with magic bytes, version, length, checksum, and record type.
- Simple DTO records parsed into defined Java types.

Advantages:

- The parser explicitly controls which fields are accepted.
- No arbitrary class instantiation driven by class descriptors in files.
- Depth, record count, string length, and payload size can be bounded.
- Easier multi-language or multi-version support.
- Easier byte-format inspection and migration.

Alternative formats must still be configured safely. For instance, JSON polymorphic typing lets data select runtime classes, YAML constructors can instantiate objects, and any parser can face DoS from overly deep or oversized payloads. Use explicit schemas, DTO allowlists, and resource limits; never enable automatic class loading by name from data.

## 7. When Must Java Serialization Continue to Be Supported?

Legacy files may still need to be read because:

- Old data cannot be migrated immediately.
- Backups must be restored.
- Multiple application versions share a format.
- An internal library previously published a serialization format.

In such cases, isolate a dedicated legacy reader entry point, restrict access permissions, enforce strict filters, and convert data to the new format after verification. Never use `ObjectInputStream` as a general-purpose parser for arbitrary files or requests.

If all valid classes in the graph cannot be fully enumerated, a reliable allowlist cannot be built. In that case, reject reading on the main path and build a migration tool in an isolated, controlled environment.

## 8. ObjectInputFilter and JEP 290

`ObjectInputFilter` was standardized in Java 9 (JEP 290). The filter is invoked during deserialization so the application can evaluate metadata about the class and graph being read.

The `ObjectInputFilter` and `setObjectInputFilter` APIs used in this lesson require JDK 9 or later. Some Java 8 updates backported portions of JEP 290, yet you should not assume all Java 8 builds share identical APIs and behavior. If the runtime lacks a suitable filter, prefer upgrading to a supported JDK or converting data via an isolated migration tool; do not treat manually overriding `resolveClass()` as a complete replacement for graph/resource filtering.

The filter can inspect:

- `serialClass()`: the class being checked, which can be `null` on certain calls.
- `depth()`: current graph depth.
- `references()`: number of references processed so far.
- `streamBytes()`: bytes consumed from the stream.
- `arrayLength()`: array length if checking an array; negative when not applicable.

The filter returns:

- `ALLOWED`: allow the object/class for this check.
- `REJECTED`: reject the stream.
- `UNDECIDED`: the filter made no decision; a filter factory or another filter may still participate depending on configuration.

For a specific legacy stream, an allowlist filter should reject by default any class not explicitly listed. Do not return `UNDECIDED` for unknown classes expecting them to somehow become safe.

## 9. Resource Limits Before and During Deserialization

A class allowlist is not enough. A graph composed solely of valid classes can still be too large or too deep.

Set limits for:

| Limit | Purpose |
| --- | --- |
| File bytes | Prevent reading blobs exceeding the budget |
| Stream bytes | Bound bytes consumed by `ObjectInputStream` |
| Graph depth | Block excessively deep object nesting |
| References | Bound number of objects/references |
| Array length | Block huge arrays |
| String length | Bound strings after restoration |
| Collection size | Bound element counts per business rules |
| Processing time | Prevent parse tasks from tying up workers too long |

Limits must reflect the largest valid payload and the resource budget. Do not set thresholds arbitrarily high just so every file passes, nor too low such that valid files fail.

## 10. Exact Class Allowlisting

The allowlist should contain only the specific DTOs the format actually needs. For example, a user snapshot might only require:

- `UserSnapshot`
- `String`
- A specific `Enum` if the schema uses enums

Avoid allowing broad packages like `com.example.**` or all of `java.util.*` without justification. Packages can gain new classes in the future; an overly broad allowlist automatically widens the attack surface whenever dependencies change.

If a graph requires collections, arrays, or proxies, list the exact implementation and component types needed and test against real serialized fixtures. Never allow `Object`, `Class`, `ClassLoader`, arbitrary proxies, or broad classes just to silence filter errors.

## 11. Installing the Filter Before readObject()

Example with a minimal DTO:

    final class UserSnapshot implements Serializable {
        private static final long serialVersionUID = 1L;

        private String id;
        private String displayName;
        private long createdAtEpochMillis;

        // Constructor and accessors omitted.
    }

Filter allowing only the root DTO and `String`, while bounding the graph:

    static ObjectInputFilter userSnapshotFilter() {
        return info -> {
            if (info.depth() > 8
                    || info.references() > 64
                    || info.streamBytes() > 1_048_576
                    || info.arrayLength() > 4096) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> type = info.serialClass();
            if (type == null) {
                return ObjectInputFilter.Status.UNDECIDED;
            }

            if (type == UserSnapshot.class || type == String.class) {
                return ObjectInputFilter.Status.ALLOWED;
            }

            return ObjectInputFilter.Status.REJECTED;
        };
    }

The thresholds in this example are illustrative. Set them according to valid snapshot sizes. If the DTO includes an enum or another type, add each specific class after verifying necessity.

## 12. Java Example: Reading a File with Limits and Filter

The snippet below uses Java 9 or later. It checks file size first, installs the filter immediately after creating `ObjectInputStream`, and verifies the root type and fields after reading:

    static UserSnapshot readSnapshot(Path path)
            throws IOException, ClassNotFoundException {

        final long MAX_FILE_BYTES = 1_048_576;

        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {

            long fileSize = channel.size();
            if (fileSize <= 0 || fileSize > MAX_FILE_BYTES) {
                throw new IOException("Invalid snapshot size");
            }

            try (ObjectInputStream in = new ObjectInputStream(
                    Channels.newInputStream(channel))) {

                in.setObjectInputFilter(userSnapshotFilter());

                Object value = in.readObject();
                if (value == null
                        || value.getClass() != UserSnapshot.class) {
                    throw new InvalidObjectException(
                        "Root object is not of type UserSnapshot"
                    );
                }

                UserSnapshot snapshot = (UserSnapshot) value;
                validateSnapshot(snapshot);
                return snapshot;
            }
        }
    }

Opening the `FileChannel` before checking `size` inspects and reads through the same file handle, avoiding certain races from checking a `Path` and reopening it. Even so, the file must be protected from concurrent modification per the store's protocol, such as immutable generations or locks. The filter bounds stream bytes during deserialization; checking file size acts as an additional cap.

`ObjectInputStream` closes the stream created from the channel; the outer try-with-resources closes the channel again, and repeated close calls are safe. In production code, resource ownership can be structured to make closing semantics even clearer.

## 13. Why Check Both File Size and streamBytes?

`Files.size()` or `FileChannel.size()` reports file size at the time of inspection. It enables rejecting oversized files early before initializing the parser.

`ObjectInputFilter.streamBytes()` tracks bytes consumed during deserialization. It enforces a runtime limit while the parser runs, especially when the source might change or the stream is not a regular file.

The two limits do not replace each other:

- File size cap protects before parsing and enforces an input budget.
- Stream byte cap protects while reading the object graph.
- Depth/reference/array limits protect graph structure.
- Field validation protects business value domains.

If the file can be modified concurrently, use locks or immutable sources. Never treat a size check as proof that the file will not change during reading.

## 14. Pattern-Based Filters and Limits

Java also supports constructing filters from pattern strings:

    ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
        "maxdepth=8;maxrefs=64;maxbytes=1048576;"
        + "maxarray=4096;"
        + "com.example.storage.UserSnapshot;"
        + "java.lang.String;!*"
    );

Patterns provide concise configuration, yet you must understand pattern syntax and ordering. Use exact class names; avoid broad package wildcards. The trailing `!*` pattern rejects any class that did not match an earlier allow rule.

For sensitive formats, a programmatic filter using exact `Class<?>` comparisons is often easier to review. Either way, test the filter with both valid fixtures and fixtures containing classes outside the allowlist.

## 15. Per-Stream Filters vs. Global Filters

`ObjectInputStream.setObjectInputFilter()` configures a filter on a specific stream. This is usually the most controllable option for a legacy file type with its own DTOs and limits.

`ObjectInputFilter.Config.setSerialFilter()` sets a JVM-wide global filter. This can protect multiple deserialization paths, yet it affects the entire application and libraries. Check interactions with other filters, containers, or frameworks.

Do not arbitrarily set a global filter inside a shared library. The host application should own global policy; a storage module can install per-stream filters tailored to its formats.

Per-stream filters must be installed before reading any object. Never wait until after reading the root object to configure one.

## 16. A Filter Is Not a Sandbox

A filter checks classes and resource metadata during deserialization. It does not:

- Execute the object graph inside an isolated sandbox.
- Automatically verify file signatures or provenance.
- Validate all business invariants.
- Guarantee allowlisted classes have no side effects.
- Prevent all bugs in custom serialization code of allowed classes.
- Protect against all JVM or library vulnerabilities.

An allowlisted class can still contain dangerous custom `readObject()` logic or unsafe data handling. Therefore, the allowlist must consist of simple, reviewable DTOs without unnecessary hooks and without pulling in complex dependencies.

Do not use a filter as justification for deserializing arbitrary user-supplied data inside the main process.

## 17. Safe DTOs Should Be Simple

A storage DTO should:

- Contain only essential data fields.
- Use primitives, `String`, and defined enums.
- Contain no services, sockets, file handles, class loaders, or executable objects.
- Avoid dynamic proxies.
- Avoid implementing `Externalizable` unless truly required.
- Avoid custom `readObject`/`readResolve`/`readExternal`.
- Enforce clear length limits and value ranges.
- Have a schema/version and migration policy.

Separate storage models from complex domain objects. After parsing a DTO, validate it and construct the domain model through an application-controlled constructor/factory.

## 18. Validating Data After Deserialization

A filter only validates classes and graph limits; it does not know whether `id` is valid or whether `createdAtEpochMillis` lies within business bounds.

Example:

    static void validateSnapshot(UserSnapshot value)
            throws InvalidObjectException {

        if (value.id == null
                || value.id.trim().isEmpty()
                || value.id.length() > 64) {
            throw new InvalidObjectException("Invalid id");
        }

        if (value.displayName == null
                || value.displayName.length() > 200) {
            throw new InvalidObjectException("Invalid displayName");
        }

        if (value.createdAtEpochMillis < 0) {
            throw new InvalidObjectException("Invalid createdAt");
        }
    }

Production validation must check:

- Nullability and string lengths.
- Element counts and nested data sizes.
- Whether enums and identifiers are supported.
- Offsets, paths, and references staying within allowed bounds.
- Cross-field relationships.
- Business invariants.
- Schema version and migration status.

Do not publish objects into active state before all validation passes. If an object graph contains multiple records, validate the entire dataset within a transaction boundary.

## 19. Handling Deserialization Errors

Common errors:

| Error | Possible Meaning | Handling |
| --- | --- | --- |
| `InvalidClassException` | Filter rejected class or incompatible serial version | Reject file; distinguish filter rejection from version mismatch |
| `StreamCorruptedException` | Invalid header/stream format or corrupted data | Preserve file and investigate source |
| `EOFException` | Truncated file or incomplete stream | Do not silently treat as optional fields |
| `OptionalDataException` | Primitive or block data does not match parser expectations | Check format/writer version |
| `ClassNotFoundException` | Class descriptor missing at runtime | Use compatible migration/runtime; do not load arbitrary classes |
| `InvalidObjectException` | Validation or object invariant failed | Reject publication and log controlled error |
| `OutOfMemoryError` | Excessive resources may have been allocated | Bound upfront; do not rely on catching after heap exhaustion |

Never catch all exceptions and return a default object. Doing so hides corruption and can cause the application to overwrite the original file with empty data.

## 20. Never Load Classes by Name Taken from Data

Avoid code that reads class names from files and calls:

    Class.forName(className)

or uses reflection to instantiate arbitrary types from untrusted metadata. That turns input data into runtime class selection power.

If a format supports multiple record types, use an explicit registry:

    switch (recordType) {
        case USER_SNAPSHOT:
            return parseUserSnapshot(payload);
        case INDEX_ENTRY:
            return parseIndexEntry(payload);
        default:
            throw new IOException("Unsupported record type");
    }

The registry maps only defined record codes to specific parsers. Still verify length, version, checksum, and fields before instantiating objects.

## 21. Classpath and Dependencies Are Part of the Attack Surface

Gadget risk depends on which classes exist in the runtime. Adding a dependency can introduce new serialization hooks or gadget classes onto the classpath even when business code has not changed.

Practices:

- Keep dependencies minimal.
- Update libraries and the JDK through security processes.
- Never deserialize untrusted data with a classpath containing arbitrary plugins.
- Audit allowlists when upgrading dependencies.
- Never widen an allowlist just to make an unfamiliar file readable.
- Record format and runtime versions in diagnostic logs.

If a file can only be read by adding an unknown-provenance library to the classpath, stop to evaluate the format and file origin.

## 22. Migrating Away from Java Native Serialization

A practical roadmap:

1. Identify legacy file types and their originating writers.
2. Enumerate exact root classes and all valid nested classes.
3. Build per-format filters with resource limits.
4. Read legacy files in read-only mode.
5. Validate DTOs and convert to an intermediate model.
6. Serialize into an explicit schema format.
7. Re-read output with the new parser and verify invariants.
8. Publish the new generation via atomic replace or manifest/pointer.
9. Retain legacy files per retention for rollback/investigation.
10. Disable the native serialization write path once migration finishes.

Do not migrate by deserializing and writing immediately back into the active target file. If the process crashes mid-way, the new file can be incomplete. Use temp files/generations, force, validate, and commit points.

## 23. Versioning and serialVersionUID

`serialVersionUID` helps Java determine class version compatibility in the serialization protocol. When modifying a class, decide whether reading old files is supported and test against real fixtures.

Do not blindly adjust `serialVersionUID` to "fix" `InvalidClassException`. Forcing a UID can cause the runtime to attempt reading a stream under an incompatible layout.

For new formats, version schemas independently of class names and `serialVersionUID`. Files should include magic bytes, format version, payload length, and checksum so the application identifies the format before parsing.

## 24. Protecting Paths and Source Files

Deserialization is usually part of a file-reading pipeline. Before opening:

- Verify the path lies within the permitted storage root.
- Reject path traversal.
- Enforce symbolic link policy.
- Check file permissions and ownership per the deployment model.
- Limit file size.
- Use immutable generations or locks so writers cannot alter the file during reading.
- Never overwrite the source file if parsing or validation fails.

If a file comes from a backup or remote share, verify the manifest/checksum and origin per system protocol. A hash only detects modification relative to a trusted value; a hash stored alongside a file that can be modified together with the file does not prove origin.

## 25. Testing Filters and Parsers

Create valid fixtures per schema/version alongside intentional failure fixtures:

| Fixture | Expected Outcome |
| --- | --- |
| Valid root DTO | Read and validated successfully |
| Class outside allowlist | Filter rejects before object use |
| Graph too deep | Filter rejects per max depth |
| Too many references | Filter rejects |
| Stream exceeds byte limit | Filter rejects or bounded input rejects |
| Array exceeds limit | Filter rejects |
| File exceeds `MAX_FILE_BYTES` | Rejected before deserialization |
| Wrong root object type | Rejected after `readObject`, not published |
| Null or invalid-length field | Validation rejects |
| Unsupported enum/record version | Rejected per schema policy |
| Truncated file | Reports corruption; no arbitrary defaults applied |
| Invalid file checksum | Rejected before publication |

Verify that the filter is installed before the first `readObject()` call. Use test hooks or instrumentation to confirm classes outside the allowlist never reach business logic.

## 26. Testing Resource Limits and Failure Handling

Also test:

- Empty file or serialization header only.
- Valid header with truncated payload.
- Very long strings.
- Collections exceeding business element limits.
- Many repeated references or deep graphs.
- Many small objects creating a high total reference count.
- Filter rejecting mid-graph.
- Disk full while writing migration output.
- Process crash before/after publish.
- Two processes concurrently attempting to migrate the same file.

Expected outcomes:

- No half-finished objects or files published.
- Source file remains intact when migration has not committed.
- Errors are classified rather than converted into default data.
- Memory and CPU remain properly bounded.
- Retries neither lose nor duplicate data.

## 27. Safe Logging and Monitoring

Logs should record:

- File/store ID and generation.
- Verified format/schema version.
- Expected root type.
- Filter outcome and violated limit category.
- Parser/runtime version.
- File size and stream bytes read.
- Transaction/migration ID.

Never log full serialized bytes, object graphs, credentials, or personal data. Do not log stack traces containing sensitive data if exception messages could carry input contents.

Useful metrics:

- Legacy deserialization count.
- Filter rejections by class/limit.
- Oversized file count.
- Validation failure count.
- Deserialization and migration duration.
- Files converted to the new format.
- Rollback/recovery counts.

Frequent filter rejections can indicate corrupted files, mismatched writer versions, or probing attempts; investigate the source rather than immediately loosening the allowlist.

## 28. Pre-Read Checklist for Object Streams

- [ ] Identify file provenance and write permissions on the storage root.
- [ ] Use native serialization only for legacy data with clear justification.
- [ ] Prefer explicit schema formats and DTOs for new data.
- [ ] Limit file bytes before creating `ObjectInputStream`.
- [ ] Open a stable source via the same file handle; use locks/generations if writers exist.
- [ ] Install `ObjectInputFilter` before `readObject()`.
- [ ] Allowlist exact required classes; reject others by default.
- [ ] Set max depth, references, stream bytes, and array length.
- [ ] Avoid classes with unnecessary custom serialization hooks.
- [ ] Verify root type after deserialization.
- [ ] Validate fields, lengths, enums, and business invariants.
- [ ] Do not publish objects before all validation succeeds.
- [ ] Never load classes by names read from files.
- [ ] Preserve source files if parsing/filtering/validation fails.
- [ ] Have a migration path and atomic publish to a new format.
- [ ] Test unknown classes, oversized graphs, corrupted files, and crashes.

Java object deserialization is a data-processing operation capable of triggering logic across many runtime classes. When file sources cannot be trusted, prefer schema-based formats; if native serialization must be supported, bound the file and object graph, allowlist exact classes with `ObjectInputFilter` before `readObject()`, and validate DTOs before use. A filter is an essential defense layer, yet ultimate safety still depends on allowed classes, formats, file access permissions, and migration/recovery procedures.
