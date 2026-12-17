# Class File Structure, Major/Minor Versions, and Compatibility

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of the class file in the JVM's process of loading and executing a Java class.
- Read the high-level binary structure of a `.class` file, recognizing the constant pool, class information, fields, methods, and attributes.
- Determine the class file version from the two fields `major_version` and `minor_version`.
- Explain why a class file can run on one JVM but fails to run on another.
- Choose the appropriate compilation configuration and diagnose `UnsupportedClassVersionError` along with common compatibility errors.

## 1. Where Does the Class File Sit in the JVM Lifecycle?

The class file is the standard binary format describing a class or interface on the Java platform. The `javac` compiler typically generates `.class` files from `.java` source code, but this format is not exclusively tied to Java: Kotlin, Scala, Groovy, and bytecode generation tools can also produce class files for the JVM to load.

A class file contains the information the JVM needs to define the class: class name, superclass, implemented interfaces, fields, methods, bytecode, and accompanying metadata. It is not a copy of the source code. Local variable names or comments may not exist in the file if the compiler does not emit the corresponding metadata.

A typical processing flow is as follows:

```mermaid
flowchart TD
    A[Source code or bytecode generator] --> B[Class file .class]
    B --> C[Class loader locates and reads bytes]
    C --> D[JVM checks format and version]
    D --> E[Linking: verify, prepare, resolve]
    E --> F[Initialization]
    F --> G[Interpreter executes bytecode]
    G --> H[JIT compiles hot methods]
    H --> I[Native machine code]
```

The class loader can obtain the class bytes from a directory, JAR, module, network, or an application-defined source. When the JVM defines the class, it validates the class file structure and version, then performs the linking and initialization steps according to JVM rules. Bytecode in a method can be executed by the interpreter; methods that become sufficiently hot can be compiled by the JIT into machine code.

Therefore, the class file is a critical runtime input. If the file has an invalid format or a version exceeding the JVM's capabilities, the class may be rejected before the application can execute any method. If the file is accepted, the verifier continues checking bytecode validity and references are linked during execution.

The class file must also be distinguished from runtime data. A `.class` file is a storage representation; after loading, the JVM creates the corresponding runtime structures. In HotSpot, class metadata is typically managed in Metaspace; on each method invocation, the JVM creates a frame on the thread's stack; the interpreter and JIT use bytecode as the basis for execution. The heap, GC, and thread state are other parts of the runtime, not memory regions packaged verbatim inside the `.class` file.

## 2. Overall Binary Structure

The class file has a structure specified in the Java Virtual Machine Specification (JVMS), section *The class File Format*. Fields are stored in big-endian order: the most significant byte comes first.

Some commonly encountered basic data types:

| Type | Size | Meaning |
|---|---:|---|
| `u1` | 1 byte | Unsigned 8-bit integer |
| `u2` | 2 bytes | Unsigned 16-bit integer |
| `u4` | 4 bytes | Unsigned 32-bit integer |
| `u8` | 8 bytes | Unsigned 64-bit integer, used in some structures |

The `u2` and `u4` fields are not read as decimal digit strings in the file. They are binary values; for example, the two bytes `00 3D` represent the hex number `0x003D`, which is decimal `61`.

At a high level, a class file has components in the following order:

| Order | Field | Role |
|---:|---|---|
| 1 | `magic` | Identifies a class file with the constant `0xCAFEBABE` |
| 2 | `minor_version` | Minor version of the class file format |
| 3 | `major_version` | Major version of the class file format |
| 4 | `constant_pool_count` | Number of entries in the constant pool, including the reserved slot 0 |
| 5 | `constant_pool[]` | Strings, class names, descriptors, literals, and symbolic references |
| 6 | `access_flags` | Flags describing access permissions and properties of the class |
| 7 | `this_class` | Constant pool index identifying the current class |
| 8 | `super_class` | Constant pool index identifying the superclass |
| 9 | `interfaces_count`, `interfaces[]` | Count and list of interfaces |
| 10 | `fields_count`, `fields[]` | Count and descriptions of fields |
| 11 | `methods_count`, `methods[]` | Count and descriptions of methods or constructors |
| 12 | `attributes_count`, `attributes[]` | Class-level metadata |

Arrays have their element count determined by the preceding `*_count` field. The actual structure contains many nested fields, but the order above is a useful map when reading a class file.

### 2.1. Magic Number and Header

The first four bytes are always:

```text
CA FE BA BE
```

