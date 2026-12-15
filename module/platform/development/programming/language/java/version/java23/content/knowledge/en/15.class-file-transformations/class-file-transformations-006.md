# Constant Pool, Stack Maps, and Automatic API Assistance

A Java class file does not contain only bytecode. Every class also has a constant pool to represent strings, types, fields, methods, and constants; attributes describing metadata; and, for method bodies, a code array, exception table, and information for the bytecode verifier. When generating or transforming a class file, these components reference one another via indices and offsets. Inserting an instruction or replacing an entry can require many references to be updated in sync.

**The Java Class-File API has been stable since JDK 24 via JEP 484 and continues as the standard API in JDK 27.** The API automatically manages most constant pool entry creation and reuse, index remapping, label position recalculation, and stack map generation when required. Transform authors still must maintain valid control flow, operand stack shapes, data types, and dependencies that the API cannot infer.

## 1. Big Picture of a Class File

A class file has the following main sections:

| Component | Contents | Relevance to Writing/Transforming |
|---|---|---|
| Header | Magic number, minor version, major version | Identifies the class file format and version |
| Constant pool | Constants, class names, field/method names, descriptors, method handles, dynamic constants, and dynamic call sites | Instructions and many attributes reference entries by index |
| Class/member metadata | Access flags, class name, superclass, interfaces, fields, methods | May reference the constant pool and attributes |
| Code attribute | Bytecode, max stack, max locals, exception table, and sub-attributes | Labels, branches, handlers, local-variable metadata, and stack maps must match the code array |
| BootstrapMethods | Bootstrap method handles and bootstrap arguments | Used by `CONSTANT_InvokeDynamic` and `CONSTANT_Dynamic` |

The Class-File API models these structures with `ClassModel`, `MethodModel`, `CodeModel`, `Attribute`, and `PoolEntry` subtypes. Models are immutable descriptions; builders construct a new class file from elements. Because the constant pool and code array have numerous cross-references, you should not manually edit raw byte arrays or replace indices with raw integers during transformation.

## 2. What Is the Constant Pool Used For?

The constant pool is an indexed table of entries in every class file. It does not store only literals like numbers or strings. Its entries also describe:

- Class, interface, and package names.
- Field names and method names along with their descriptors.
- References to fields, methods, and interface methods.
- Method handles and method types.
- Dynamic constants (`CONSTANT_Dynamic`) and dynamic call sites (`CONSTANT_InvokeDynamic`).
- Primitive values, strings, and loadable constants that can be pushed onto the operand stack.

For example, an `invokevirtual` instruction does not directly contain the string `java/lang/String.length`. It references a `CONSTANT_Methodref` entry, which in turn links to a class entry and a `NameAndType` entry. When transforming a class file, changing an entry's index can affect instructions and attributes referencing it.

A few rules to keep in mind:

- Index `0` is not a valid entry. Actual indices lie in the range `[1, size())`.
- `LongEntry` and `DoubleEntry` occupy two slots in the table. Their immediately following slot is unusable.
- `ConstantPool.size()` is the exclusive upper bound of valid indices, not the count of iterable entries.
- `PoolEntry.width()` indicates whether an entry occupies one or two slots.
- `ConstantPool` also provides access to the bootstrap method table via `bootstrapMethodCount()` and `bootstrapMethodEntry(index)`.

Do not iterate over a constant pool by assuming every integer from `1` to `size() - 1` holds an entry. `ConstantPool`'s iterator skips unused slots, making it less error-prone than manual index iteration.

## 3. Reading the Constant Pool with the Class-File API

`ClassModel.constantPool()` returns a read-only view of the constant pool. Entries are loaded on demand (lazy inflation): when parsing a class file, the API does not eagerly decode every entry in full. Contents and symbolic descriptors are evaluated only when code accesses them. Thus, a malformed class file may throw `IllegalArgumentException` only when an accessor is called, not necessarily during the `parse` call itself.

Example reading entries and the bootstrap method table:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.constantpool.ConstantPool;
import java.lang.classfile.constantpool.PoolEntry;

