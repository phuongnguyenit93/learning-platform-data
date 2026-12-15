# Reading `javap -verify` to Supplement Class-File Verification Details

When an application hits a `VerifyError`, or a bytecode transformer emits an unloadable class file, you need to determine whether the fault lies in file structure, bytecode instructions, stack map frames, or runtime linkage environment. `javap` is the JDK tool for inspecting class-file structure and disassembling instructions. Combining `-verify`, `-v`, and `-c` surfaces verification details, metadata, and bytecode to aid investigation.

For programs needing automated batch checks across files, the Class-File API provides `ClassFile.verify()` starting in Java 24. The API returns a list of `VerifyError` instances detected by its verifier. However, checking a file in isolation does not fully replace the JVM loading and linking classes in the real deployment environment: the JVM relies on actual class loaders, module layers, and class hierarchies when verification and resolution occur.

**Current status:** JDK 27 continues to support `javap -verify`, `-v`, and `-c`. The Class-File API is a standard API since Java 24. Distinguish `javap -verify` from the `java -verify` launcher option: JDK 27 retains the `javap` option, whereas legacy launcher aliases such as `java -verify`, `-verifyremote`, `-noverify`, and `-Xverify:none` have been removed.

## 1. What Needs to Be Verified in a Class File?

A `.class` file is the binary representation the JVM uses to construct a class or interface. It contains multiple sections, among which those directly relevant to bytecode verification include:

- **Class file version:** major/minor version pair defining the format emitted by the compiler.
- **Constant pool:** class names, field names, method descriptors, method handles, and constants referenced by bytecode.
- **Access flags:** flags such as `public`, `final`, `abstract`, `interface`, and `synthetic`.
- **Method descriptor:** parameter types and return type in JVM format.
- **`Code` attribute:** stack/local bounds, bytecode sequence, and exception table for a method.
- **`StackMapTable`:** frames describing the types of local variables and operand stack slots at control-flow merge/branch points.
- **Other attributes:** metadata covering modules, annotations, nests, records, source lines, and debug info.

The verifier enforces numerous constraints: instructions must be valid, branches must target instruction boundaries, the operand stack must hold compatible types, local variables must be read with valid types, and method invocations must pass arguments matching the descriptor.

## 2. Using `javap -verify`, `-v`, and `-c`

JDK 27 defines these options as follows:

| Option | Purpose |
| --- | --- |
| `-verify` | Prints additional class verification information |
| `-v` or `-verbose` | Prints detailed class information, including constant pool and attributes |
| `-c` | Disassembles and prints JVM instructions for each method |
| `-p` or `-private` | Shows all members, including private ones |
| `-l` | Prints line number tables and local variable tables if present |
| `-sysinfo` | Prints path, size, date, and SHA-256 of the class file |

Example inspecting a class by fully qualified name on the classpath:

```shell
javap -verify -v -c -p \
  --class-path target/classes \
  com.example.PaymentService
```

Or pass the `.class` file path directly:

```shell
javap -verify -v -c -p \
  target/classes/com/example/PaymentService.class
```

When you need to confirm the exact artifact under inspection, add `-sysinfo`:

```shell
javap -sysinfo -verify -v -c -p \
  target/classes/com/example/PaymentService.class
```

`-verify` adds verification information to `javap`'s output. The command documentation does not define it as a pass/fail report replacing the JVM's own verifier. To inspect stack map frames, the constant pool, and instructions, combine `-v` with `-c`; for programmatic automated checks, use the Class-File API or load the class in the target runtime.

### Reading `-c` Output

A disassembled snippet may look like:

```text
public int calculate(int, int);
  Code:
     0: iload_1
     1: iload_2
     2: iadd
     3: ireturn
```

The numbers at the start of each line are bytecode offsets within the `Code` attribute. `iload_1` and `iload_2` push two `int` values from local variables onto the operand stack; `iadd` pops two `int` values and pushes the sum; `ireturn` returns the `int` from the method.

When the JVM reports an error at an offset, locate the corresponding method and offset in `-c` output. Then examine the instruction at that offset and preceding instructions to determine which types reside on the operand stack or in local variables.

### Reading `-v` Output