This value is called the *magic number*. If the first four bytes do not match, the data does not have a valid class file header. Following `magic` are `minor_version` and `major_version`, each two bytes long.

Example header of a standard Java 17 class file:

```text
CA FE BA BE 00 00 00 3D
| magic    | minor | major |
```

Decoding:

- `CA FE BA BE`: magic number.
- `00 00`: `minor_version = 0`.
- `00 3D`: `major_version = 61`.

Just the first eight bytes tell us this is a class file and its format version. They are not enough to conclude that the class file has valid bytecode or can run in a specific application.

### 2.2. Constant Pool

The constant pool is a table of constants and symbolic references used by the rest of the class file. Instead of repeating class names, method names, descriptors, or string literals in multiple places, the class file stores them in the constant pool and references them by index.

Some common entry types:

| Entry | Tag | Typical Content |
|---|---:|---|
| `CONSTANT_Utf8` | 1 | String encoded in modified UTF-8, commonly used for names and descriptors |
| `CONSTANT_Integer` | 3 | 32-bit integer constant |
| `CONSTANT_Float` | 4 | 32-bit floating-point constant |
| `CONSTANT_Long` | 5 | 64-bit integer constant |
| `CONSTANT_Double` | 6 | 64-bit floating-point constant |
| `CONSTANT_Class` | 7 | Reference to a class or interface name |
| `CONSTANT_String` | 8 | Reference to an entry containing a string |
| `CONSTANT_Fieldref` | 9 | Symbolic reference to a field |
| `CONSTANT_Methodref` | 10 | Symbolic reference to a class method |
| `CONSTANT_InterfaceMethodref` | 11 | Symbolic reference to an interface method |
| `CONSTANT_NameAndType` | 12 | Pairs a member name with a descriptor |
| `CONSTANT_MethodHandle` | 15 | Describes a method handle |
| `CONSTANT_MethodType` | 16 | Describes a method type |
| `CONSTANT_Dynamic` | 17 | Dynamically linked constant |
| `CONSTANT_InvokeDynamic` | 18 | Dynamically linked call site, commonly associated with lambdas or method references |
| `CONSTANT_Module` | 19 | Module name |
| `CONSTANT_Package` | 20 | Package name |

Not every class file contains all entry types. Entry types are identified by `tag`; the subsequent payload depends on that tag. An entry can reference another entry, so you must parse the structure properly rather than treating the constant pool as a simple list of strings.

Constant pool indices start at 1. Index 0 is reserved and does not represent a valid entry. `constant_pool_count` is the number of slots in the table, so normal valid indices fall within the range from 1 to `constant_pool_count - 1`. `CONSTANT_Long` and `CONSTANT_Double` occupy two consecutive slots; the second slot cannot be used as an independent entry. This rule often causes confusion when writing a custom class file parser.

Examples of class names and descriptors:

```text
java/lang/String       class name in internal name form
Ljava/lang/String;     descriptor of type String
I                      descriptor of int
(I)Ljava/lang/String;  method taking int and returning String
()V                    method taking no parameters and returning void
```

In a class file, class names typically use `/` to separate packages. A descriptor describes data types at the JVM level; it does not look identical to Java source code declarations.

### 2.3. Class and Interface Information

After the constant pool come `access_flags`, `this_class`, and `super_class`.

- `access_flags` describes properties such as `public`, `final`, `abstract`, `interface`, `annotation`, `enum`, or `module`.
- `this_class` points to the `CONSTANT_Class` entry describing the current class.
- `super_class` points to the superclass. `java.lang.Object` is a special case with no superclass and uses the value 0.
- `interfaces[]` contains indices to the interfaces that the class implements.

These fields allow the JVM to determine inheritance relationships and class types without re-reading source code. When loading a class, the JVM uses this information during verification, linking, and type resolution.

### 2.4. Fields and Methods

Each element in `fields[]` describes a field; each element in `methods[]` describes a method or constructor. Both share a general structure consisting of:

- `access_flags`: flags such as `private`, `protected`, `public`, `static`, `final`, `volatile`, `transient`, `synchronized`, `native`, or `abstract`, depending on the member kind.
- `name_index`: index to the member name in the constant pool.
- `descriptor_index`: index to the field type descriptor or the method's parameter and return type signature.
- `attributes_count` and `attributes[]`: additional descriptive attributes.

For example, the field `private int count;` has descriptor `I`. The method `String find(int id)` has descriptor `(I)Ljava/lang/String;`. Constructors normally have the special name `<init>`; a class's static initializer has the name `<clinit>`.

