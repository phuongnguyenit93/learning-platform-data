# PropertyValueConverter and Versioned Conversion Context

## 1. When the Same Java Type Needs Multiple Storage Formats

In the **Data Conversion** chapter of **SPRING_DATA_COMMONS**, property-level conversion solves a different requirement from type-pair converters: two properties can both be `String`, yet each property can have its own storage contract.

For example, an order has two properties:

```java
class Order {
    String deliveryNote;
    String customerComment;
}
```

The application wants `deliveryNote` stored in a versioned format so the encoding can evolve later, while `customerComment` remains stored as an ordinary string. Registering a `String -> String` converter over too broad a scope could affect both properties unintentionally.

`PropertyValueConverter` provides an abstraction for value conversion attached to a single property. The converter also receives a context, enabling it to use metadata or capabilities supplied by the store module for that conversion.

This lesson focuses on four questions:

- How does a property-level converter differ from a type-level converter?
- What does the context provide, and where are its limits?
- What must be checked when Spring Data APIs and modules have different versions?
- How to read legacy data and write new data without confusing this with `@Version`?

## 2. Distinguishing Three Meanings of "Version"

Before designing the converter, clearly separate three independent concepts.

| Version kind | Example | Impact on conversion |
| --- | --- | --- |
| Library version | Spring Data Commons and store module versions in the dependency graph | Determines available APIs, registration points, and integration capabilities |
| Data format version | Strings prefixed with `v1:` or `v2:` | Determines how a persisted value is decoded |
| Optimistic locking version | A property annotated with `@Version` in a supporting module | Detects update conflicts according to the module's mechanism |

The context of `PropertyValueConverter` does not equate these three kinds of versions. Upgrading the library version does not automatically upgrade stored data. Having a `@Version` field does not automatically provide a decoding protocol for other fields either.

A proper conversion plan must separately identify: which API is running, which data formats exist in the store, and which update control mechanism is used.

## 3. The `PropertyValueConverter` Contract

The abstraction resides in the package:

```java
import org.springframework.data.convert.PropertyValueConverter;
```

The meaning of the three generic parameters can be read as follows:

```text
PropertyValueConverter<D, S, C>

D: value type in the domain
S: representation type that the converter exchanges with the store's mapping layer
C: valid context type for the converter
```

The two core operations have opposite directions:

```text
read  : S -> D
write : D -> S
```

Examples:

| Domain type D | Storage type S | Intent |
| --- | --- | --- |
| `String` | `String` | One property uses a custom string format |
| Value object | `String` | Persist a business value as a string |
| Domain type | Store-specific value type | Leverage a representation supported by the module/driver |

Type `S` is not necessarily the final bytes on disk. After the converter, the store module or driver may still perform binding, serialization, or specialized representation handling.

### 3.1. Same Type Pair, Different Scope

A type-level converter is typically matched based on source type, target type, and conversion direction in the relevant configuration. A property-level converter is selected for a specific persistent property via the mechanism supported by the module.

The difference is clear when both `D` and `S` are `String`: the `read` and `write` methods still have two distinct roles, while which property uses the converter is a separate configuration decision.

You do not need to turn every `String` in the application into a distinct type just so one field can have a special representation.

### 3.2. Converters Process Values, Not Replace Repositories

`PropertyValueConverter` is not a default hook for all aggregate saving logic. It does not handle pagination, create indexes, open transactions, or alter the repository CRUD contract.

Spring Data's shared abstractions help organize repositories and metadata, but actual conversion capabilities still depend on the store module performing the mapping.

## 4. What Is `ValueConversionContext`?

The shared context is represented through `ValueConversionContext`:

```java
import org.springframework.data.convert.ValueConversionContext;
```

A converter that does not require store-specific APIs can use the form:

```java
PropertyValueConverter<String, String, ValueConversionContext<?>>
```

