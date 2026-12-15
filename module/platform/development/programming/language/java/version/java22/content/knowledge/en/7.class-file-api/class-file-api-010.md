# Stack Maps, Bytecode Verification, and Handling Class Loading Errors

A `.class` file may have a readable binary structure while the bytecode inside is still invalid. For example, a branch may push a value of the wrong type onto the operand stack, an instruction may use an improperly initialized local variable, or control-flow branches may have incompatible stack states. The JVM must verify these conditions before allowing the bytecode to execute.

**StackMapTable** stores type descriptions of local variables and the operand stack at specific points in a method. These frames support verification via type checking. With the modern Class-File API, you can check a class file with `ClassFile.verify(...)`, while understanding how the API generates or reuses stack maps when creating and transforming bytecode.

The Class-File API appeared in preview in Java 22 and became a stable API starting in Java 24 under JEP 484. `ClassFile.verify`, `StackMapTableAttribute`, and `ClassFile.StackMapsOption` are final APIs from Java 24, usable on JDK 27 without enabling preview. `StackMapTable` has been part of the class-file format since Java 6; it is not a new feature added in Java 22.

## 1. Why does the JVM need to verify bytecode?

Java source code is converted into bytecode by the compiler. The JVM cannot rely solely on a `.class` file having the right magic number or a parseable constant pool to conclude that the program is type-safe.

During method execution, the JVM manages two critical data areas:

- **Local variables**: slots storing the method's parameters and local variables.
- **Operand stack**: an intermediate stack used by bytecode to pass operands between instructions.

Each instruction has requirements on input data types and stack state. For instance, an integer addition instruction requires two `int` values; a method invocation instruction requires arguments matching the descriptor; an `areturn` instruction must return a reference matching the method's return type.

The verifier checks control flow and data types to ensure instructions can execute according to JVM rules. This prevents bytecode from manipulating the operand stack or local variables with invalid types.

## 2. What is StackMapTable?

`StackMapTable` is an attribute inside a method's `Code` attribute. It contains stack map frames. Each frame describes the type state of local variables and the operand stack at a bytecode position, typically the start of a basic block or the target of a control-flow branch.

For example, a method with an `if/else` condition creates multiple bytecode branches. When the branches merge, the verifier needs to know the expected type state at the merge point. Stack map frames provide information for the JVM to check whether the actual state from each branch is compatible.

```mermaid
flowchart TD
    A[Bytecode starts] --> B{Condition}
    B -->|true| C[Branch A]
    B -->|false| D[Branch B]
    C --> E[Merge point]
    D --> E
    E --> F[Next instruction]
    G[Stack map frame at merge point] -. describes local and operand stack types .-> E
```

A `StackMapFrameInfo` describes:

| Component | Meaning |
| --- | --- |
| `target()` | Label indicating the bytecode position where the frame applies |
| `locals()` | Verification types of local variables at that position |
| `stack()` | Verification types of values on the operand stack |
| `frameType()` | The `frame_type` value in the class-file format |

Verification types can represent primitive verification types, `null`, object types, `uninitializedThis`, or a newly created object not yet finished initializing. This is a type model serving the verifier, not the actual runtime values of variables.

### 2.1. Relationship between StackMapTable and class-file version

`StackMapTable` was introduced into the class-file format in Java 6, corresponding to major version 50. For class files with major version 50 or higher, if the `Code` attribute has no `StackMapTable`, the JVM treats the method as having an implicit empty stack map table. Therefore, you cannot conclude a class file is invalid just because you do not see this attribute.

The first stack map frame of a method is derived from the method descriptor and the method's initial state. Subsequent frames describe the state at points requiring checks in control flow.

## 3. How do stack maps support verification?

The verifier analyzes bytecode by basic blocks. At each point with a frame, the verifier compares the type state inferred from preceding instructions with the state described in the stack map. If the two states are incompatible, the bytecode fails type checking.

Illustrative example of operand stack state:

```text
Expected state at merge point:
  locals = [int, java/lang/String]
  stack  = [int]

State produced by a branch:
  locals = [int, java/lang/String]
  stack  = [java/lang/String]

Result:
  Incompatible because operand stack requires int but branch produces String.
```