public final class InspectConstantPool {
    public static void main(String[] args) throws IOException {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        ConstantPool pool = model.constantPool();

        for (PoolEntry entry : pool) {
            System.out.printf(
                    "#%d tag=%d width=%d %s%n",
                    entry.index(), entry.tag(), entry.width(), entry);
        }

        System.out.println(
                "Bootstrap methods: " + pool.bootstrapMethodCount());
        for (int i = 0; i < pool.bootstrapMethodCount(); i++) {
            System.out.println(pool.bootstrapMethodEntry(i));
        }
    }
}
~~~

Pass the path to a `.class` file as an argument. The iterator skips unused slots after `long` or `double` entries. Each `PoolEntry` reports its index, tag, and width; subtypes such as `ClassEntry`, `MethodRefEntry`, `NameAndTypeEntry`, and `Utf8Entry` provide more structured information.

If you only need to compare a UTF-8 name, you can use `Utf8Entry.equalsString("run")` rather than calling `stringValue()` and allocating a `String` solely for comparison. Similarly, `matches(...)` methods on symbolic entries let you check descriptors without decoding the entire representation unnecessarily.

## 4. ConstantPoolBuilder Automatically Creates and Reuses Entries

When writing a class file, you normally do not need to manage constant pool indices manually. `ClassFileBuilder.constantPool()` exposes a `ConstantPoolBuilder`; factory methods accepting symbolic information such as `ClassDesc`, `MethodTypeDesc`, `ConstantDesc`, or `DynamicCallSiteDesc` automatically create the required dependent entries and reuse matching entries if already present.

`ConstantPoolBuilder` has two important properties:

- **Append-only:** new entries are appended to the end of the table with monotonically increasing indices; the API does not insert new entries in the middle and shift existing indices.
- **Idempotent:** calling a factory with equivalent information returns an existing matching entry instead of creating unnecessary duplicates.

Example creating references to the `String` class and its `length()` method:

~~~java
import java.lang.classfile.constantpool.ClassEntry;
import java.lang.classfile.constantpool.ConstantPoolBuilder;
import java.lang.classfile.constantpool.MethodRefEntry;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;

public final class BuildPoolEntries {
    public static void main(String[] args) {
        ConstantPoolBuilder pool = ConstantPoolBuilder.of();
        ClassDesc stringType = ClassDesc.of("java.lang.String");

        ClassEntry stringClass = pool.classEntry(stringType);
        MethodRefEntry lengthMethod = pool.methodRefEntry(
                stringType,
                "length",
                MethodTypeDesc.of(ConstantDescs.CD_int));

        // An equivalent entry is reused within the same builder.
        ClassEntry sameStringClass = pool.classEntry(stringType);

        System.out.println(stringClass.index());
        System.out.println(lengthMethod.index());
        System.out.println(
                stringClass.index() == sameStringClass.index());
    }
}
~~~

The `methodRefEntry` factory creates dependent entries such as the class entry and name-and-type entry as well. This avoids having to create each entry separately and wire indices by hand. When building instructions or attributes, prefer factories that accept symbolic descriptors; use overloads taking `PoolEntry` only when you already hold a valid entry and truly need low-level control.

An entry obtained from another constant pool can be an *alien entry* to the active builder. The API automatically converts that entry into the target constant pool, reusing an equivalent entry if present or adding a new entry. This conversion may cause an instruction to be encoded in an equivalent form, without altering the class file's behavior. Therefore, do not cache or assume an old index stays identical across builders.

## 5. Constant Pool During Transformation: SHARED_POOL and NEW_POOL

When calling `ClassFile.transformClass`, the API must decide how the constant pool of the resulting class is constructed. JDK 27 provides two options:

| Option | How It Works | When Appropriate |
|---|---|---|
| `SHARED_POOL` | Default. Creates a new pool extending the original class's pool, keeping the indices of existing entries | Transforms retaining many methods, fields, and attributes; prioritizes speed and bulk copying of original data |
| `NEW_POOL` | Builds a fresh pool from scratch, re-adding entries according to the resulting class contents | Transforms dropping many components and wanting to avoid carrying over unreferenced entries |

Example:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;

ClassModel original = ClassFile.of().parse(inputPath);
ClassTransform keepAll = (builder, element) -> builder.with(element);

// Defaults to SHARED_POOL.
byte[] sharedPoolResult =
        ClassFile.of().transformClass(original, keepAll);

// Creates a fresh pool and remaps necessary references.
byte[] newPoolResult = ClassFile.of(
        ClassFile.ConstantPoolSharingOption.NEW_POOL)
        .transformClass(original, keepAll);