The context lets the converter receive information tied to the conversion call. Property metadata is a key point: the converter can know which property it is processing instead of inferring from class names or a global variable.

Example of accessing the property name:

```java
String propertyName = context.getProperty().getName();
```

This value is useful when creating error messages with a clear location. If multiple properties share one converter, the error can point to the exact property causing the issue.

### 4.1. Capabilities to Check by API and Module

Depending on the API and implementation, the context may provide mechanisms to delegate reading/writing another value or access additional related data. Do not infer that every context supports the exact same set of operations.

| Need | Approach |
| --- | --- |
| Read property metadata | Use the context's metadata contract |
| Delegate another conversion | Check methods and implementations supported by the active version |
| Read another property's value | Determine if supported, which layer the value belongs to, and which direction it is available in |
| Obtain current tenant, user, or request | Design an explicit context source; do not assume conversion context carries this by default |
| Mutate aggregate or transaction | Use appropriate mechanisms at the application/mapping layer; do not treat this as a default context responsibility |

A method existing on an interface is not enough to prove the module's implementation fully performs that operation. Check both the contract and actual capabilities.

### 4.2. The Context Is Not the Entire Object Graph

If `deliveryNote`'s format depends on a `schemaVersion` in an adjacent field, you must answer these questions:

- Can the context read that field on both the write path and the read path?
- Is the retrieved value the domain value or the representation currently sitting in the store?
- How is it handled if the property is absent or omitted from a projection?
- Does it depend on property materialization order?
- Do native queries or aggregations pass through the same context?

Do not assume the converter runs after the entire entity is fully assembled. A simpler option for some problems is embedding the version marker directly inside the value being decoded.

### 4.3. Avoid Delegating Back into the Currently Executing Conversion Path

If the context allows delegation, do not unconditionally call back into the same property and the same conversion. That can route back to the current converter and cause recursion.

Only delegate when you clearly understand the type pair, processing path, and termination condition. If the logic only requires a pure string transformation, executing it directly is usually easier to verify.

## 5. Checking Version Compatibility Before Configuring

Seeing `PropertyValueConverter` in dependencies does not prove the store module uses that feature on every read/write path.

Check the following compatibility layers:

| Layer to check | Specific question |
| --- | --- |
| Dependency graph | Do Commons and the store module belong to a compatible version set? |
| Commons API | Which generics, annotations, factories, and null mechanisms exist in the active version? |
| Store integration | Does the module's mapper support property conversion? |
| Registration point | Which annotation, registry, factory, or custom configuration does the module use? |
| Runtime context | What context type is passed in, and which operations are supported? |
| Data access paths | How do save, load, query, projection, update, and aggregation behave? |

In an application whose dependencies are managed by Spring Boot or a BOM, evaluate the version set provided by that management mechanism. Upgrading Commons alone to get a newer API can cause API mismatches with the remaining modules.

This lesson does not assign a single numeric version milestone across all stores. When implementing, check the documentation/API of the exact dependency set used by the project, then confirm with integration tests on that module.

### Distinguishing Commons from JPA Provider Mechanisms

Do not assume a Commons conversion annotation controls Spring Data JPA column writes. JPA providers have their own mapping and conversion mechanisms, such as JPA attribute converters when appropriate.

Sharing repository abstractions does not mean modules share the entire persistence pipeline. An example working with a document module does not automatically become a configuration recipe for JPA, JDBC, or Redis.

## 6. Designing a Versioned Data Format

Suppose `deliveryNote` in the domain remains a string. The application has two storage formats:

| Format | Stored data | Read rule |
| --- | --- | --- |
| `v1` | `v1:` plus literal content | Strip prefix to obtain domain string |
| `v2` | `v2:` plus Base64 URL-encoded UTF-8 content | Decode payload into domain string |

Transition policy:

- Read both `v1` and `v2`.
- Every new write produces `v2`.
- Unsupported prefixes must produce a clear error.
- Malformed `v2` payloads must be rejected.
- Do not treat unprefixed strings as a known format automatically.

