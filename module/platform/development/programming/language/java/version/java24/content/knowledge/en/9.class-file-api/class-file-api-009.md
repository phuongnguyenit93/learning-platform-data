# Preserving or Handling Attributes When Transforming Classes

> **Scope and Currency (29/11/2026).** The Class-File API in `java.lang.classfile` became a **standard API in Java 24** ([JEP 484](https://openjdk.org/jeps/484)) and continues to be supported on JDK 25–27. This lesson uses examples running on **JDK 25 LTS or newer**, without needing `--enable-preview`. Non-LTS Java 24 is cited as the standardization milestone, not as a recommendation for choosing JDK 24 as a new runtime. Content uses only currently applicable APIs: `ClassFile`, `ClassModel`, `ClassTransform`, `Attribute`, `AttributeMapper`, and attribute-processing options.

## 1. Why Must Class Transformations Care About Attributes?

A class file does not consist solely of class name, fields, methods, and bytecode. Per [Java Virtual Machine Specification §4.7](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html#jvms-4.7), **attributes** are metadata structures attached at locations such as classes, fields, methods, code, or record components. Some attributes directly affect runtime behavior; others serve reflection, generic signatures, debuggers, frameworks, analysis tools, and builds.

Examples of attribute groups:

| Location / Purpose | Common Examples | Why Consider During Transform? |
|---|---|---|
| Class | `SourceFile`, `NestMembers`, `PermittedSubclasses`, `Record` | Related to source mapping, nesting relationships, sealed hierarchies, and record metadata. |
| Field / method | `Signature`, `RuntimeVisibleAnnotations`, `RuntimeInvisibleAnnotations`, `Deprecated` | May be read by compilers, reflection, frameworks, serialization, or API-checking tools. |
| Method body (`Code`) | `StackMapTable`, `LineNumberTable`, `LocalVariableTable` | Related to bytecode verification, debug info, and instruction-location mapping. |
| Constant pool / linkage | `BootstrapMethods` | Related to `invokedynamic` and dynamic constants; cannot be treated as bytes independent of the class. |
| Vendor-specific tools | Custom or unknown attributes (`custom` or `unknown`) | Payloads may reference the constant pool, bytecode offsets, or structures the Class-File API does not know how to adjust. |

**The challenge:** bytecode instrumentation tools, optimizers, bytecode generators, or library-processing tools must determine which metadata to **keep unchanged**, which to **regenerate for the new structure**, which to **drop**, and when to **understand a custom format** and rewrite it.

After this lesson, you will be able to:

1. Read attribute lists of classes, fields, and methods via `ClassModel`, `FieldModel`, and `MethodModel`.
2. Write transforms that preserve elements by default and transforms that drop a specific attribute without unintentionally losing metadata.
3. Distinguish `PASS_ALL_ATTRIBUTES`, `DROP_UNKNOWN_ATTRIBUTES`, and `DROP_UNSTABLE_ATTRIBUTES`; understand `AttributeStability`.
4. Know when to register an `AttributeMapper` for custom attributes rather than blindly copying payloads.
5. Design a verification workflow covering **round-trip, verifier, metadata, and runtime/framework** checks after transformation.

## 2. Reading Attributes via the Class-File API Model

Input to the API is a `byte[]` or `.class` path; the model is created via:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;

ClassFile cf = ClassFile.of();
ClassModel model = cf.parse(classBytes);
```

Models follow a hierarchy and most data is decoded **lazily** (*lazy parsing*). You can use:

- `ClassModel.attributes()` to get the list of attributes attached to the class.
- `FieldModel.attributes()` to inspect attributes of each field.
- `MethodModel.attributes()` to inspect attributes of each method.
- `AttributedElement.findAttribute(Attributes.sourceFile())` to look up a known attribute when expecting at most one instance.
- `AttributedElement.findAttributes(mapper)` when the format allows multiple instances with the same name.
- `Attribute.attributeName().stringValue()` to check an attribute's name.

**Important note:** not every attribute appears as a standalone `ClassElement`, `MethodElement`, or `CodeElement` during tree traversal. `BootstrapMethods` is handled in association with the constant pool; `LineNumberTable`, `LocalVariableTable`, `LocalVariableTypeTable`, and `StackMapTable` are tightly bound to code structure and may be represented as pseudo-instructions, code metadata, or regenerated outputs. To preserve debug information, check options for debug/line numbers as well, rather than merely counting attributes directly attached to the class.

For attributes with known structure, `java.lang.classfile.attribute` provides models such as `SourceFileAttribute`, `RuntimeVisibleAnnotationsAttribute`, and `SignatureAttribute`. Corresponding mappers live in `Attributes`; they know how to read and rewrite symbol/constant-pool references according to each attribute's schema.

### Three Categories to Identify

| Category | Modeled As | Typical Handling |
|---|---|---|
| **Standard / recognized** | Concrete model with built-in mapper in `Attributes` | Keep if contract-safe; regenerate/update when transforms alter referenced content. |
| **Custom understood by the tool** | Subclass of `CustomAttribute<T>` with a tool-registered `AttributeMapper<T>` | Parse with structural understanding, remap references as needed, and re-serialize per known schema. |
| **Unknown** | `UnknownAttribute` holding raw `byte[]` `contents()` | Can be kept verbatim if proven safe or dropped per policy; **cannot automatically update references of unknown format**. |

An **unknown** attribute does not mean an unnecessary one. It could be specialized metadata for a build tool, framework, or JVM language. Dropping it without checking can break downstream consumers.

## 3. Preservation Involves Two Distinct Decisions

There are two decision layers:

**Layer 1 — transformation logic:** `ClassTransform` receives each `ClassElement` and decides whether to forward it to `ClassBuilder`, replace it, or omit it. For example:

```java
ClassFile cf = ClassFile.of();
ClassModel original = cf.parse(input);

// Forward all elements: no intentional class edits.
byte[] copy = cf.transformClass(original, ClassTransform.ACCEPT_ALL);
```

`ClassTransform.ACCEPT_ALL` means **the transform itself drops no elements**. It is equivalent to another transform calling `builder.with(element)` for every class-level element it receives; it does not mean the output is guaranteed to be byte-for-byte identical to the input. The Class-File API may rewrite representations, the constant pool, certain metadata, or related elements according to its contract and options.

**Layer 2 — policy for attributes of questionable stability:** construct a context via `ClassFile.of(AttributesProcessingOption.X)`. The default is **`PASS_ALL_ATTRIBUTES`**, meaning **attempt to retain all original attributes** during a transform. However, keeping raw metadata does not guarantee preserving its **meaning** if the transform changed interface indices, code positions, type structures, or references the library cannot track.

For instance, a custom attribute might embed a numeric constant-pool index directly. When building a new constant pool, indices can shift. If the API does not know the payload contains that reference, keeping the raw `byte[]` can point the attribute at the wrong entry; standard bytecode verifiers might not detect it.

## 4. The Three `AttributesProcessingOption` Policies

`ClassFile.AttributesProcessingOption` (note plural **Attributes**) has three values available since Java 24 and still documented in Java 25/27:

| Option | Behavior During **Transform** | When to Consider |
|---|---|---|
| `PASS_ALL_ATTRIBUTES` | **Default**: preserves original attributes, including `UNKNOWN` and `UNSTABLE` attributes. | Minimal-change round-trips, requirements to preserve metadata, ability to verify semantics post-transform. |
| `DROP_UNKNOWN_ATTRIBUTES` | Drops attributes with `AttributeStability.UNKNOWN`. Known `UNSTABLE` attributes may still be kept. | Tool does not understand unknown payloads, risk of post-transform corruption exists, and loss of unknown metadata is accepted. |
| `DROP_UNSTABLE_ATTRIBUTES` | Drops attributes with stability **`UNSTABLE` or higher**, including `UNKNOWN`. | Transform heavily alters untracked structures and product policy permits dropping this metadata. |

Example selecting contexts:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;

ClassFile preserve = ClassFile.of(
        ClassFile.AttributesProcessingOption.PASS_ALL_ATTRIBUTES);

ClassFile dropUnknown = ClassFile.of(
        ClassFile.AttributesProcessingOption.DROP_UNKNOWN_ATTRIBUTES);

ClassFile dropUnstable = ClassFile.of(
        ClassFile.AttributesProcessingOption.DROP_UNSTABLE_ATTRIBUTES);

byte[] result = preserve.transformClass(
        preserve.parse(input), ClassTransform.ACCEPT_ALL);
```

Variables `dropUnknown` and `dropUnstable` in the snippet merely illustrate selecting the option; to apply them, call `transformClass` on the corresponding context. **Do not** treat `DROP_UNSTABLE_ATTRIBUTES` as making output "completely safe": dropping metadata can alter reflection, annotation processing, frameworks, debug info, or external JVM consumers.

### Five Levels of `AttributeMapper.AttributeStability`

A mapper declares how much its payload depends on other parts of the class file:

| Level | What Does the Payload Depend On? | Effect During Transform |
|---|---|---|
| `STATELESS` | Contains only self-contained data; references nothing outside the attribute name. | Payload can be copied directly even when class/constant-pool structure changes (if format is truly independent). |
| `CP_REFS` | References the constant pool or `BootstrapMethods`. | Can copy directly if constant-pool indices remain compatible; if pool changes, must **decode and rewrite indices**. |
| `LABELS` | Also references bytecode positions inside `Code`. | When code offsets/labels change, must open model, remap labels, and serialize accurately. |
| `UNSTABLE` | References structures the library does not manage or cannot fully adjust automatically. | Even when re-decoded, some references may become invalid post-transform; must evaluate case-by-case. |
| `UNKNOWN` | Format/payload is not understood. | Cannot determine dependencies; can keep/drop per policy, but **cannot validate payload correctness**. |

**Stability is not a quality ranking of data.** It describes how safely an attribute can be copied or adjusted when a class changes. Picking the wrong stability on a custom mapper can produce invalid output even if the transform throws no exceptions.

## 5. Complete Hands-On: Auditing and Round-Tripping Attributes

Goal: **read a class**, inspect attributes on class/field/method, selectively transform, and **compare before–after**. All commands use `JDK 25 LTS` or a newer JDK still supporting `--release 25`. No bytecode frameworks outside the JDK are used.

### 5.1. Creating an Input Class

Create **`Sample.java`**:

```java
@Deprecated
public class Sample {
    @Deprecated
    public int count = 7;

    @Deprecated
    public String message() {
        return "count=" + count;
    }
}
```

Compile with debug metadata:

```bash
javac --release 25 -g Sample.java
javap -v -p Sample.class
```

`javap -v` reveals attributes such as `SourceFile`, `Deprecated`, `RuntimeVisibleAnnotations`, along with compiler-generated code/debug metadata. The exact list depends on the compiler, `-g` option, and source structure; do not treat one fixed list as a contract across all compilers.

### 5.2. Writing the `AttributeAudit.java` Tool

The program below supports four modes:

- `keep`: passes through all class elements using the default `PASS_ALL_ATTRIBUTES` policy.
- `drop-unknown`: tells the API to drop unknown attributes during transformation.
- `drop-unstable`: tells the API to drop both unstable and unknown attributes during transformation.
- `drop-source`: **explicitly** drops class-level `SourceFileAttribute` while keeping remaining elements; this intentionally contrasts **attribute-type filtering** with **stability options**.

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.AttributedElement;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.attribute.SourceFileAttribute;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class AttributeAudit {
    static List<String> names(AttributedElement element) {
        return element.attributes().stream()
                .map(Attribute::attributeName)
                .map(name -> name.stringValue())
                .sorted()
                .toList();
    }

    static void describe(String title, ClassModel model) {
        System.out.println(title);
        System.out.println("  class: " + names(model));
        for (FieldModel f : model.fields()) {
            System.out.println("  field " + f.fieldName().stringValue()
                    + ": " + names(f));
        }
        for (MethodModel m : model.methods()) {
            System.out.println("  method " + m.methodName().stringValue()
                    + ": " + names(m));
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: AttributeAudit input.class output.class "
                    + "keep|drop-unknown|drop-unstable|drop-source");
        }

        Path input = Path.of(args[0]).toAbsolutePath().normalize();
        Path output = Path.of(args[1]).toAbsolutePath().normalize();
        if (input.equals(output)) {
            throw new IllegalArgumentException("Do not overwrite the input");
        }

        String mode = args[2];
        ClassFile.AttributesProcessingOption option = switch (mode) {
            case "keep", "drop-source" ->
                ClassFile.AttributesProcessingOption.PASS_ALL_ATTRIBUTES;
            case "drop-unknown" ->
                ClassFile.AttributesProcessingOption.DROP_UNKNOWN_ATTRIBUTES;
            case "drop-unstable" ->
                ClassFile.AttributesProcessingOption.DROP_UNSTABLE_ATTRIBUTES;
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + mode);
        };

        ClassTransform transform = mode.equals("drop-source")
                ? ClassTransform.dropping(
                        e -> e instanceof SourceFileAttribute)
                : ClassTransform.ACCEPT_ALL;

        ClassFile cf = ClassFile.of(option);
        ClassModel before = cf.parse(Files.readAllBytes(input));
        byte[] changed = cf.transformClass(before, transform);
        ClassModel after = cf.parse(changed);

        describe("BEFORE", before);
        describe("AFTER", after);

        var problems = cf.verify(changed);
        if (!problems.isEmpty()) {
            throw new IllegalStateException(
                    "Class verification failed: " + problems);
        }

        Files.createDirectories(output.getParent());
        Files.write(output, changed);
        System.out.println("Wrote " + output);
    }
}
```

**Code explanation:** `AttributedElement` is the shared abstraction for class/field/method; `attributes()` returns metadata directly attached to that entity. `ClassTransform.dropping(...)` drops only `ClassElement` items matching the predicate. Here `SourceFileAttribute` is a `ClassElement`, so dropping it leaves fields/methods untouched. Meanwhile, `AttributesProcessingOption` applies keep/drop policy for attributes of sensitive stability during transformation.

### 5.3. Compiling, Running, and Comparing

In the directory containing `Sample.java` and `AttributeAudit.java`:

**PowerShell (Windows):**

```powershell
javac --release 25 -g Sample.java AttributeAudit.java
java AttributeAudit Sample.class out/keep/Sample.class keep
java AttributeAudit Sample.class out/no-source/Sample.class drop-source
javap -v -p out/keep/Sample.class
javap -v -p out/no-source/Sample.class
```

**Bash (Linux/macOS):**

```bash
javac --release 25 -g Sample.java AttributeAudit.java
java AttributeAudit Sample.class out/keep/Sample.class keep
java AttributeAudit Sample.class out/no-source/Sample.class drop-source
javap -v -p out/keep/Sample.class
javap -v -p out/no-source/Sample.class
```

**Expected observations:**

- In `keep` mode, the class/field/method attribute reports for `BEFORE` and `AFTER` should match, even though the output file **need not be byte-for-byte identical to the input**.
- In `drop-source` mode, the `SourceFile` attribute is gone from the class-level section of the output; remaining attributes on `Sample` are not intentionally removed by the transform.
- Running `drop-unknown` or `drop-unstable` on a normal `javac`-compiled `Sample` class **may show no difference**: if no `UNKNOWN`/`UNSTABLE` attributes are present at the relevant locations, there is nothing to drop. To demonstrate those policies in action, use inputs containing those attribute kinds.
- `javap -v` helps inspect the class-file representation; an error-free `cf.verify(changed)` is a **necessary condition**, not sufficient to conclude all custom metadata remains semantically valid.

Do not replace the deployed original immediately after this step. Outputs must be packaged in a separate test build, checked via hashes/logs, behavior-tested, and released only with compatibility evidence.

## 6. When Transforms Alter Structure: Keeping Can Become Wrong

Consider four common structural modifications:

| Transformation | Attributes to Review | Risk of Blind Retention |
|---|---|---|
| Add/remove/reorder methods, fields | `Signature`, annotations, parameter metadata, custom references | Metadata no longer matches the API or consumers read the wrong target. |
| Change instructions or label positions | `LineNumberTable`, `LocalVariableTable`, `StackMapTable`, type annotations with target offsets | Debug mapping, local variables, stack-map verification, or annotation targets break. |
| Modify constant pool | `SourceFile`, `Signature`, annotations, custom attributes containing CP indices | Raw integer indices in payloads may point to wrong entries if not remapped. |
| Change interfaces, type parameters, nesting relationships | Type annotations, `InnerClasses`, `NestMembers`, `PermittedSubclasses`, or custom metadata | Metadata may rely on indices/ordinals the API cannot automatically validate. |

**The Class-File API does not guarantee fixing every reference in every attribute.** For known attributes that depend only on CP or code labels, the API has mechanisms to convert models and rewrite indices as needed. However, some **UNSTABLE** attributes (e.g., cases of type annotations referencing altered structures) contain data the library does not fully manage. Keeping them may be requested to preserve info, yet "present in output file" must not be equated with "semantically valid metadata."

### Constant Pool: `SHARED_POOL` and `NEW_POOL`

`ClassFile.ConstantPoolSharingOption` defaults to **`SHARED_POOL`** in `transformClass`: the new constant pool extends the old pool, stabilizing original indices and reducing rewriting. You can choose **`NEW_POOL`** to build a fresh constant pool during transformation, in which case old indices will not necessarily match new indices.

```java
ClassFile shared = ClassFile.of(
        ClassFile.ConstantPoolSharingOption.SHARED_POOL);

ClassFile fresh = ClassFile.of(
        ClassFile.ConstantPoolSharingOption.NEW_POOL);

byte[] sharedBytes = shared.transformClass(
        shared.parse(input), ClassTransform.ACCEPT_ALL);
byte[] freshBytes = fresh.transformClass(
        fresh.parse(input), ClassTransform.ACCEPT_ALL);
```

This snippet illustrates **the effect of constant-pool policy**, not a recommendation to use `NEW_POOL` merely to shrink output size. For recognized attributes with `CP_REFS` stability, the API can decode/rewrite references. For an `UnknownAttribute` hiding indices inside its payload, the API **does not know** the remapping rules; thus switching pools can corrupt unknown contents. Even `SHARED_POOL` does not prove an unknown attribute is safe if code offsets or other structures changed.

### Code Metadata Is Not Always a Standalone Attribute

When transforming code, info such as line numbers or local-variable scopes is modeled in association with `CodeModel`/pseudo-instructions. Current documentation provides dedicated options:

- `ClassFile.DebugElementsOption`: controls handling of debug elements, such as local-variable info.
- `ClassFile.LineNumbersOption`: controls line-number metadata.
- `ClassFile.StackMapsOption`: controls stack-map generation where required.

**Do not use `ClassModel.attributes().size()` alone to judge "all attributes were preserved"**, because much metadata lives under `Code` or is handled by the API as part of special structures. After editing control flow or bytecode, test both the verifier and debugger on the output rather than comparing attribute names alone.

## 7. Custom Attributes: When Is `AttributeMapper` Needed?

Suppose an internal tool attaches an attribute named `AcmePolicy` to a class whose payload contains:

```text
u2 policyNameConstantPoolIndex
u2 methodStartOffset
u1 flags
```

This is solely a **hypothetical illustrative format**, not a JVM attribute. The payload references both the constant pool and a bytecode offset; keeping it verbatim after the tool edits code or rebuilds the pool can corrupt indices. Viable policies:

1. If you **own the format** and must preserve the metadata, define a `CustomAttribute<T>` subclass and implement `AttributeMapper<T>`.
2. The mapper specifies `name()` to recognize the attribute, `readAttribute(...)` to decode/model it, `writeAttribute(...)` to serialize it, and `stability()` matching its **actual** data dependencies.
3. Register the mapper via `ClassFile.AttributeMapperOption.of(Function<Utf8Entry, AttributeMapper<?>>)` on the context used for parsing/transforming.
4. When emitting output, the mapper is responsible for translating required references; if correctness cannot be guaranteed, **reject the transform or drop the attribute per approved policy** instead of reporting false success.

Example **registering an already-implemented mapper** (this method is usable if given a contract-compliant mapper; this lesson does not implement the `AcmePolicy` format):

```java
import java.lang.classfile.AttributeMapper;
import java.lang.classfile.ClassFile;

static ClassFile withCustomMapper(AttributeMapper<?> customMapper) {
    return ClassFile.of(
            ClassFile.AttributeMapperOption.of(name ->
                    name.stringValue().equals(customMapper.name())
                            ? customMapper
                            : null),
            ClassFile.AttributesProcessingOption.PASS_ALL_ATTRIBUTES);
}
```

`AttributeMapperOption` is invoked with the attribute name as a `Utf8Entry`. User mappers **cannot override** built-in mappers in `Attributes`. If a name is recognized by neither built-in nor registered mappers, it is represented as `UnknownAttribute`. Registering a new mapper **does not automatically prove payloads are valid**; parse/write schemas and attribute versioning must be designed and tested.

A mapper must satisfy key contracts:

- `name()` must match the target attribute name.
- `readAttribute(AttributedElement, ClassReader, int)` is called by the API during model creation; avoid doing heavy work or accessing properties of the enclosing element before it is ready; models should support *lazy parsing* where appropriate.
- `writeAttribute(BufWriter, attr)` must write exact **u2 attribute_name_index, u4 attribute_length, and payload**, where length counts only the payload. `BufWriter` supports patching length after writing.
- `allowMultiple()` declares whether the same entity may hold multiple attributes with the same name. Default is `false`; when a builder receives multiple instances, the last attribute may replace earlier ones.
- `stability()` must accurately choose `STATELESS`, `CP_REFS`, `LABELS`, `UNSTABLE`, or `UNKNOWN`. Never return `STATELESS` just to avoid dropping if the payload actually embeds CP indices or offsets.

### Keeping Unknown Payloads: When Is It Acceptable?

`UnknownAttribute.contents()` returns the uninterpreted raw `byte[]`. You can identify and count unknown attributes on an entity:

```java
import java.lang.classfile.AttributedElement;
import java.lang.classfile.attribute.UnknownAttribute;

static void warnUnknown(AttributedElement element) {
    for (var attribute : element.attributes()) {
        if (attribute instanceof UnknownAttribute unknown) {
            System.err.println("Unrecognized: "
                    + unknown.attributeName().stringValue()
                    + ", payload bytes=" + unknown.contents().length);
        }
    }
}
```

This is a **helper method snippet**, not a standalone runnable Java file. Avoid dumping entire payloads to logs because attributes may hold internal tooling data or sensitive values. From a raw `byte[]` alone, you cannot tell which references need fixing; you must understand the **format and producer/consumer** before permitting retention across heavy transformations.

## 8. Decision Workflow for Keeping vs. Dropping Attributes

A transformation tool should have an explicit policy based on **extent of structural changes** and **metadata contracts**:

| Scenario | Initial Recommendation | Accompanying Conditions |
|---|---|---|
| Audit / round-trip with minimal class changes | `PASS_ALL_ATTRIBUTES` + `ACCEPT_ALL` | Compare before–after; test on real classes; do not assume byte-identical output. |
| Dropping only `SourceFile` metadata to hide source filenames | `ClassTransform.dropping(e -> e instanceof SourceFileAttribute)` | Intentional decision; document loss of source debug info. |
| Adding tracing to method bodies, changing offsets/labels | Transform code with builders and proper stack-map/debug options | Verify bytecode, line mappings, code-targeted annotations; handle custom attrs per schema. |
| Rebuilding constant pool / class structure with unknown payloads | Consider `DROP_UNKNOWN_ATTRIBUTES` or proper mapper | Drop only if consumer contracts permit; if unknown attr is mandatory, provide a mapper or abort transform. |
| `UNSTABLE` attributes present while altering interfaces/type parameters | Carefully weigh `DROP_UNSTABLE_ATTRIBUTES` vs updating metadata | Can impact type annotations and metadata readers; test reflection/frameworks. |
| Transforming code from untrusted external inputs | Enforce resource limits, input validation, and parse error handling | Never execute parsed classes directly; verify output and test in an isolated environment. |

**Practical rule:** the default `PASS_ALL_ATTRIBUTES` prioritizes preservation, whereas the two drop policies are **business decisions accepting metadata loss**, not tricks to "fix errors by deleting attributes." If a consumer requires metadata, keep/drop cannot be decided solely by whether the JVM loads the class successfully.

## 9. Testing Properly: Structural Validity Differs from Semantic Validity

### Three Verification Layers Post-Transform

1. **Structural comparison:** use `ClassModel.attributes()`, `fields()`, `methods()`; verify expected retained attributes, expected dropped attributes, and signs of metadata loss. When needed, inspect nested code models or record components.
2. **Class-file check:** run `ClassFile.verify(bytes)`, `javap -v -p`, and attempt loading on the target JDK. An empty verifier result **does not confirm** unknown/custom payloads remain semantically valid.
3. **Consumer behavior testing:** run unit/integration tests, reflection, serialization, framework proxies/DI, debugging, code coverage, or downstream tools that actually read the metadata. Compare before and after instrumentation.

Example targeted assertion (can be placed in a dedicated test utility):

```java
ClassFile cf = ClassFile.of(
        ClassFile.AttributesProcessingOption.PASS_ALL_ATTRIBUTES);

ClassModel model = cf.parse(originalBytes);
byte[] transformed = cf.transformClass(
        model, ClassTransform.ACCEPT_ALL);

if (!cf.verify(transformed).isEmpty()) {
    throw new AssertionError("Invalid transformed class");
}

var before = model.findAttribute(Attributes.sourceFile());
var after = cf.parse(transformed).findAttribute(Attributes.sourceFile());
if (before.isPresent() != after.isPresent()) {
    throw new AssertionError("SourceFile presence changed unexpectedly");
}
```

This is a **test snippet**, requiring the corresponding imports from `java.lang.classfile` and an `originalBytes` variable. Checking only whether `SourceFile` is present is **insufficient** to prove contents are identical: compare meaningful attribute payloads, annotation counts, target/type paths, and consumer outcomes.

### Common Pitfalls

| Symptom / Practice | Problem | Fix |
|---|---|---|
| "`ACCEPT_ALL` guarantees output equals input byte-for-byte." | Parser/builder may rewrite representations or constant pool; transform preserves elements, not exact byte sequences. | Compare semantic models, test behavior, and use binary diffs only for diagnostics. |
| "`PASS_ALL_ATTRIBUTES` automatically fixes every attribute." | Some `UNSTABLE` or `UNKNOWN` metadata references structures the library cannot remap. | Check stability, use proper mappers, test consumers, or drop intentionally. |
| "`DROP_UNSTABLE_ATTRIBUTES` only removes unknown attributes." | This option can also drop known `UNSTABLE` metadata. | Choose intentionally between `DROP_UNKNOWN_ATTRIBUTES` and `DROP_UNSTABLE_ATTRIBUTES`. |
| "Unknown attributes are definitely redundant." | May be part of a plugin, framework, or code-generator contract. | Check producer/consumer and compatibility requirements before dropping. |
| "`javap` shows only `SourceFile`, so the class has no other attributes." | Many attributes live on fields/methods/code or have special API handling. | Inspect full `javap -v -p` output and code models when needed. |
| "Verifier passed, so metadata must be right." | Verifier checks class/bytecode validity, not custom payload semantics. | Test reflection, serialization, debugging, and plugin consumers. |
| "Switching to `NEW_POOL` and keeping raw unknown bytes is always fine." | Constant pool indices inside unknown payloads may break. | Use a format-aware mapper, keep pool indices stable, or drop the attribute if permitted. |

## 10. Self-Check Questions and Exercises

1. Why is forwarding all elements via `ClassTransform.ACCEPT_ALL` insufficient to guarantee an unknown attribute stays valid if the tool changes the constant pool?
2. Explain the difference between `DROP_UNKNOWN_ATTRIBUTES` and `DROP_UNSTABLE_ATTRIBUTES`. Which one can also drop metadata already recognized by the JDK?
3. When shifting bytecode offsets, why does an attribute with stability `LABELS` need different handling than `STATELESS`?
4. Extend `AttributeAudit` to count `RuntimeVisibleAnnotations` on class, fields, and methods; verify counts are preserved under `keep`.
5. Run `drop-source` and compare with `javap -v`. What information disappears and what is the side effect on source debugging?
6. Design a custom mapper for an attribute storing only `u4 buildId` with no references to constant pool or code offsets. Which stability level should it choose? Why must the attribute length be written accurately?
7. If a custom attribute holds a list of instruction offsets, can you mark it `STATELESS`? If a tool inserts bytecode at the start of every method, what measures are required?
8. Build a test matrix for a tool adding instrumentation to annotated methods used by a dependency-injection framework. Why are both metadata audits and integration tests needed?

## 11. Official Documentation for JDK Upgrades

- [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484): API became **standard in Java 24**.
- [Oracle — Java SE 25 `java.lang.classfile` package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/package-summary.html): official guide to reading, transforming, attributes, custom mappers, debug info, and options.
- [Oracle — Java SE 25 `ClassFile`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html): `of`, `parse`, `transformClass`, and `verify`.
- [Oracle — Java SE 25 `ClassTransform`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassTransform.html): `ACCEPT_ALL`, `dropping`, and transform options.
- [Oracle — Java SE 25 `AttributesProcessingOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html): three policies for keeping/dropping risky metadata.
- [Oracle — Java SE 27 `AttributesProcessingOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html): confirms API and semantics remain applicable.
- [Oracle — Java SE 25 `AttributeMapper.AttributeStability`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/AttributeMapper.AttributeStability.html): five data-dependency levels.
- [Oracle — Java SE 25 `AttributeMapper`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/AttributeMapper.html), [`ClassFile.AttributeMapperOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.AttributeMapperOption.html), [`CustomAttribute`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/CustomAttribute.html): designing, implementing, and registering mappers.
- [Oracle — Java SE 25 `UnknownAttribute`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/attribute/UnknownAttribute.html): raw payload representation for unrecognized attributes.
- [Oracle — Java SE 25 `ConstantPoolSharingOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.ConstantPoolSharingOption.html): distinguishing `SHARED_POOL` and `NEW_POOL`.
- [Java Virtual Machine Specification 25 — §4.7 Attributes](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html#jvms-4.7): format and storage locations of attributes in class files.

**Key takeaway:** When transforming bytecode with the Class-File API, **retaining an attribute** and **preserving the attribute's meaning** are two distinct goals. `ClassTransform` controls which elements enter the output class; `AttributesProcessingOption` manages risks from `UNKNOWN`/`UNSTABLE` metadata; `AttributeMapper` allows understanding and rewriting custom metadata. Always check the constant pool, code offsets, attributes attached to class/field/method/code, and consumer behavior before releasing output.