### 2.5. Attributes and Bytecode in `Code`

Attributes are an extensibility mechanism for attaching metadata to a class file. Each attribute has a name referenced via the constant pool, a data length, and its own payload. Attributes can appear at the class, field, or method level, or inside another attribute.

Some important attributes:

| Attribute | Typical Location | Purpose |
|---|---|---|
| `Code` | Method | Contains the method's bytecode and execution information |
| `StackMapTable` | Inside `Code` | Provides stack map frames to support bytecode verification |
| `Exceptions` | Method | Lists declared checked exceptions |
| `LineNumberTable` | Inside `Code` | Maps bytecode offsets to source line numbers for debugging |
| `LocalVariableTable` | Inside `Code` | Metadata about local variables, if emitted |
| `SourceFile` | Class | Original source file name, if present |
| `Signature` | Class, field, or method | Generic signature information |
| `RuntimeVisibleAnnotations` | Multiple locations | Annotations required to be present at runtime |
| `BootstrapMethods` | Class | Bootstrap information for dynamic call sites or dynamic constants |
| `NestHost`, `NestMembers` | Class | Nestmate access information |
| `Record` | Class | Describes record components |
| `PermittedSubclasses` | Class | List of permitted subclasses of a sealed class |

The `Code` attribute is the part that directly ties the class file to method execution. Its structure has the following main components:

- `max_stack`: maximum depth of the operand stack required by the method.
- `max_locals`: number of local variable slots needed for the method's frame, including slots reserved for parameters per JVM rules.
- `code_length` and `code[]`: length and sequence of bytecode instructions.
- `exception_table`: exception-protected regions and corresponding handlers.
- `attributes[]`: additional metadata, such as `StackMapTable` and tables used for debugging.

Methods with the `abstract` or `native` flag do not have `Code` bytecode in the manner of a normal method. Methods with a compiled body normally have a `Code` attribute.

During execution, the JVM creates a frame for the method invocation. The frame's operand stack and local variable area adhere to the limits described in `Code`. The verifier checks stack operations, data types, and control flow; afterwards, the interpreter or JIT can execute the accepted bytecode.

### 2.6. Attributes Can Change Across Versions

As Java adds language or runtime features, the class file format can gain additional constant pool entry types, flags, or attributes. For example, `BootstrapMethods` supports dynamic linking; `NestHost` and `NestMembers` support access between nestmates; `Record` describes records; `PermittedSubclasses` describes sealed classes; `Module` describes modules.

This explains why merely modifying the two major version bytes cannot turn a new class file into a compatible older class file. A newer file may contain tags, attributes, flags, or bytecode that an older JVM does not understand. The version is a contract covering the entire format and features used, not an arbitrary label that can be swapped at will.

## 3. Major Version and Minor Version

`major_version` and `minor_version` are two separate fields in the header. Both are unsigned 16-bit integers.

- **Major version** identifies the main version of the class file format and typically increments with each Java release.
- **Minor version** represents the minor version. For standard Java class files in modern releases, the value is typically `0`.

The table below lists values commonly needed when working with popular Java versions:

| Java release | Major version |
|---:|---:|
| Java 5 | 49 |
| Java 6 | 50 |
| Java 7 | 51 |
| Java 8 | 52 |
| Java 9 | 53 |
| Java 10 | 54 |
| Java 11 | 55 |
| Java 12 | 56 |
| Java 13 | 57 |
| Java 14 | 58 |
| Java 15 | 59 |
| Java 16 | 60 |
| Java 17 | 61 |
| Java 18 | 62 |
| Java 19 | 63 |
| Java 20 | 64 |
| Java 21 | 65 |
| Java 22 | 66 |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

From Java 5 onward, you can remember the rule `major version = Java version number + 44`. For example, Java 17 has major version 61, and Java 21 has major version 65. This is a quick lookup rule; when analyzing real files, verify with tools rather than relying solely on directory names or dependency names.

### 3.1. Minor Version and Preview Features

Since Java 12, the value `minor_version = 65535` (`0xFFFF`) is used to mark a class file that depends on a preview feature of that specific Java release. For example, a Java 17 preview class file has the version pair `61.65535`, whereas a regular Java 17 class file has `61.0`.

To run a class file that uses preview features, you must enable preview at runtime using `--enable-preview` and use the exact corresponding Java release. A preview class file from one release cannot be treated as a regular class file to run arbitrarily on another release. When compiling code using preview features, preview must be enabled in the compiler; when running, preview must also be enabled in the JVM.