Base64 in this example is a data representation to illustrate conversion, not security encryption.

### 6.1. Why Embed the Version in the Value Itself?

The converter only needs the value being read to determine how to decode it. It does not depend on whether the context can read another `schemaVersion` field.

This is not mandatory for every system. With document structures or schemas that have dedicated metadata, a different design may be needed. What matters is that the version source is unambiguous and available on the exact read path.

### 6.2. Concrete Representation Example

For the domain value `hello`:

```text
Legacy data: v1:hello
New data:    v2:aGVsbG8
Domain after reading: hello
```

A domain string starting with `v1:` or `v2:` is still just user content on the write direction. The converter always encodes the full content and prepends the storage prefix on the outside. Thus it does not confuse domain content with format metadata when writing.

## 7. Implementing a Converter Independent of Store-Specific Context

The example below uses `PropertyValueConverter`, metadata from the context, and JDK APIs. It illustrates conversion logic; registration and converter invocation must still be supported by the store module.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

import org.springframework.data.convert.PropertyValueConverter;
import org.springframework.data.convert.ValueConversionContext;

public final class VersionedNoteConverter
        implements PropertyValueConverter<
                String, String, ValueConversionContext<?>> {

    private static final String V1 = "v1:";
    private static final String V2 = "v2:";

    @Override
    public String read(String value, ValueConversionContext<?> context) {
        if (value.startsWith(V1)) {
            return value.substring(V1.length());
        }

        if (value.startsWith(V2)) {
            return decodeV2(value.substring(V2.length()), context);
        }

        throw invalid(context, "unsupported or missing format version", null);
    }

    @Override
    public String write(String value, ValueConversionContext<?> context) {
        String payload = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(value.getBytes(StandardCharsets.UTF_8));

        return V2 + payload;
    }

    private String decodeV2(
            String payload,
            ValueConversionContext<?> context) {

        try {
            byte[] bytes = Base64.getUrlDecoder().decode(payload);

            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();
        } catch (IllegalArgumentException | CharacterCodingException ex) {
            throw invalid(context, "invalid v2 payload", ex);
        }
    }

    private IllegalArgumentException invalid(
            ValueConversionContext<?> context,
            String reason,
            Throwable cause) {

        String propertyName = context.getProperty().getName();

        return new IllegalArgumentException(
                "Cannot convert property '" + propertyName + "': " + reason,
                cause
        );
    }
}
```

### 7.1. Decisions in the Code

**The read direction accepts multiple versions.** The converter picks the algorithm based on the stored representation's prefix. It does not pick based on the current library version or `@Version`.

**The write direction only produces one canonical format.** Every write generates `v2`, keeping new data consistent. That does not automatically backfill records that have not been rewritten.

**UTF-8 is specified explicitly.** The converter does not rely on the operating system's default charset. The decoder is configured to reject invalid UTF-8 bytes rather than silently replacing characters.

**The context serves property information.** When an error occurs, the message states the persistent property name. The example does not need to access adjacent fields or cast the context to a store-specific implementation.

**The converter holds no per-record state.** There are no `lastVersion`, `currentEntity`, or shared payload fields. Each invocation determines the format solely from the input parameter.

### 7.2. Intentionally Chosen Limits

The converter does not guess unprefixed strings, does not ignore corrupt payloads, and does not turn unknown formats into empty strings. These decisions prevent data errors from being masked by an apparently valid value.

If the system genuinely has an unprefixed legacy format, add a branch with clear recognition rules, a support sunset timeline, and a migration plan. Do not use a broad fallback branch to swallow all decoding errors.

## 8. Attaching the Converter to the Right Property

In modules and versions supporting this annotation mechanism, the intent to attach a converter can be expressed with `@ValueConverter`:

```java
import org.springframework.data.convert.ValueConverter;

class Order {