~~~

`SHARED_POOL` preserves existing indices so the API can bulk-copy many unmodified structures, reducing parsing and re-serialization time. On the flip side, if a transform deletes many methods or attributes, old constant pool entries that are no longer referenced may remain in the output file.

`NEW_POOL` avoids retaining unreferenced entries, at the cost of rebuilding the table and updating related indices. Neither choice is universally better; choose based on the scale of changes and the goals of the transform.

**Do not use a constant pool index as a stable identifier across two class file versions.** Under `NEW_POOL`, indices can change. Even under `SHARED_POOL`, new entries are appended at the end and alien entries must be translated. Keep symbolic descriptors or `PoolEntry` references within the appropriate builder scope, letting the API manage mapping.

## 6. Dynamic Constants, invokedynamic, and BootstrapMethods

The constant pool also contains two special entry types:

- `ConstantDynamicEntry` represents `CONSTANT_Dynamic`, commonly called *condy*. Its value is computed by a bootstrap method when the JVM needs to load the constant.
- `InvokeDynamicEntry` represents `CONSTANT_InvokeDynamic`, commonly called *indy*. The entry describes a dynamic call site with a bootstrap method and a method descriptor.

Both reference a `BootstrapMethodEntry`. The bootstrap method table is a separate structure accessed via `ConstantPool`, rather than a sequence of regular entries in the constant pool. An `InvokeDynamicEntry` has a `nameAndType` containing a method descriptor; `ConstantDynamicEntry` uses a field descriptor.

These mechanisms are a stable part of the class file format, not a preview feature of JDK 27. Lambda expressions, method references, and certain language/runtime features may be represented by the compiler using `invokedynamic`; do not assume every lambda corresponds to a single object or a simple constant pool entry sequence.

When transforming, do not merely copy an `InvokeDynamicEntry` while forgetting its bootstrap method or arguments. Use `ConstantPoolBuilder.bsmEntry(...)`, `invokeDynamicEntry(...)`, or `constantDynamicEntry(...)` with appropriate symbolic descriptors so the API constructs the full reference structure.

## 7. What Is StackMapTable?

`StackMapTable` is an attribute inside a method's `Code` attribute. It describes the type state of local variables and the operand stack at points in control flow. The JVM uses these frames to verify bytecode by type checking without having to re-infer every path from the beginning of the method.

A stack map frame contains:

- `target`: the label at the start of the basic block described by the frame.
- `locals`: verification types of local variables at that location.
- `stack`: types of values on the operand stack at that location.

Typically, frames are required at branch targets and the start of exception handlers. The method's initial frame is derived from the method descriptor and initial state; frames in `StackMapTable` describe subsequent points. For class files with major version 50 or higher, if `StackMapTable` is absent, the JVM interprets it as an implicit table with zero frame entries; that does not mean any bytecode with branches can arbitrarily omit frames.

Stack maps are not runtime data updated on each method invocation. They are static metadata helping the verifier check that control-flow paths merging at the same point have valid stack and local-variable states.

## 8. The Class-File API Generates or Reuses Stack Maps Automatically

`StackMapTableAttribute` is a derived property of the `Code` attribute. It is not emitted during normal traversal of `CodeModel`; the API computes it when writing the class file. If you need to read existing stack maps, access the attribute explicitly:

~~~java
import java.lang.classfile.Attributes;
import java.lang.classfile.MethodModel;
import java.lang.classfile.attribute.CodeAttribute;
import java.lang.classfile.attribute.StackMapFrameInfo;

static void printStackMaps(MethodModel method) {
    CodeAttribute code =
            method.findAttribute(Attributes.code()).orElseThrow();

    code.findAttribute(Attributes.stackMapTable()).ifPresent(table -> {
        for (StackMapFrameInfo frame : table.entries()) {
            System.out.printf(
                    "target=%s locals=%s stack=%s%n",
                    frame.target(), frame.locals(), frame.stack());
        }
    });
}
~~~

The API offers three `StackMapsOption` settings:

| Option | Behavior |
|---|---|
| `STACK_MAPS_WHEN_REQUIRED` | Default. Reuses old stack maps if the code array and exception handlers remain compatible; otherwise regenerates them |
| `GENERATE_STACK_MAPS` | Forces stack map generation even when existing frames could be reused |
| `DROP_STACK_MAPS` | Does not generate stack maps automatically; the user must provide an appropriate `StackMapTableAttribute` when the bytecode requires frames |