The example above illustrates the principle of type checking, not a dump of a specific class file. The verifier also checks other rules such as argument types in method calls, return value types, object initialization, and control-flow validity.

## 4. Reading and checking a class file with ClassFile.verify

Starting in Java 24, the Class-File API provides `verify` overloads to check a class file from a `Path`, `byte[]`, or `ClassModel`. The result is a list of `VerifyError`s:

- Empty list: no verification errors were detected within the API's verification scope.
- Non-empty list: each `VerifyError` describes a detected verification error.
- Unreadable files, malformed formats, or versions unsupported by the runtime can cause parsing to fail before returning a list of verification errors.

Example checking a `.class` file by path:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class VerifyClassFile {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java VerifyClassFile <class-file-path>");
        }

        Path classPath = Path.of(args[0]);
        ClassFile classFile = ClassFile.of();

        try {
            List<VerifyError> errors = classFile.verify(classPath);

            if (errors.isEmpty()) {
                System.out.println("No bytecode verification errors detected.");
                return;
            }

            System.out.println("Detected " + errors.size() + " errors:");
            for (VerifyError error : errors) {
                System.err.println("- " + error.getMessage());
            }
        } catch (IllegalArgumentException exception) {
            System.err.println("Cannot parse class file: "
                    + exception.getMessage());
        }
    }
}
```

Compile and run on JDK 24 or later:

```bash
javac VerifyClassFile.java
java VerifyClassFile out/com/example/Order.class
```

`ClassFile.verify(Path)` throws `IOException` if the file cannot be read. `IllegalArgumentException` may occur when the class file is malformed or its version is not supported by the runtime. Bytecode verification errors are returned as `List<VerifyError>`.

If you already have a byte array, you can call `classFile.verify(bytes)`. If you have already parsed into a `ClassModel`, you can call `classFile.verify(model)`. Using the same `ClassFile` context ensures verify and parse operations share the necessary configuration.

## 5. Configuring ClassHierarchyResolver when verifying

To check types in bytecode, the verifier sometimes needs to know inheritance relationships between classes and interfaces. For example, when two branches return two different object types, the verifier must determine an appropriate common supertype.

By default, `ClassHierarchyResolver.defaultResolver()` uses reflection and the system class loader to look up class information. This may be insufficient in applications using custom class loaders, plugin loaders, or agents. In such cases, configure a resolver appropriate for where the application's class files are stored.

Example using `ClassHierarchyResolver.ofResourceParsing(...)` to read metadata from `.class` resources via a class loader:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassHierarchyResolver;
import java.nio.file.Path;
import java.util.List;

public class VerifyWithApplicationLoader {
    public static void main(String[] args) throws IOException {
        ClassLoader loader = Thread.currentThread().getContextClassLoader();
        if (loader == null) {
            loader = ClassLoader.getSystemClassLoader();
        }

        ClassHierarchyResolver resolver =
                ClassHierarchyResolver.ofResourceParsing(loader)
                        .orElse(ClassHierarchyResolver.defaultResolver());

        ClassFile classFile = ClassFile.of(
                ClassFile.ClassHierarchyResolverOption.of(resolver));

        List<VerifyError> errors = classFile.verify(Path.of(args[0]));
        errors.forEach(error -> System.err.println(error.getMessage()));
    }
}
```

`ofResourceParsing` extracts information from class file resources found by the class loader, without eagerly loading the classes just to read inheritance relationships. `orElse` falls back to the default resolver when the first resolver lacks information about a class. If an environment has custom class-loading rules, choose a resolver that reflects the actual class path and class loaders.

## 6. StackMapTable in the Class-File API

The Class-File API models many attributes as traversable elements. `StackMapTable` is a special case: it is tightly coupled to bytecode and is handled by the library as part of `CodeModel`, rather than appearing as an ordinary element when traversing `CodeAttribute`.

The API provides the following types:

| Type | Role |
| --- | --- |
| `StackMapTableAttribute` | Models the StackMapTable attribute and provides factories to create the attribute |
| `StackMapFrameInfo` | Describes a frame, target position, local variables, and operand stack |
| `StackMapFrameInfo.VerificationTypeInfo` | Describes a verification type within a frame |
| `ClassFile.StackMapsOption` | Controls generating or dropping stack maps when writing a class file |

Normally, when just reading and checking a class file, use `ClassFile.verify(...)` instead of writing your own frame comparison algorithm. Manually constructing frames is only necessary when building or transforming bytecode at a low level.

### 6.1. Stack map generation options when creating bytecode

`ClassFile.StackMapsOption` has three modes:

| Option | Behavior |
| --- | --- |
| `STACK_MAPS_WHEN_REQUIRED` | Default; generates stack maps when required or reuses old stack maps if still compatible |
| `GENERATE_STACK_MAPS` | Forces stack map generation to run |
| `DROP_STACK_MAPS` | Does not generate stack maps; advanced users must supply frames themselves when bytecode requires them |

You can create a context with forced stack map generation:

```java
ClassFile classFile = ClassFile.of(
        ClassFile.StackMapsOption.GENERATE_STACK_MAPS);
```

This is an option for building or transforming class files. It does not replace `ClassFile.verify(...)` and does not make an ill-typed instruction sequence valid.

`DROP_STACK_MAPS` is only suitable for advanced bytecode tools capable of constructing `StackMapTableAttribute` themselves. If bytecode has branches or exception handlers and lacks required stack maps, the output class file may fail JVM verification.

## 7. Distinguishing parse, verify, and JVM class loading

These three steps answer different questions:

| Operation | Question answered | Typical result/error |
| --- | --- | --- |
| `ClassFile.parse(...)` | Can the class-file structure be parsed into a model? | `ClassModel`, or `IllegalArgumentException` if malformed or unsupported version |
| `ClassFile.verify(...)` | Does the bytecode pass the Class-File API's verification checks? | List of `VerifyError`, empty if no errors detected |
| JVM loading/linking | Can the class be loaded, linked, and used in a specific runtime environment? | `ClassFormatError`, `UnsupportedClassVersionError`, `VerifyError`, `NoClassDefFoundError`, and other linkage errors |

A parseable class file does not mean its bytecode is valid. Likewise, `ClassFile.verify` returning an empty list does not guarantee the class will load successfully in every application. Runtime behavior also depends on class loaders, modules, access permissions, dependencies, and binary compatibility.

## 8. Common errors when loading and linking classes

Errors during class loading are commonly subclasses of `LinkageError`. Distinguish the causes to handle them properly:

| Error | Common timing/cause | What to check |
| --- | --- | --- |
| `ClassFormatError` | The JVM reads a malformed or uninterpretable class file | Check byte source, packaging process, transformation tools, and whether the file is truncated/corrupted |
| `UnsupportedClassVersionError` | Major/minor version of the class file is not supported by the running JVM | Check compile and runtime JDKs; compile with an appropriate `--release` |
| `VerifyError` | Bytecode violates verification rules, such as invalid operand stack/local types | Check bytecode, stack maps, transformers, or bytecode generation libraries |
| `NoClassDefFoundError` | The JVM needs a class, but the class loader cannot find a suitable definition; can also occur after a previous class initialization failure | Check dependencies, class path/module path, class loaders, and prior initialization errors |
| `ClassCircularityError` | Superclass/superinterface relationships form an invalid cycle | Check inheritance declarations and dynamically generated classes |
| `NoSuchMethodError` / `NoSuchFieldError` | Compiled code references a member that does not exist in the runtime class version | Check dependency conflicts and binary compatibility |
| `IncompatibleClassChangeError` | Member or class/interface structure changed incompatibly with compiled bytecode | Align compile-time and runtime versions of libraries |
| `ExceptionInInitializerError` | Code in a static initializer or static field initializer throws an exception | Inspect the cause of the initialization error; this is not a stack map error |

`ClassNotFoundException` is a checked exception commonly encountered when calling `Class.forName(...)` or `ClassLoader.loadClass(...)` and failing to locate a class. It differs from `NoClassDefFoundError`, which is a `LinkageError` thrown during linking or when the runtime requires a class definition.