    @ValueConverter(VersionedNoteConverter.class)
    private String deliveryNote;

    private String customerComment;
}
```

Only `deliveryNote` is designated to use the converter. `customerComment` has no such designation in the example.

This snippet only shows the relevant mapping part, not a complete entity or repository for a specific store. Identifiers, object instantiation, and module configuration must be added according to the real project.

### 8.1. Annotations Do Not Create Support in the Module Automatically

For the configuration to take effect, the mapper must support detecting the annotation and using the corresponding property conversions mechanism. If the version/module lacks that integration, compiling code does not guarantee values are converted when saved.

Components such as `PropertyValueConversions` and property converter factories belong to the related infrastructure. APIs to create, compose, and register these components must be verified per version/module; do not apply a bean configuration snippet from another store just because class names match.

### 8.2. Converter Instantiation and Dependency Injection

The converter in the example has no dependencies and can be instantiated via a no-arg constructor. That lowers requirements on the instantiation mechanism.

If a converter needs a service, check whether the module's factory or configuration point retrieves converters from the container. Merely placing a component annotation on the class is not enough to assert that the mapper will use the injected instance.

Do not assume each conversion creates a new converter either. Design converters to be safely shared: immutable configuration, temporary variables scoped to methods, and no per-call context stored in fields.

### 8.3. Do Not Arbitrarily Replace the Module's Conversions

If the module already provides custom conversions or default configuration, adding property conversions must preserve those parts via the appropriate extension point. Replacing the entire configuration can lose converters or type recognition needed by the store.

`SimpleTypeHolder`, type-level custom conversions, and property conversions are related in the mapping infrastructure, but are not three names for the same registry. Adding a type to the holder does not attach a converter to a property. Attaching a converter to a property does not mean changing global handling of that Java type either.

## 9. `null`, Empty Strings, and Absent Properties

The `PropertyValueConverter` API has `readNull` and `writeNull` hooks to express null handling. When not overridden, the default contract of these hooks preserves null results.

The `read` and `write` methods in the example are written for non-null inputs. Do not call them directly with null and conclude that is the null behavior of the entire mapping infrastructure.

### 9.1. Example Policy

| State | Meaning | Policy |
| --- | --- | --- |
| Domain `null` | No note present | Keep null per null hooks and module rules |
| Domain `""` | Empty string present | Write as `v2:` |
| Stored `v1:` | Version 1 with empty content | Read as `""` |
| Stored `v2:` | Version 2 with empty payload | Read as `""` |
| Stored unprefixed empty string | Violates format contract | Reject |
| Property absent from data | No value at that structure | Depends on the module's read rules |

Null and empty string are two different states. Whether the store omits null fields, stores explicit nulls, or applies a default value is not decided solely by this converter code.

### 9.2. Missing Does Not Default to Calling `readNull`

A projection may omit the property. A document may lack the field. A row may have a null column. Those cases do not necessarily travel through the same mapper branch.

If the application needs to distinguish missing, null, and empty, check how the module represents them and test the exact query/projection type in use. Do not assume every missing property causes the converter to be invoked.

### 9.3. Sentinels Require Separate Consideration

You can design `writeNull` to return a sentinel value when allowed by the API/module, but then that sentinel becomes part of the data schema. Collisions with valid values must be prevented and how queries express null must be checked.

The current example preserves null to avoid introducing an unnecessary data state.

## 10. Read Compatibility Does Not Mean Query Compatibility

This is the easiest point to overlook during data version transitions.

Suppose the store contains both records:

```text
Record A: deliveryNote = v1:hello
Record B: deliveryNote = v2:aGVsbG8
```

Reading both through the converter yields the domain value `hello`. However, equality queries typically compare against the persisted representation, rather than reading every record and calling the converter in Java to compare.

If the module's query path uses write-direction conversion, the parameter `hello` becomes `v2:aGVsbG8`. In that case, Record A may not be found by a single equality predicate.

| Capability | Guaranteed solely by a converter that reads both versions? |
| --- | --- |
| Reading `v1` records to domain | Yes, if the read path calls the converter and data is valid |
| Reading `v2` records to domain | Yes, under the same condition |
| Equality query finding both `v1` and `v2` | No |
| Sorting by domain string order | No |
| Querying by domain content prefix | No |
| Old indexes updating automatically to new format | No |

### 10.1. Check Each Query Path

A derived query method, a hand-written query, an aggregation, and a projection may each map values differently. Do not infer the behavior of all of them just because `save` and `findById` work.

For each path the application uses, know:

- Do query parameters go through property conversion?
- Which property is used to select the converter?
- Are returned results materialized into domain properties?
- Do field-level updates or direct driver operations bypass the converter?

### 10.2. Transition Strategies for Queries

Depending on store capabilities and application requirements, you can choose:

- Backfill old data so queries operate on a single uniform representation.
- Use explicit query conditions for both old and new representations during the transition period.
- Add a search field with a stable format if the application contract requires it.

Each option impacts indexes and compatibility. Building multi-representation queries must account for how the module processes parameters to avoid the converter re-transforming an already formatted string.

For sorting and range queries, Base64 does not preserve the lexicographical order of domain strings. If those operations are needed, choose a storage representation that supports them or design an appropriate field.

## 11. Data Migration Plan from `v1` to `v2`

A transition roadmap may include:

1. Deploy a reader that understands both `v1` and `v2`.
2. Ensure still-active application versions can read the format that will be written.
3. Switch the writer to `v2` once compatibility is guaranteed.
4. Handle query requirements during the period when data has multiple versions.
5. Backfill remaining `v1` values in a way that is safe under concurrent updates.
6. Confirm old data has been processed before considering dropping `v1` read support.

These are logical phases; the number of releases depends on the system. The converter example in this lesson represents the state where the reader already supports both and the writer chooses `v2`. It is not sufficient on its own for a rolling deployment with an old application version that only understands `v1`.

### 11.1. Do Not Overwrite Business Updates During Backfill

A migration job might read an old value, then write it back while a user has already edited the note. Without proper guard conditions, it can overwrite the newer record with old content.

Use conditional updates or the store's concurrency mechanism by design. If using `@Version`, understand whether the active update path enforces the module's version check; direct driver operations may have a different contract from repository save.

### 11.2. Reading Does Not Automatically Upgrade Data

The converter's `read` returns a domain value; it does not automatically rewrite the record as `v2`. Merely reading an entity is not a migration job.

Whether a subsequent save call rewrites this field also depends on the module, operation type, and update strategy. Do not rely on incidental side effects of a business flow as the sole backfill plan.

### 11.3. Rollback Requires Ability to Read the New Format

If the old version only reads `v1`, rolling back after the new version has written `v2` can leave the application unable to read data. The release plan must establish the compatibility window and recovery capability before switching the writer.

## 12. Verification Across Three Layers

The scenarios below serve as a guide when implementing in a real project; this lesson does not report test results run against a specific store.

### 12.1. Conversion Logic Layer

| Input or operation | Expected result |
| --- | --- |
| `read("v1:hello", context)` | `hello` |
| `read("v2:aGVsbG8", context)` | `hello` |
| `write("hello", context)` | `v2:aGVsbG8` |
| `read(write(text, context), context)` | Equals `text` for valid Unicode strings |
| `read("v3:hello", context)` | Error: unsupported format version |
| `read("hello", context)` | Error: missing version |
| `read("v2:%%%", context)` | Payload error |
| `read("v2:_w", context)` | Error due to bytes not forming valid UTF-8 |
| `readNull(context)` by default | Null |
| `writeNull(context)` by default | Null |

When testing the converter's error branches, the context must supply property metadata because the code uses the property name to build the message. Tests should not pass a null context and skip the error path.

### 12.2. Mapping Integration Layer

A useful scenario should confirm:

- Saving `deliveryNote` changes the representation exactly per contract.
- `customerComment`, without a converter designation, still undergoes normal mapping.
- Reading `v1` and `v2` records produces the right domain values.
- Null, empty string, and absent properties are handled according to the chosen rules.
- The converter is genuinely obtained from the intended factory/configuration.

Testing the converter instance directly cannot detect that the module ignores the annotation or that the mapper uses a different configuration.

### 12.3. Query and Deployment Layer

Test against data containing both versions:

- Derived queries or queries actually used by the application.
- Projections with and without `deliveryNote`.
- Field-level updates, bulk updates, or direct driver paths if present.
- Queries requiring index usage and sort/range behavior.
- Scenarios where an older application version reads data written by the newer version during rollout.

The purpose is to verify the application contract, not merely confirm a converter method returns the expected string.

## 13. Common Pitfalls

| Symptom | Cause to inspect | How to isolate |
| --- | --- | --- |
| Annotation is in code but data stays unchanged | Module/version lacks property conversion integration, or write path bypasses mapper | Identify actual mapper and registration point |
| Multiple string fields change format | Type-level conversion used over too broad a scope | Inspect registration scope and targeted properties |
| Converter lacks required dependencies | Factory creates a different instance from the container's | Check instantiation mechanism and bean lookup capability |
| Converter needs an adjacent field but cannot get it | Context lacks support or read path omits that field | Evaluate context contract and version source design |
| Legacy data reads fine but queries find nothing | Data has multiple storage representations | Check post-mapping parameters and migration plan |
| Null throws errors when calling converter directly | Bypassed null hooks in test approach | Separately verify null contract and mapper invocation |
| Recursion or stack overflow error | Delegated back into the same conversion path | Trace call path and termination conditions |
| Result depends on previous record | Converter stores per-request/entity state in shared fields | Move temporary state to invocation scope |
| API linkage errors after dependency upgrade | Version mismatch between Commons and store module | Restore compatible dependency set |

Do not fix errors by silently returning the original data in every case. With versioned formats, an uncontrolled fallback can turn corrupt data into an apparently valid domain value.

## 14. Comprehension Self-Check

**Why might a shared `Converter<String, String>` be unsuitable for the example?**

Because the requirement belongs only to `deliveryNote`. An overly broad type pair cannot express which field needs a custom format. Property conversion expresses that scope more clearly in a supporting module.

**Does the context automatically tell you the schema version of the entire record?**

There is no such general guarantee. A specific version source and module-supported access capability are required. In the example, the version resides right inside the stored value.

**Can `@Version` be used to choose the decoding algorithm instead of a prefix?**

Do not equate the two mechanisms. `@Version` serves concurrency control under the module's contract, whereas format versioning is an application-designed data reading contract.

**Is having `@ValueConverter` alone enough to conclude the feature works?**

No. You need module/version support, instantiation configuration, and a mapping path that actually invokes the converter.

**Why is being able to read `v1` and `v2` still not enough for equality queries?**

Because queries usually compare stored representations. Two different representations can yield the same domain value after reading while still differing when compared by the store.

**Does switching the writer to `v2` automatically migrate all legacy data?**

No. Legacy data must be handled by an appropriate update/backfill plan that accounts for queries and concurrent updates.

## 15. Application Principles

Use `PropertyValueConverter` when a persistent property needs its own conversion contract and the active module provides appropriate support. Clarify the domain type, representation type, read/write directions, and null handling before configuring.

Use the context strictly within the confirmed capabilities of the version/module; do not assume it contains the entire entity or application state. When a data representation is versioned, separately design legacy data reading, new write policies, queries, and migration.

A complete implementation must align **property scope, conversion logic, store integration, and data compatibility**. The fact that a converter compiles or converts properly when called directly only verifies one part of that contract.