`-v` provides metadata needed to interpret bytecode:

- `major version` and `minor version`: class-file format version.
- `Constant pool`: maps `#n` indices used by instructions to class names, fields, methods, or strings.
- `stack`: maximum operand stack depth for the method.
- `locals`: number of local variable slots declared by the method.
- `Exception table`: protected bytecode ranges and corresponding handlers.
- `StackMapTable`: verification frames at control-flow offsets.

Abbreviated example:

```text
Code:
  stack=2, locals=3, args_size=3
     0: iload_1
     1: iload_2
     2: if_icmpge     10
     5: iload_1
     6: ireturn
     10: iload_2
     11: ireturn
  StackMapTable: number_of_entries = 1
    frame_type = 10 /* same */
```

Stack map frames record type state at a point in control flow. For modern class files, the verifier uses these frames to confirm that operand stack and local variable states arriving at a branch target match the declared frame. If a tool modifies instructions without updating stack maps, the JVM can reject the class file with `VerifyError`.

## 3. Using the Class-File API to Collect Verification Errors

The Class-File API resides in package `java.lang.classfile` of module `java.base` and is standard since Java 24. On JDK 27, it can be used directly without enabling Preview features.

`ClassFile.verify(Path)` accepts a class file path and returns `List<VerifyError>`:

- An empty list means the API found no verification errors.
- A non-empty list means the verifier detected one or more errors.
- `IOException` may occur if the file cannot be read.
- `IllegalArgumentException` may occur if the class file is malformed or has a version unsupported by the current runtime.

Small CLI example:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class VerifyClassFile {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java VerifyClassFile <class-file>");
            System.exit(2);
        }

        Path path = Path.of(args[0]);
        List<VerifyError> errors = ClassFile.of().verify(path);

        if (errors.isEmpty()) {
            System.out.println("No verification errors reported.");
            return;
        }

        for (VerifyError error : errors) {
            System.err.println(error);
        }
        System.exit(1);
    }
}
```

Compile and run with JDK 27:

```shell
javac VerifyClassFile.java
java VerifyClassFile target/classes/com/example/PaymentService.class
```

`VerifyError` in the example is `java.lang.VerifyError`. `ClassFile.verify()` returns a list of these errors rather than throwing immediately on the first failure as the JVM does when rejecting a class during linking.

### Selecting an Appropriate Class Hierarchy Resolver

Verification may require inheritance and interface relationship data to type-check code. `ClassFile.of()` uses the default `ClassHierarchyResolver.defaultResolver()`. The default resolver uses reflection via the system class loader; it may fail to find classes present only in custom class loaders or agent environments.

If the class hierarchy is accessible as resources through a class loader, you can configure a resolver that parses class files directly:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassHierarchyResolver;

ClassFile classFile = ClassFile.of(
        ClassFile.ClassHierarchyResolverOption.of(
                ClassHierarchyResolver.ofResourceParsing(
                        ClassLoader.getSystemClassLoader())));

List<VerifyError> errors = classFile.verify(path);
```

For applications with custom class loaders, module layers, or separate hierarchy sources, supply an appropriate resolver. A resolver unable to locate required types can cause verification to fail; distinguish that from concluding the bytecode itself is definitely invalid.

## 4. Distinguishing Three Verification Layers

These tools all refer to verification yet operate at different boundaries:

| Mechanism | What It Does | What It Does Not Prove |
| --- | --- | --- |
| `javap -verify -v -c` | Prints verification details, metadata, and bytecode for human inspection | Does not prove the class will load successfully in the application's class loader/module layer |
| `ClassFile.verify(Path)` | Checks a class file using the Class-File API verifier and configured class hierarchy resolver | Does not reproduce full loading, linking, access control, and resolution in the target runtime |
| JVM verification | JVM verifies the class during linking per JVMS using actual class loaders and runtime environment | Does not check business logic or guarantee the program is bug-free |

### When Does JVM Verification Occur?

The JVM performs verification during the linking phase. Linking encompasses verification and preparation; resolution of symbolic references is also part of linking, though the JVM may perform resolution lazily or eagerly.

Verification ensures the binary representation satisfies the JVM's structural and type-safety constraints. Among other things, it checks:

