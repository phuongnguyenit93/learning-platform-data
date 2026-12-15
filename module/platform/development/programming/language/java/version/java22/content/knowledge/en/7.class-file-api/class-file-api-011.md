# Class-File Versions, New Attributes, and Compatibility Limits Across JDKs

Every `.class` file carries a format version that the JVM must understand. This version is represented by two numbers: **major.minor**. When a newer JDK adds constant pool structures, bytecode, or class-file attributes, older JDKs may be limited in reading those files.

Therefore, when releasing a Java library or application, determine the lowest JDK on which the program must run, choose the right bytecode level, check any new attributes and structures used, and ensure all dependencies share the same compatibility level. This lesson uses Java 27 as the current baseline as of 25-11-2026: JDK 27 reached GA in September 2026 with major version 71; JDK 25 is the latest LTS release. [Java 27 release source](https://www.oracle.com/news/announcement/oracle-releases-java-27-and-strengthens-post-quantum-cryptography-support-2026-09-15/).

## 1. Structure and meaning of class-file versions

A class file is a binary format that the JVM loads, links, and verifies. The start of the file has the magic number `0xCAFEBABE`, followed by two version fields:

```text
ClassFile {
    u4 magic;          // 0xCAFEBABE
    u2 minor_version;
    u2 major_version;
    u2 constant_pool_count;
    cp_info constant_pool[...];
    u2 access_flags;
    u2 this_class;
    u2 super_class;
    ...
    field_info fields[...];
    method_info methods[...];
    attribute_info attributes[...];
}
```

`major_version` identifies the generation of the class-file format. `minor_version` supplements information within the same major version; since Java 12, it has also been used to mark class files that depend on preview features of a specific release.

The class-file version is not the source code version. For example, Java code can be written with Java 17 syntax, compiled by JDK 27, and produce a major 61 class file if `--release 17` is used.

## 2. Major version table from Java 8 to Java 27

Commonly encountered major versions:

| Java SE | Major version | Stable format example |
|---:|---:|---:|
| 8 | 52 | `52.0` |
| 9 | 53 | `53.0` |
| 10 | 54 | `54.0` |
| 11 | 55 | `55.0` |
| 12 | 56 | `56.0` |
| 13 | 57 | `57.0` |
| 14 | 58 | `58.0` |
| 15 | 59 | `59.0` |
| 16 | 60 | `60.0` |
| 17 | 61 | `61.0` |
| 18 | 62 | `62.0` |
| 19 | 63 | `63.0` |
| 20 | 64 | `64.0` |
| 21 | 65 | `65.0` |
| 22 | 66 | `66.0` |
| 23 | 67 | `67.0` |
| 24 | 68 | `68.0` |
| 25 | 69 | `69.0` |
| 26 | 70 | `70.0` |
| 27 | 71 | `71.0` |

According to the Java Virtual Machine Specification version 27, a Java SE 27-compatible JVM supports major versions from 45 to 71. Older major versions in this range remain supported. An older JVM cannot load a class file with a major version higher than it supports; a common error is `UnsupportedClassVersionError`.

For example:

- JDK 17 supports class files up to major 61.
- JDK 22 supports up to major 66.
- JDK 25 supports up to major 69.
- JDK 27 supports up to major 71.

Thus, a `71.0` class file runs on JDK 27 but does not run directly on JDK 25. Conversely, a `61.0` class file can be loaded by a newer JVM if it does not depend on APIs or behaviors present only in newer JDKs.

## 3. Minor version and preview indicators

For class files from Java 12 onward (major 56 and above), valid `minor_version` values are only two values:

| Minor version | Meaning |
|---:|---|
| `0` | The class file uses the stable format of that major version. |
| `65535` | The class file depends on preview features of the exact Java release corresponding to the major version. |

Before Java 12, minor versions had a different history; for major versions from 45 to 55, the specification allowed different minor values. When developing and inspecting modern class files, focus on the two values `0` and `65535`.

### Preview example in Java 27

Java 27 currently has a preview language feature (Primitive Types in Patterns); JVMS 27 defines no preview VM features. When compiling code using preview syntax, the compiler still produces a `71.65535` class file. Preview must be enabled at both compile time and runtime:

```bash
javac --enable-preview --release 27 -d out src/demo/Main.java
java --enable-preview -cp out demo.Main
```

Preview class files are bound to the release that produced them. For example:

- `66.65535` is a class file depending on Java 22 preview features.
- `71.65535` is a class file depending on Java 27 preview features.

A `66.65535` class file can only be loaded by a Java 22 JVM with preview enabled. JDK 27 cannot load it, even when running with `--enable-preview`. Similarly, a `71.65535` class file only runs on JDK 27 with preview enabled. This is an intentional restriction because preview features can change or disappear between releases.

Note: the minor flag `65535` does not mean the entire Class-File API is in preview. The Class-File API was standardized in Java 24 via JEP 484 and remains a stable API in JDK 27. Minor version `65535` marks a **specific class file** as using preview features of the corresponding release.

## 4. Important class-file attributes added over time

Attributes are metadata attached to a class, field, method, `Code` section, or record component. Each attribute has its own name, length, and data region. Not all attributes serve the same role: some are needed by the JVM to interpret bytecode correctly, while others serve the Java libraries, reflection, or development tools.

Notable current attributes:

| First Java SE | Class file | Attribute | Role |
|---:|---:|---|---|
| 6 | `50.0` | `StackMapTable` | Supplies stack map frames for bytecode verification. |
| 7 | `51.0` | `BootstrapMethods` | Describes bootstrap methods used for `invokedynamic` and dynamic constants. |
| 8 | `52.0` | `MethodParameters` | Stores metadata about names and flags of method parameters. |
| 8 | `52.0` | `RuntimeVisibleTypeAnnotations`, `RuntimeInvisibleTypeAnnotations` | Stores type annotations at supported type locations. |
| 9 | `53.0` | `Module`, `ModulePackages`, `ModuleMainClass` | Describes the module, packages contained in the module, and the module's main class. |
| 11 | `55.0` | `NestHost`, `NestMembers` | Describes nest relationships so nested classes can access private members under nestmate rules. |
| 16 | `60.0` | `Record` | Marks a record class and describes record components. |
| 17 | `61.0` | `PermittedSubclasses` | Stores the list of permitted subclasses of a sealed class/interface. |

The Java 27 JVM Specification still lists 30 predefined attributes; the newest attributes in this list are `Record` from Java 16 and `PermittedSubclasses` from Java 17. No new predefined attributes were added to the class-file specification in releases Java 18 through Java 27.

### Distinguishing critical attributes from metadata

The JVMS divides predefined attributes into groups by role:

- **Critical to correct JVM interpretation of the class file**: e.g., `Code`, `StackMapTable`, `BootstrapMethods`, `NestHost`, `NestMembers`, `PermittedSubclasses`, and `ConstantValue`.
- **Important to the class library or tools**: e.g., `Record`, `Signature`, `InnerClasses`, `Exceptions`, `SourceFile`, and debug tables.
- **Metadata usable by libraries or tools**: e.g., annotations, `MethodParameters`, and module metadata.

For example, `PermittedSubclasses` is an attribute the JVM must understand to enforce sealed hierarchy rules. `Record` is important for the Java class library to identify records and provide reflection on record components. Runtime-visible annotations are read by reflection; runtime-invisible annotations typically serve compile-time or build-time tools.

Do not treat all attributes as optional information that can be removed without impact. Deleting or corrupting attributes can break bytecode verification, sealed type semantics, reflection, module resolution, or build tools.

## 5. Custom attributes and how the JVM handles unknown attributes

The JVMS allows compilers or tools to emit proprietary attributes. For example, a bytecode analysis tool might write metadata for debugging or custom optimization. However, attributes outside the JVM specification **must not alter the execution semantics of the class file**.

The JVM must silently ignore attributes it does not recognize. This allows a class file containing proprietary metadata to still be loaded by another JVM if its standard structural parts are compatible. Tools needing the proprietary metadata must still understand that attribute; if missing, the tool's functionality may not work properly.

The rule of ignoring attributes does not mean a class file using a new major format will run on an older JVM. The JVM still checks major/minor version, the constant pool, opcodes, critical standard attributes, and other structural constraints. A major 71 class file is still rejected by JDK 25 before ignoring custom attributes becomes relevant.

When creating custom attributes:

- Choose a namespaced name following Java naming conventions to avoid collisions with JVM or other tool attributes.
- Do not use custom attributes to alter bytecode semantics that the JVM must understand.
- Document which tools need to read the attribute and what happens if the attribute is ignored.
- Ensure class-file transformation tools preserve, update, or drop metadata intentionally.

## 6. Changes in the constant pool also affect compatibility

Not every change in the class-file format is an attribute. The constant pool has also been expanded across generations:

| First Java SE | Major version | New constant pool entries | Purpose |
|---:|---:|---|---|
| 7 | `51.0` | `CONSTANT_MethodHandle`, `CONSTANT_MethodType`, `CONSTANT_InvokeDynamic` | Supports method handles, method types, and `invokedynamic`. |
| 9 | `53.0` | `CONSTANT_Module`, `CONSTANT_Package` | Represents modules and packages in module descriptors. |
| 11 | `55.0` | `CONSTANT_Dynamic` | Represents constants computed dynamically via a bootstrap method. |

A class file must only use constant pool tags defined in that format version or earlier. Therefore, simply editing the two major version bytes in the header cannot make a modern class file a valid older class file. If constant pool tags, opcodes, attributes, or structures unique to a newer version remain inside, an older JVM still cannot interpret it properly.

## 7. How to read versions with current tools

### Using `javap`

The following command prints detailed information about a class file:

```bash
javap -verbose -classpath out demo.Main
```

In the output, look for the lines:

```text
minor version: 0
major version: 71
```

If you see `minor version: 65535`, the file depends on preview features of the release corresponding to the major version. `javap` also displays the constant pool, flags, descriptors, and attributes, which is very useful when investigating compatibility errors.

### Using the stable Class-File API

The Class-File API resides in the `java.lang.classfile` package of the `java.base` module. This API was in preview in Java 22 (JEP 457), second preview in Java 23 (JEP 466), and final from Java 24 (JEP 484). JDK 27 uses the stable API, without requiring `--enable-preview`.

Example reading major/minor version from a file:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class InspectClassVersion {
    public static void main(String[] args) throws Exception {
        Path classPath = Path.of(args[0]);
        ClassModel model = ClassFile.of().parse(classPath);

        System.out.printf(
            "Class: %s, version: %d.%d%n",
            model.thisClass().asInternalName(),
            model.majorVersion(),
            model.minorVersion()
        );

        System.out.println(
            "Runtime supports major up to: " + ClassFile.latestMajorVersion()
        );
    }
}
```

Run with JDK 27:

```bash
javac InspectClassVersion.java
java InspectClassVersion out/demo/Main.class
```

`ClassModel.majorVersion()` and `minorVersion()` return the two values from the header; `ClassFile.latestMajorVersion()` reports the latest major version supported by the current runtime. The Class-File API also provides `ClassFileVersion` to model the major/minor pair and `ClassFileFormatVersion` in `java.lang.reflect` for working with major versions.

## 8. Setting a target version when generating class files

When using the Class-File API to generate class files, you can set the version explicitly with `ClassBuilder.withVersion(major, minor)`. The example below creates a minimal class in the Java 17 format:

```java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;

public class GenerateJava17Class {
    public static void main(String[] args) {
        byte[] bytes = ClassFile.of().build(
            ClassDesc.of("demo.Generated"),
            classBuilder -> classBuilder
                .withVersion(ClassFile.JAVA_17_VERSION, 0)
                .withFlags(ClassFile.ACC_PUBLIC)
                .withSuperclass(ConstantDescs.CD_Object)
        );

        System.out.println("Generated bytes: " + bytes.length);
    }
}
```

`ClassFile.JAVA_17_VERSION` is major version 61. The minor argument `0` selects the stable format. When choosing a lower version, the bytecode generator must ensure the entire class-file content is also compatible with that version: do not add newer standard attributes, newer constant pool tags, opcodes, or structures not yet supported by the target JVM. Setting the header alone to an older major version is not enough to guarantee compatibility.

## 9. Choosing targets and controlling compatibility across JDKs

For regular source code, prefer `javac --release` rather than just combining `-source` and `-target`:

```bash
# Compile with JDK 27 while producing Java 17-compatible class files.
javac --release 17 -d out src/demo/Main.java
```

`--release 17` combines three constraints:

1. Uses Java 17 language rules during compilation.
2. Only allows Java/JDK APIs present in release 17.
3. Produces class files with major version 61.

If only `-target 17` is used, the compiler may still allow references to APIs only present in JDK 27, causing the program to compile cleanly but fail at runtime on JDK 17. `--release` prevents this error in compiled code.

`--release` does not downgrade the bytecode version of third-party libraries. If a dependency was compiled for major 71, an application targeting 17 still will not run on JDK 17. Check all JARs, plugins, annotation processors, agents, and generated code in the build.

Practical principles:

- Identify the lowest JDK required by the deployment environment, and set `--release` to that version.
- Use the same target across CI, local builds, and release pipelines.
- Check dependency bytecode, especially when libraries are updated to versions built with a newer JDK.
- Avoid directly editing major/minor in the header using a hex editor or simple script.
- If using preview features, keep both compilation and execution on the exact JDK release; do not use preview features for artifacts meant for broad distribution or running across multiple JDKs.
- For class files generated by a bytecode generator, use the stable Class-File API and verify the file after building.

## 10. Types of compatibility to distinguish

A class file may pass the major version check and the program still fail to run. Distinguish:

| Compatibility type | Question to answer | Example errors |
|---|---|---|
| Bytecode format | Does the JVM understand the major/minor, constant pool, opcodes, and attributes? | `UnsupportedClassVersionError`, `ClassFormatError`, `VerifyError`. |
| API/runtime | Do the classes, methods, and fields called by the program exist on the target JDK? | `NoClassDefFoundError`, `NoSuchMethodError`, `NoSuchFieldError`. |
| Modules and dependencies | Are required modules, packages, services, and libraries available and properly configured? | `FindException`, `LayerInstantiationException`, class-loading errors. |
| Behavior | Do APIs have the same runtime behavior or policy across JDKs? | Behavioral changes, new warnings, security or configuration errors. |

Class-file format compatibility is only one layer in the overall compatibility problem. Newer JDKs usually support older class files, but they cannot automatically supply missing APIs or dependencies that the program needs.

## 11. Checklist before releasing a library or application

- Determine the major/minor version of the generated class files.
- Set `--release` according to the lowest supported JDK.
- Check that all dependencies have a major version not exceeding the target runtime.
- Check any new constant pool tags and predefined attributes used.
- Do not release preview class files as stable artifacts.
- If using custom attributes, clearly identify which tools need to read them.
- Use `javap -verbose` or the Class-File API to inspect artifacts.
- Run integration tests on both the lowest supported JDK and the current JDK.

## 12. Conclusion

A class-file version is a `major.minor` pair, where major identifies the format generation and minor since Java 12 can mark preview with the value `65535`. JDK 27 currently supports majors 45 through 71; class files newer than the runtime are rejected, while preview class files can only be loaded by the exact release that created them with preview enabled.

Attributes and the constant pool have expanded across releases. Attributes such as `Module`, `NestHost`, `Record`, and `PermittedSubclasses` reflect new platform capabilities, whereas custom attributes must follow the rule of not altering JVM semantics. To maintain compatibility, choose targets with `--release`, check dependencies as well, and use the stable Class-File API from Java 24 when analyzing or generating class files.

## References

- [Java Virtual Machine Specification – Java SE 27, Chapter 1: Introduction](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-1.html)
- [Java Virtual Machine Specification – Java SE 27, Chapter 4: The Class File Format](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-4.html)
- [Java SE 27 `javac` Command – `--release` and `--enable-preview`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [JEP 484 – Class-File API](https://openjdk.org/jeps/484)
- [JEP 466 – Class-File API (Second Preview)](https://openjdk.org/jeps/466)
- [JEP 457 – Class-File API (Preview)](https://openjdk.org/jeps/457)
- [ClassFile – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassModel – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html)
- [ClassFileVersion – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileVersion.html)