Example header of a Java 17 class file using preview features:

```text
CA FE BA BE FF FF 00 3D
| magic    | minor | major |
```

`FF FF` is 65535; `00 3D` is still 61. This minor value does not mean the class file was compiled for a future Java version. It indicates the preview constraint tied to the exact release recorded in the major version.

## 4. How the JVM Checks Versions and Compatibility

The JVM needs to understand the class file format before it can define a class. An older runtime generally does not support major versions released after it. When an application loads a class file whose version exceeds the supported range, the JVM can throw `UnsupportedClassVersionError`.

A common example:

- An application or library is compiled with JDK 21, producing major 65 class files.
- The deployment environment runs Java 17, which supports class files up to major 61.
- When the JVM loads that class, it rejects it because the class file is newer than the format the runtime supports.

The error message usually states the class file version found and the maximum version recognized by the runtime. Read these two numbers to determine the remediation path: upgrade the runtime to a suitable version, or recompile the application and dependencies for a lower target.

A newer runtime can usually run older class files, provided the files are valid and the APIs, dependencies, and runtime behaviors required by the application still exist. However, "supported class file version" is only one condition. It does not guarantee full application compatibility.

### 4.1. Distinguishing Compatibility Layers

When an application fails to run, separate the issue into the following layers:

| Compatibility Layer | Question to Check | Potential Error Symptoms |
|---|---|---|
| Class file format | Does the JVM support this major/minor version and these file structures? | `UnsupportedClassVersionError`, `ClassFormatError` |
| Bytecode verification | Is the bytecode valid in terms of types, stack, and control flow? | `VerifyError` |
| Binary linkage and dependencies | Do referenced classes, fields, and methods exist with matching signatures? | `NoClassDefFoundError`, `NoSuchMethodError`, `NoSuchFieldError` |
| API/runtime | Does the runtime provide the APIs that the program calls? | Linkage errors or runtime errors depending on usage point |
| Application behavior | Are configuration, permissions, native libraries, and platform behaviors compatible? | Environment-dependent errors, which may appear after class loading |

For example, a library with major version 61 can be loaded by JVM 21 because JVM 21 supports that class file version. However, if the library calls a method that does not exist in the dependency version currently on the classpath, the application can still encounter `NoSuchMethodError`. This error is a binary linkage issue, not a major version error.

Some commonly confused errors:

- `UnsupportedClassVersionError`: the class file version is not supported by the runtime, typically caused by building with a JDK newer than the deployment runtime.
- `ClassFormatError`: the class file structure is invalid or unacceptable.
- `VerifyError`: the bytecode fails the verification step.
- `NoClassDefFoundError`: the JVM needs a class but cannot find or cannot define that class at runtime.
- `NoSuchMethodError` and `NoSuchFieldError`: compiled code references a method or field missing from the version of the class actually loaded.

The error message and stack trace serve as evidence to choose the investigation branch. You should not treat every class-loading error by mechanically switching JDKs.

### 4.2. Source Compatibility, Target Compatibility, and API Compatibility

These three concepts are related but not synonymous:

- **Source compatibility**: whether the source code uses syntax or language features understood by the chosen compiler.
- **Target class file compatibility**: whether the compiler emits class files with a major/minor version suitable for the target runtime.
- **API compatibility**: whether the compiled code calls only APIs that actually exist on the target runtime.

In JDK 9 and later, `javac --release N` is the appropriate choice when compiling for a specific Java release. This option constrains the language level, target class file version, and the set of Java SE APIs provided for that release.

For example, to build an application targeting Java 17 using a newer JDK:

```bash
javac --release 17 -d out src/com/example/Main.java
```

The older `-source` and `-target` options control syntax level and class file format, but on their own they do not guarantee the code only uses APIs present in the target release. If compiled with a newer JDK using `-source 17 -target 17`, the code could still reference APIs introduced only in the newer JDK. Therefore, prefer `--release` whenever possible.

`--release` only addresses the Java SE APIs managed by the compiler. It does not automatically turn third-party libraries into Java 17-compatible dependencies. Each dependency must still have class files and APIs compatible with the target runtime.

## 5. Inspecting Class Files and Runtime with JDK Tools

When encountering compatibility errors, inspect both the `.class` files and the JVM actually running the application. A development machine may have multiple JDKs installed; terminals, IDEs, Maven, Gradle, services, and containers might be using different runtimes.