- Instructions and their operands are valid.
- Branch targets point to instruction starts.
- The operand stack has matching height and types across control-flow paths.
- Local variables are initialized with compatible types before being read.
- Method invocations supply receivers and arguments compatible with the descriptor.
- Newly allocated objects are properly initialized before use.
- Stack map frames align with type states inferred from the bytecode.

Verification can trigger loading additional classes or interfaces to check type relationships. However, loading them does not imply all those classes are immediately verified, prepared, or resolved at that moment. The JVM may defer portions of linking until symbolic references are actually used.

## 5. Common Verifier Error Patterns

Exact messages depend on the JVM and context. The patterns below serve as investigative signposts rather than a fixed catalog across all implementations.

| Message Pattern | Common Meaning | Where to Inspect |
| --- | --- | --- |
| `Bad type on operand stack` | Value type on operand stack is incompatible with the executing instruction | `-c` at bytecode offset; descriptor in constant pool; matching frame in `StackMapTable` |
| `Bad local variable type` | Local variable unassigned on some path or holds incompatible type when read | `iload`, `aload`, `istore`, `astore`; control flow and merge-point frames |
| `Expecting a stackmap frame at branch target` | A branch target requires a frame but none is present in the class file | `StackMapTable`, jump offsets, and bytecode transformation tool |
| `Inconsistent stackmap frames` | Type states entering the same point conflict with the frame or cannot merge | Object types along each branch, class hierarchy, and branch-target frame |
| `Illegal target of jump or branch` | Branch jumps outside code bounds or into the middle of an instruction | Offsets of `goto`, `if_*`, `tableswitch`, `lookupswitch`; instruction lengths |
| Uninitialized object errors | Using an object before its constructor finishes or improper constructor chaining | `new`, `dup`, `invokespecial <init>` sequence and constructor frames |

### Example: Wrong Type on the Operand Stack

Suppose an `invokevirtual` instruction expects a receiver compatible with the owning class and arguments matching its descriptor. If a bytecode transformation leaves an `int` where the verifier expects a reference, the JVM may report `Bad type on operand stack`.

How to investigate:

1. Use `javap -c -v` to locate the method and offset cited in the error.
2. Identify the instruction at that offset and the descriptor referenced in the constant pool.
3. Trace preceding instructions backward to see what was pushed onto the stack.
4. Check `StackMapTable` at the nearest branch target.
5. If bytecode came from a transformer, verify the transformer updates stack maps and max stack/locals properly.

### Example: Out-of-Sync Stack Maps

A bytecode transformer may insert instructions, reorder branches, or delete a basic block. Frame offsets can shift, and type states at branch targets may no longer match older frames.

Do not work around this by arbitrarily stripping `StackMapTable` or disabling verification. Use a bytecode transformation API capable of recomputing frames, provide the right class hierarchy, and re-verify the class file after transformation.

## 6. Distinguishing `VerifyError` from Format and Linkage Errors

Not every failure while loading a class is a verifier error. Proper classification prevents editing bytecode when the real fault lies in class-file version or runtime dependencies.

| Error | Typical Phase / Cause | Remediation |
| --- | --- | --- |
| `ClassFormatError` | Invalid class-file structure or format violation | Check magic number, constant pool, attribute lengths, method descriptors, and truncation |
| `UnsupportedClassVersionError` | Runtime does not support the class file's major/minor version | Upgrade runtime or compile with the appropriate `--release` |
| `VerifyError` | Bytecode violates JVM static/structural/type constraints | Inspect instructions, operand stack, local variables, and stack map frames |
| `NoClassDefFoundError` | Required class is missing or cannot be defined at runtime | Check classpath, module path, class loaders, and packaging |
| `NoSuchMethodError` / `NoSuchFieldError` | Symbolic reference fails to resolve a matching member | Check binary compatibility and the actual dependency version loaded |
| `IllegalAccessError` | Referenced member or type is inaccessible under runtime access rules | Check access modifiers, module exports, and module readability |
| `IncompatibleClassChangeError` | Class/interface or static/instance usage conflicts with the loaded definition | Check opcodes and binary dependency versions |