Example forcing the API to regenerate stack maps after transformation:

~~~java
ClassFile classFile = ClassFile.of(
        ClassFile.StackMapsOption.GENERATE_STACK_MAPS);

byte[] transformed = classFile.transformClass(original, keepAll);
~~~

`STACK_MAPS_WHEN_REQUIRED` is usually the right choice for ordinary transforms. When the code array or exception table changes, old frames may no longer be accurate; the API runs the frame generator instead of preserving incompatible metadata. `GENERATE_STACK_MAPS` is helpful when you want to test frame generation explicitly and fail early if the input data is unsupported.

`DROP_STACK_MAPS` is for advanced scenarios such as keeping dead code intact or building stack maps manually. If a method has branches or exception handlers without valid frames, the class file may fail JVM verification. When using this option, you must add stack maps manually to `CodeBuilder`; if you only want to strip metadata, do not mistakenly assume the JVM will infer all states for modern bytecode.

## 9. Dead Code and Limits of Stack Map Generation

A code segment can become unreachable after `goto`, `return`, or `athrow`. The stack map generator needs to know the type state at the start of every basic block; unreachable code has no valid state that can be inferred from preceding execution paths.

`ClassFile.DeadCodeOption` provides two choices:

| Option | Behavior |
|---|---|
| `PATCH_DEAD_CODE` | Default. Replaces unreachable code with dummy code and generates valid dummy stack maps for the patched portion |
| `KEEP_DEAD_CODE` | Retains unreachable bytecode to preserve class file shape; stack map generation may fail |

If you must preserve dead code, the API advises combining `KEEP_DEAD_CODE` with `DROP_STACK_MAPS` and supplying a custom `StackMapTableAttribute` that passes verification. This is a specialized scenario; do not choose this configuration for normal transforms merely to avoid patching unreachable code.

The API cannot automatically generate stack maps if a method contains unreachable code whose type state is undetermined, or legacy jump-subroutine instructions such as `jsr`, `jsr_w`, and `ret`. Those opcodes belong to an obsolete bytecode subroutine mechanism; do not emit new bytecode using them. If you encounter legacy class files containing these instructions, handle them deliberately rather than assuming the stack map generator will fix them automatically.

## 10. ClassHierarchyResolver and Reference Types in Frames

To generate stack maps, the API must know inheritance relationships among reference types appearing on the operand stack and in local variables. For instance, when two branches feed two different subtypes into the same join point, the verifier needs the appropriate common supertype under the JVM type system.

By default, `ClassHierarchyResolver.defaultResolver()` uses reflection via the system class loader. This resolver may fail to find classes present only in an application class loader, plugin loader, or instrumentation environment; it can also cause system classes to be loaded when an agent prefers not to load them.

When creating or transforming class files with types outside the system class loader, provide an appropriate resolver via `ClassFile.ClassHierarchyResolverOption.of(...)`. JDK 27 provides options such as:

- `ClassHierarchyResolver.ofClassLoading(loader)` uses a specific class loader.
- `ClassHierarchyResolver.ofResourceParsing(loader)` reads metadata from class file resources without loading classes.
- `ClassHierarchyResolver.ofResourceParsing(function)` lets an application map `ClassDesc` to `InputStream` itself.
- `ClassHierarchyResolver.of(interfaces, classToSuperClass)` uses pre-existing hierarchy metadata.
- `resolver.orElse(other)` chains a fallback resolver when the first resolver does not recognize a type.

Example using resource parsing from an application class loader:

~~~java
ClassHierarchyResolver resolver =
        ClassHierarchyResolver.ofResourceParsing(applicationClassLoader);

ClassFile classFile = ClassFile.of(
        ClassFile.ClassHierarchyResolverOption.of(resolver),
        ClassFile.StackMapsOption.STACK_MAPS_WHEN_REQUIRED);
~~~

The resolver must be able to supply information for every class and interface encountered during stack map generation or verification, including array component types. If a required type cannot be resolved, writing the class file may fail with `IllegalArgumentException`.

## 11. What the API Handles Automatically When Writing a Class File

Beyond the constant pool and stack maps, the Class-File API automatically manages many structural links:

| Task | API Support | What Transform Authors Must Watch |
|---|---|---|
| Creating constant pool entries | Creates or reuses entries from symbolic information | Prefer `ClassDesc`, `MethodTypeDesc`, and `ConstantDesc` over manual index calculation |
| Moving entries across pools | Translates alien entries to the target pool and reuses equivalent entries | Do not persist raw indices across builders |
| Pool sharing during transforms | `SHARED_POOL` or `NEW_POOL` | Choose based on how much structure is retained versus dropped |
| Labels and offsets | Recalculates label positions, BCIs, and API-managed references | Preserve `LabelTarget` properly and do not use old offsets |
| Short jumps | `FIX_SHORT_JUMPS` automatically widens branches when offsets overflow; enabled by default | Use `FAIL_ON_SHORT_JUMPS` if you want fail-fast behavior and control over bytecode shape |
| Stack maps | Reuses compatible frames or regenerates according to option | Maintain valid control flow and provide an appropriate hierarchy resolver |
| Dead code | `PATCH_DEAD_CODE` patches unreachable code during frame generation | Choose `KEEP_DEAD_CODE` only with a clear reason and a plan to supply frames yourself |
| Attributes with known dependencies | Recomputes indices and tracked references | Do not drop labels or entries that attributes still depend on |
| Attributes with unknown dependencies | Can keep or drop according to `AttributesProcessingOption` | Inspect custom attributes if the transform alters structures the API does not track |

### Attributes Cannot Always Be Updated Automatically

By default, `PASS_ALL_ATTRIBUTES` keeps original attributes. Many attributes depend only on constant pool indices or labels; the API tracks those references and can recompute indices when writing. However, certain attributes such as type annotations can depend on arbitrary structural data, such as the index of an interface in the interfaces list. If a transform modifies that list, the API cannot always guarantee the old attribute contents remain valid.

`AttributesProcessingOption` provides:

- `PASS_ALL_ATTRIBUTES`: preserves all attributes as-is.
- `DROP_UNKNOWN_ATTRIBUTES`: drops attributes whose dependency stability is `UNKNOWN` during transformation.
- `DROP_UNSTABLE_ATTRIBUTES`: drops attributes whose dependency stability is `UNSTABLE` or riskier.

Choosing an option does not replace understanding framework or compiler metadata. If a class file contains critical custom attributes, register an appropriate mapper or verify yourself that your transform does not invalidate those attributes.

## 12. A Configured and Verified Transformation Workflow

The following example reads a class file, preserves elements via an identity transform, lets the API manage the constant pool and stack maps with default settings, and verifies the resulting class file:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;

public final class RewriteClassFile {
    public static void main(String[] args) throws IOException {
        ClassFile classFile = ClassFile.of(
                ClassFile.ConstantPoolSharingOption.SHARED_POOL,
                ClassFile.StackMapsOption.STACK_MAPS_WHEN_REQUIRED,
                ClassFile.DeadCodeOption.PATCH_DEAD_CODE);

        ClassModel original = classFile.parse(Path.of(args[0]));
        byte[] rewritten = classFile.transformClass(
                original, ClassTransform.ACCEPT_ALL);
        List<VerifyError> errors = classFile.verify(rewritten);

        if (!errors.isEmpty()) {
            throw new IllegalStateException(
                    "Class file verification failed: " + errors);
        }

        System.out.println("Class file transformed and verified.");
    }
}
~~~

`ClassTransform.ACCEPT_ALL` forwards every element intact to the builder. The example demonstrates how to configure automatic assistance during a class file rewrite. In a real transform, replace `ACCEPT_ALL` with your application's `ClassTransform` or `CodeTransform`. Afterward, `verify` returns a list of `VerifyError` instances; an empty list means no verification errors were detected in that check.

`verify` does not prove the transform preserves business semantics, does not confirm all linkage will succeed in the runtime environment, and does not replace integration tests. It is a necessary structural and type-verification step before loading or releasing a transformed class file.

## 13. Stable API vs. Legacy Preview Examples

The Class-File API went through two preview rounds before becoming a standard API:

| JDK | JEP | Status |
|---|---:|---|
| Java 22 | [JEP 457](https://openjdk.org/jeps/457) | First preview |
| Java 23 | [JEP 466](https://openjdk.org/jeps/466) | Second preview |
| Java 24 | [JEP 484](https://openjdk.org/jeps/484) | Finalized, stable API |
| Java 25–27 | — | Continues stable in the `java.base` module |

On JDK 24 and later, use `java.lang.classfile`, `java.lang.classfile.constantpool`, and subpackages directly; neither `--enable-preview` nor `--add-modules` is needed.

Some older examples from JDK 22/23 used preview components such as `java.lang.classfile.components.CodeStackTracker` to track the operand stack and compute max stack. Do not use them as the current JDK 27 API. For current code, rely on stable stack map generation through `ClassFile.StackMapsOption`, `ClassFile.DeadCodeOption`, and `ClassHierarchyResolver` as needed.

Do not build new bytecode based on `jsr`, `jsr_w`, or `ret`. These are legacy jump-subroutine instructions that are incompatible with modern stack map generation and can cause automatic stack map generation to fail.

## 14. Principles of Application

- When reading the constant pool, use `ClassModel.constantPool()` and its iterator rather than assuming every index holds an entry.
- Use `Utf8Entry.equalsString()` or `PoolEntry.matches(...)` when only symbolic comparison is needed.
- When writing class files, prefer symbolic factory methods so the API creates and reuses dependent entries.
- Use `SHARED_POOL` for transforms that retain most components; consider `NEW_POOL` when deleting significant content and wanting to discard unused entries.
- Do not persist raw constant pool indices or BCIs for reuse after transformation.
- Use `STACK_MAPS_WHEN_REQUIRED` in most cases; enable `GENERATE_STACK_MAPS` when you want to force frame generation for validation.
- Use `DROP_STACK_MAPS` only when you can provide valid stack maps yourself.
- Handle dead code deliberately; understand that `PATCH_DEAD_CODE` can replace unreachable code with dummy code.
- Provide a `ClassHierarchyResolver` if the class hierarchy cannot be discovered via the default system class loader.
- Keep branch targets, exception handlers, and labels consistent so the stack map generator has complete information.
- Choose `AttributesProcessingOption` according to custom attribute compatibility requirements; do not assume the API understands all metadata.
- Run `ClassFile.verify()` and test transformed class files in the actual class loader/module environment.

## Conclusion

The constant pool and stack maps are two heavily cross-referenced parts of a class file. The Class-File API substantially reduces manual effort by creating and reusing pool entries, remapping indices, preserving or regenerating stack maps, handling dead code, and widening short jumps. The defaults `SHARED_POOL`, `STACK_MAPS_WHEN_REQUIRED`, and `PATCH_DEAD_CODE` fit most ordinary transforms. When class hierarchies, unreachable code, or custom attributes go beyond what the API tracks, transform authors must supply the appropriate data or policies and verify the output.

## References

- [JEP 484 — Class-File API (Final), JDK 24](https://openjdk.org/jeps/484)
- [JEP 466 — Class-File API (Second Preview), JDK 23](https://openjdk.org/jeps/466)
- [JEP 457 — Class-File API (Preview), JDK 22](https://openjdk.org/jeps/457)
- [Java SE 27 API — package java.lang.classfile.constantpool](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html)
- [Java SE 27 API — ConstantPool](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html)
- [Java SE 27 API — ConstantPoolBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ConstantPoolBuilder.html)
- [Java SE 27 API — ClassFile.ConstantPoolSharingOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ConstantPoolSharingOption.html)
- [Java SE 27 API — StackMapTableAttribute](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/attribute/StackMapTableAttribute.html)
- [Java SE 27 API — StackMapFrameInfo](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/attribute/StackMapFrameInfo.html)
- [Java SE 27 API — ClassFile.StackMapsOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html)
- [Java SE 27 API — ClassFile.DeadCodeOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.DeadCodeOption.html)
- [Java SE 27 API — ClassHierarchyResolver](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassHierarchyResolver.html)
- [Java SE 27 API — ClassFile.ClassHierarchyResolverOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ClassHierarchyResolverOption.html)
- [Java SE 27 API — ClassFile.ShortJumpsOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ShortJumpsOption.html)
- [Java SE 27 API — ClassFile.AttributesProcessingOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html)
- [Oracle Java 24 JVM Guide — Class-File API](https://docs.oracle.com/en/java/javase/24/vm/jvm-apis.html)