### 5.1. Checking Compiler and Runtime Versions

```bash
java -version
javac -version
```

`java -version` shows the runtime invoked from the current terminal; `javac -version` shows the compiler invoked. The two commands can return different versions. If the application runs inside an IDE, service, CI, or container, check the Java configuration of that specific environment rather than inferring from a personal terminal.

With Maven or Gradle, also check which JDK the build tool is using and the toolchain/compiler configuration. For applications running in containers, inspect the runtime image and actual startup command. The JDK used to build and the JRE/JDK used to run do not have to be the exact same installation, but the target and dependencies must be compatible with the deployment runtime.

### 5.2. Using `javap -verbose` to Read Headers and Metadata

`javap` is a tool bundled with the JDK for inspecting class files. For example:

```bash
javap -verbose -classpath target/classes com.example.Main
```

Or specify the file path directly:

```bash
javap -verbose target/classes/com/example/Main.class
```

In the output, look for lines similar to:

```text
minor version: 0
major version: 61
```

These two lines confirm that the regular class file in the example above is Java 17. The verbose output also displays the constant pool, class flags, descriptors, and attributes. When you need to view bytecode instructions, you can combine with `-c`:

```bash
javap -c -verbose target/classes/com/example/Main.class
```

If `javap` cannot find the class, verify the file path, package, and classpath. For a class inside a JAR, you can include that JAR in the classpath:

```bash
javap -verbose -classpath path/to/library.jar com.example.LibraryClass
```

When suspecting a dependency is causing an error, inspect the exact class inside the JAR being loaded by the application. Checking the version of a class in the application's build directory is insufficient if the runtime is actually loading another copy from a dependency or different classpath.

### 5.3. Workflow for Diagnosing `UnsupportedClassVersionError`

Follow these steps in order to narrow down the root cause:

1. **Read the full error.** Record the offending class name, the major/minor version found, and the maximum level supported by the runtime if stated in the message.
2. **Identify the JVM running the application.** Check `java -version` in the exact runtime environment; for IDEs, services, or containers, inspect the corresponding configuration or image.
3. **Inspect the offending class file.** Run `javap -verbose` on the exact file or JAR used by the application.
4. **Identify the origin of the class.** The class may belong to the application, a third-party library, a plugin, an agent, or dynamically generated code. Do not inspect only the main class.
5. **Choose a fix.** Upgrade the runtime if the environment permits; if an older runtime must be kept, rebuild the application with the appropriate `--release` and replace dependencies with versions supporting that runtime.
6. **Re-verify the entire execution path.** Run the application with the exact deployment runtime and confirm required dependencies are also compatible.

For example, if the message indicates a class has major version 65 while the runtime only supports up to 61, the version table shows the class was built in Java 21 format while the runtime supports up to Java 17. There are two main remediation paths:

- Deploy on Java 21 or a newer runtime that supports that format, after confirming the environment and dependencies meet requirements.
- If Java 17 must be retained, compile the source code with `--release 17` and use dependency versions supporting Java 17. If a dependency only ships Java 21 class files, select a compatible older version or replace the dependency.

Do not directly edit the two version bytes in the header using a hex editor. Doing so only changes the numbers recorded in the file; it does not convert new bytecode, constant pool entries, attributes, or APIs back to an older format. The result may still be rejected or produce harder-to-diagnose verification/linkage errors. Recompile from source or obtain an artifact published for the correct target.

## 6. Common Compatibility Scenarios

### 6.1. Works Locally but Fails in Production

A developer builds with JDK 21 and runs the application locally on Java 21. However, the pipeline or production environment uses Java 17. The major 65 class files produced during the build cannot be supported by the Java 17 runtime.

The areas to check are the build configuration and production runtime. If production must use Java 17, set the release target to 17 in the build, verify dependencies, and run tests on Java 17 in CI or an equivalent environment.

### 6.2. Application Targets an Older Version, but a Dependency Targets a Newer One

The main application is compiled with `--release 17`, yet a newly added library was compiled for Java 21. When JVM 17 needs to load a class from that library, the application can still encounter `UnsupportedClassVersionError`.

The application's compilation target does not automatically downgrade the bytecode of dependent JARs. Inspect the class files inside dependencies and select library versions compatible with the target runtime.

### 6.3. Class File Has a Suitable Major Version but Still Fails