The verifier can validate a structurally well-formed method reference and descriptor without proving that the method exists in deployed dependencies. Member existence and accessibility are checked when symbolic references are resolved. Thus, a class file can pass verification and still fail at runtime with `NoSuchMethodError`, `NoClassDefFoundError`, or other linkage errors.

## 7. Checking Class-File Version Before Deep Investigation

In `javap -v` output, check these two lines:

```text
minor version: 0
major version: 71
```

JDK 27 supports major version 71. For class files using Java 27 Preview features, the minor version is `65535` and the runtime must enable Preview accordingly. Preview class files from older releases cannot be loaded by JDK 27 simply because the runtime is newer; Preview class files are loadable only by the JVM of their matching release.

The Class-File API also exposes `ClassFile.latestMajorVersion()` and `latestMinorVersion()` to query format bounds supported by the current runtime. If `parse()` rejects a file because its version is too new or malformed, treat that as a read/format error before interpreting verifier output.

## 8. A Practical Investigation Workflow

When encountering a class file that triggers `VerifyError`, follow these steps:

1. **Confirm the exact file being loaded.** Use `javap -sysinfo` or inspect classpath/module path to spot duplicate class names across JARs.
2. **Read metadata and bytecode.** Run `javap -verify -v -c -p` on that exact file.
3. **Inspect the reported offset.** Find the method and instruction at the JVM-reported offset.
4. **Cross-check frames.** Inspect `StackMapTable`, control-flow branches, and operand stack/local variable types.
5. **Audit transformers.** Identify any obfuscators, enhancers, agents, weavers, or instrumenters applied; verify they support the current class-file version.
6. **Run the Class-File API verifier.** Use `ClassFile.verify()` with an appropriate resolver to gather errors prior to deployment.
7. **Reproduce in the target runtime.** Use the exact JDK, classpath/module path, class loaders, and dependencies of the live environment.
8. **Classify the error.** For `VerifyError`, fix bytecode/frames; for format errors, fix the file or version; for linkage errors, fix dependencies or runtime configuration.

Combined inspection commands:

```shell
# Read class file and confirm exact artifact.
javap -sysinfo -verify -v -c -p \
  target/classes/com/example/PaymentService.class

# Verify with the Class-File API.
java VerifyClassFile target/classes/com/example/PaymentService.class

# Then run integration tests on the application's exact JDK and dependencies.
```

## 9. Pitfalls to Avoid on JDK 27

- `javap -verify` remains a valid disassembler option in JDK 27.
- `java -verify` is an obsolete launcher alias removed in JDK 27. Do not substitute it for `javap -verify`.
- `-verifyremote`, `-noverify`, and `-Xverify:none` were also removed in JDK 27. Never advise disabling bytecode verification as a "fix."
- `-v` prints detailed metadata; `-c` prints instructions; both complement `-verify` information.
- `ClassFile.verify()` is stable since Java 24 and requires no `--enable-preview` on JDK 27.
- Zero errors from the Class-File API does not prove a class will link cleanly in every environment. You still need the proper resolver and real runtime verification.
- A verifier-valid class file can still fail at runtime due to logic bugs, API errors, module access restrictions, or resolution failures.

## 10. References

- [The `javap` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — definitions of `-verify`, `-v`, `-c`, `-p`, `-sysinfo`, and class-file selection.
- [ClassFile (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — `verify(Path)`, `verify(byte[])`, `verify(ClassModel)`, and parse limitations.
- [ClassHierarchyResolver (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassHierarchyResolver.html) — supplying class hierarchies for verification and choosing resolvers by class loader/resource.
- [ClassFile.ClassHierarchyResolverOption (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ClassHierarchyResolverOption.html) — default resolver and when to replace it.
- [The Java Virtual Machine Specification, Chapter 4 (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-4.html) — class-file format, static/structural constraints, verification type checking, and `StackMapTable`.
- [The Java Virtual Machine Specification, Chapter 5 (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-5.html) — loading, linking, verification, and symbolic reference resolution.
- [JDK 27 Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html) — removal of launcher options `-verify`, `-verifyremote`, `-noverify`, and `-Xverify:none`.