## 9. Example handling errors when defining a class from a byte array

When writing a custom class loader, use the `defineClass` overload that accepts a class name so the JVM checks the expected name against the name inside the class file. Avoid the old overload without a name parameter because that overload is deprecated.

```java
public class ByteArrayClassLoader extends ClassLoader {
    public ByteArrayClassLoader(ClassLoader parent) {
        super(parent);
    }

    public Class<?> define(String binaryName, byte[] classBytes) {
        Class<?> defined = defineClass(
                binaryName, classBytes, 0, classBytes.length);
        resolveClass(defined);
        return defined;
    }
}
```

Linkage errors can be caught at the class-loading boundary:

```java
try {
    ByteArrayClassLoader loader = new ByteArrayClassLoader(
            ClassLoader.getSystemClassLoader());

    Class<?> pluginClass = loader.define("com.example.Plugin", classBytes);
    System.out.println("Loaded: " + pluginClass.getName());
} catch (LinkageError error) {
    System.err.println("Cannot link class: " + error);
    throw error;
}
```

This snippet illustrates where linkage errors can arise. Real applications should log the class name, bytecode source, class loader, and relevant dependency versions; do not catch and ignore `LinkageError`, because the class may be in a state that cannot be safely used.

## 10. Workflow for diagnosing invalid bytecode

When encountering a class-loading error, check in this order:

1. **Confirm the right file**: check the path, checksum, size, and source that produced the bytecode.
2. **Check the version**: compare `java --version` with the JDK used to compile or transform the class.
3. **Parse the class file**: use `ClassFile.of().parse(path)` to detect structural errors and read metadata.
4. **Verify bytecode**: use `ClassFile.verify(path)` on JDK 24 or later; configure `ClassHierarchyResolver` if the application uses custom class loaders.
5. **Check the transform process**: if bytecode was produced by an agent, proxy, enhancer, or instrumentation tool, re-check instructions, branches, and stack maps after transformation.
6. **Check dependencies and linkage**: confirm that classes, methods, and fields referenced by the bytecode exist in the actual runtime.
7. **Reproduce on the target runtime**: test on the exact JDK, module path, class path, and class loader of the failing environment.

`javap -v` remains a useful command-line tool for inspecting a class file's bytecode, constant pool, and attributes. You can use it to cross-reference the dump with `ClassFile.verify` results without manually parsing the binary format using internal APIs.

## 11. Summary of API status

| Component | Current status |
| --- | --- |
| `StackMapTable` in the class-file format | Standard JVM class-file component since Java 6 (major version 50) |
| Class-File API in Java 22 | Preview under JEP 457 |
| Class-File API in Java 23 | Second preview under JEP 466 |
| `java.lang.classfile` in Java 24 and later | Final API under JEP 484 |
| `ClassFile.verify(...)` | Final API since Java 24; usable on JDK 27 |
| `StackMapTableAttribute` / `StackMapFrameInfo` | Final API since Java 24 |
| `ClassFile.StackMapsOption` | Final API since Java 24; controls generating or dropping stack maps when writing class files |

When working with bytecode today, use `java.lang.classfile` and `ClassFile.verify` on JDK 24 or later. The Class-File API previews in Java 22/23 are only of historical significance; do not use incubator packages or internal APIs for new tools.

## 12. References

- [JEP 457 — Class-File API (Preview in Java 22)](https://openjdk.org/jeps/457)
- [JEP 466 — Class-File API (Second Preview in Java 23)](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API (Final in Java 24)](https://openjdk.org/jeps/484)
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassFile.StackMapsOption — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html)
- [ClassHierarchyResolver — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassHierarchyResolver.html)
- [StackMapTableAttribute — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/attribute/StackMapTableAttribute.html)
- [StackMapFrameInfo — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/attribute/StackMapFrameInfo.html)
- [The Java Virtual Machine Specification, Chapter 4 — Class File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html)
- [The Java Virtual Machine Specification, Chapter 5 — Loading, Linking, and Initializing](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-5.html)
- [ClassLoader — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassLoader.html)