A class file with a runtime-supported major version can still fail due to missing classes, mismatched method signatures, invalid bytecode, incompatible native libraries, or misconfigured module/classpath settings. In such cases, categorize the error based on the message and stack trace. Upgrading the runtime only helps if the root cause is genuinely related to the runtime version.

### 6.4. Using Preview Features

An application compiled with preview features has minor version `65535`. The runtime must have `--enable-preview` enabled and must match the exact release that produced that class file. If you only verify that the major version matches while overlooking the minor version, your diagnosis will miss a critical condition.

### 6.5. Multi-Release JARs

A multi-release JAR can contain different implementations of the same class under `META-INF/versions/<N>/`, accompanied by `Multi-Release: true` in the manifest. The runtime selects the appropriate version for the running Java version according to multi-release JAR rules. This mechanism lets a library provide distinct implementations across releases, though each class file must still be compatible with the runtime that selects it. When inspecting this type of JAR, determine which entry the runtime selects rather than only checking the copy in the root directory.

## 7. Build Configuration to Control the Target

Setting an explicit target in the build prevents the JDK version on a developer's machine from inadvertently dictating the artifact format.

With the Maven Compiler Plugin, you can declare the release in the project configuration:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

With Gradle, configure `options.release` for Java compile tasks:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
```

The examples above target Java 17. Real-world projects must ensure the plugin and Gradle versions support the configuration style used. If a project has multiple modules or multiple source sets, verify that all of them use a consistent target; an overlooked module can emit newer class files.

A stable build process typically exhibits the following characteristics:

- Explicitly defines the product's target Java version.
- Uses `--release` or equivalent configuration to constrain APIs and class file versions.
- Controls the JDK version via toolchains or a standardized build environment.
- Verifies that dependencies, plugins, and annotation processors support the target runtime.
- Runs tests using the exact runtime version used in deployment.
- Records build and runtime Java versions in deployment logs to provide evidence for future investigations.

## 8. Connections to Other Runtime Topics

Understanding class files helps interpret runtime signals across other parts of the JVM:

- **Class loading and linking:** class loaders supply bytes to the JVM; the JVM reads the header, constant pool, inheritance relationships, and members before completing class definition.
- **Bytecode verification:** `Code` and `StackMapTable` supply data to validate types, the operand stack, and control flow. Verification errors can prevent a class from being accepted.
- **JIT compilation:** method bytecode serves as input to the interpreter and JIT. The JIT can optimize hot methods, though that process only happens after the class is loaded and runtime conditions are met.
- **Memory:** class files store metadata; after loading, the JVM creates runtime structures. On HotSpot, class metadata typically resides in Metaspace, while objects created during execution typically reside on the heap.
- **Threads and stacks:** when a thread calls a method, the frame uses local variable space and operand stack space according to the method's description. These limits are specified in the `Code` attribute.
- **GC and resource management:** class files do not contain heap dumps or GC logs. However, class bytecode and metadata help analysis tools understand the running program; during investigations, combine class file inspection with GC logs, thread dumps, heap dumps, or Java Flight Recorder depending on the issue type.

Therefore, when reading GC logs, thread dumps, heap dumps, or Java Flight Recorder recordings, class and method information can be traced back to the corresponding class file. Knowing how to identify the exact class file version prevents analyzing the wrong artifact or dependency compared to what is actually running in the JVM.

## 9. Self-Check After the Lesson

1. A file starts with `CA FE BA BE 00 00 00 41`. What are the magic number, minor version, and major version respectively? Which Java release does this major version correspond to?
2. Why does `constant_pool_count` not mean the largest constant pool index equals that exact value?
3. What is special about `CONSTANT_Long` and `CONSTANT_Double` when occupying slots in the constant pool?
4. An application is built on JDK 21 but must run on Java 17. Why is `javac --release 17` generally preferable to using only `-source 17 -target 17`?
5. An application has major 61 class files but encounters `NoSuchMethodError`. Why is raising the major version or editing the header not the right fix?
6. What condition is required at runtime for a class file with minor version `65535`?

## Summary

The class file is the binary contract between bytecode-generating tools and the JVM. The `CAFEBABE` header, major/minor fields, constant pool, class info, fields, methods, and attributes together describe the structure the runtime needs to understand. Major version indicates the primary format level; minor version can carry special meaning for preview features. To ensure compatibility, verify the JVM actually running the application, the class files of both the application and dependencies, the APIs used, and the build target configuration. When an older runtime must be supported, recompile with the appropriate target instead of directly editing the class file header.
