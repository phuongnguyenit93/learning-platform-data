# Reading Class Files

## Handling Malformed Input Data or Unsupported Versions

When reading a `.class` file, distinguish at least three scenarios: data that does not conform to class-file structure, a class file using a version unsupported by the current runtime, and bytecode that fails verifier checks. These scenarios occur at different stages and do not share a single exception type.

On JDK 24 and later, use the **public Class-File API** in `java.lang.classfile`. The API has been stable since Java 24 under [JEP 484](https://openjdk.org/jeps/484), so it works on JDK 24–27 without enabling preview. Java 23 was only the second preview of this API ([JEP 466](https://openjdk.org/jeps/466)); do not use old preview signatures in current code.

### Distinguishing Read Errors, Format Errors, and Class-Loading Errors

| Scenario | When Using the Class-File API | When the JVM Loads the Class |
|---|---|---|
| File unreadable, permission denied, or invalid path | `IOException` from file operations or `parse(Path)` | Class loading has not been reached. |
| Invalid header, truncated file, invalid constant pool/attribute | `ClassFile.parse(...)` throws `IllegalArgumentException`; due to lazy parsing, `ClassModel` accessors can also throw this error | Typically `ClassFormatError`. |
| Major/minor version unsupported by the runtime | `ClassFile.parse(...)` throws `IllegalArgumentException`; read the header to classify the specific cause | `UnsupportedClassVersionError`, a subclass of `ClassFormatError`. |
| Bytecode violates type-checking or instruction-structure rules | `ClassFile.verify(...)` returns a list of `VerifyError` instances found | JVM throws `VerifyError` when verifying the class. |
| Missing dependency or unlinkable reference | Not merely a structural read error; may require constant-pool and dependency analysis | May trigger linkage errors such as `NoClassDefFoundError` or other `LinkageError`s. |

Key point: **the Class-File API does not throw `ClassFormatError` or `UnsupportedClassVersionError` to report errors from `parse`**. Those two error types belong to the JVM class-loading path. For the file-reading API, the published exception for malformed data or unsupported versions is `IllegalArgumentException`.

### Identifying the Header and Class-File Version

According to JVMS §4.1, the beginning of a class file has the structure:

| Offset | Size | Field | Meaning |
|---:|---:|---|---|
| 0 | 4 bytes | `magic` | Always `0xCAFEBABE`, identifying a class file. |
| 4 | 2 bytes | `minor_version` | Minor version. |
| 6 | 2 bytes | `major_version` | Major version. |
| 8 | 2 bytes | `constant_pool_count` | Number of constant pool entries plus one. |

Multi-byte fields are stored in big-endian order. Therefore, when reading the header manually with `ByteBuffer`, set `ByteOrder.BIG_ENDIAN` and use unsigned conversion for the two `u2` fields.

Common major versions:

| Java | Major version |
|---|---:|
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

Java 27 supports major versions from 45 to 71. Do not hard-code `71` as the limit for all runtimes. Use `ClassFile.latestMajorVersion()` to obtain the latest major version supported by the running runtime; `ClassFile.latestMinorVersion()` returns the latest normal minor version. The API also provides `ClassFile.MAGIC_NUMBER`, `ClassFile.JAVA_27_VERSION`, and `ClassFile.PREVIEW_MINOR_VERSION`.

For class files from Java 12 onward (major 56 and above), valid `minor_version` values are `0` or `65535`:

- `0`: regular class file.
- `65535`: class file depending on preview features of the Java release matching its major version.

For example, class file `71.65535` depends on Java 27 preview features. The JVM may load this file only on Java 27 with preview enabled. A preview class file from an older release, such as `67.65535` from Java 23, cannot be loaded on Java 27 even with `--enable-preview` enabled, because preview features are tied to a specific release. This is a JVM rule; whether the Class-File API can parse it also depends on the versions supported by the current parser.

### Using the Class-File API for Safe Parsing

`ClassFile.of()` creates a context for reading class files. `parse(byte[])` reads from a byte array; `parse(Path)` reads directly from a path and declares `IOException` for I/O failures. Both can throw `IllegalArgumentException` if the file is malformed or its version is unsupported by the runtime.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class ReadClass {
    public static void main(String[] args) throws Exception {
        Path path = Path.of(args[0]);

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(path);

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.println("Version: "
            + model.majorVersion() + "." + model.minorVersion());
        System.out.println("Methods: " + model.methods().size());
    }
}
```

Class names from `ClassEntry.asInternalName()` use `/` to separate packages, such as `java/lang/String`. This is the internal class-file form of a binary name, not the dotted Java name.

### Parsing Is Lazy: Catch Errors Around the Entire Access Phase

The Class-File API does not necessarily decode all contents during the `parse` call. Parts such as constant pool entries, attributes, and instructions may be read when the application accesses them. Therefore, code that catches `IllegalArgumentException` only around `parse` can miss errors occurring in `model.methods()`, `method.methodName()`, or while reading bytecode.

Place both parsing and model traversal inside the same error-handling scope:

```java
try {
    ClassModel model = ClassFile.of().parse(bytes);

    String className = model.thisClass().asInternalName();
    for (var method : model.methods()) {
        String methodName = method.methodName().stringValue();
        System.out.println(className + "#" + methodName);
    }
} catch (IllegalArgumentException ex) {
    System.err.println("Malformed class file or unsupported version: "
        + ex.getMessage());
}
```

The API documentation also notes that lazy parse errors can occur in any accessor across the model tree. For example, obtaining an instruction object does not guarantee its operands are valid; a constant pool index error might only appear when calling an accessor to retrieve the operand.

### Validating Data Before Parsing

If class files arrive from uploads, external artifacts, or untrusted sources, check the size and header before parsing. `Files.readAllBytes()` can allocate memory proportional to the file size; an oversized file can cause memory pressure before the parser reports an error. The example below bounds the number of bytes read into memory, validates the header, and uses the dynamic version API.

```java
import java.io.IOException;
import java.io.InputStream;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

record ClassHeader(int major, int minor) { }

record ClassSummary(
    String name,
    int major,
    int minor,
    List<String> methods
) { }

public class SafeClassReader {
    // Application limit; choose according to actual artifact types.
    private static final int MAX_CLASS_BYTES = 16 * 1024 * 1024;

    static byte[] readBounded(Path path) throws IOException {
        try (InputStream in = Files.newInputStream(path)) {
            byte[] bytes = in.readNBytes(MAX_CLASS_BYTES + 1);
            if (bytes.length > MAX_CLASS_BYTES) {
                throw new IOException("Class file exceeds size limit");
            }
            return bytes;
        }
    }

    static ClassHeader readHeader(byte[] bytes) throws IOException {
        // Fixed header consists of magic, minor, major, and constant_pool_count.
        if (bytes.length < 10) {
            throw new IOException("Class file truncated before header completes");
        }

        ByteBuffer buffer = ByteBuffer.wrap(bytes).order(ByteOrder.BIG_ENDIAN);
        int magic = buffer.getInt();
        if (magic != ClassFile.MAGIC_NUMBER) {
            throw new IOException("Magic number is not 0xCAFEBABE");
        }

        int minor = Short.toUnsignedInt(buffer.getShort());
        int major = Short.toUnsignedInt(buffer.getShort());
        return new ClassHeader(major, minor);
    }

    static void checkVersion(ClassHeader header) throws IOException {
        int major = header.major();
        int minor = header.minor();
        int latestMajor = ClassFile.latestMajorVersion();

        if (major < ClassFile.JAVA_1_VERSION) {
            throw new IOException("Invalid major version: " + major);
        }
        if (major > latestMajor) {
            throw new IOException("Class file requires a newer JDK: major=" + major
                + ", runtime supports up to " + latestMajor);
        }

        // From Java 12 (major 56), minor can only be 0 or 65535.
        if (major >= ClassFile.JAVA_12_VERSION
                && minor != 0
                && minor != ClassFile.PREVIEW_MINOR_VERSION) {
            throw new IOException("Invalid minor version: " + minor);
        }

        if (major >= ClassFile.JAVA_12_VERSION
                && minor == ClassFile.PREVIEW_MINOR_VERSION
                && major < latestMajor) {
            System.err.println("Warning: class file uses preview of an older release; "
                + "the current JVM cannot load it.");
        }
    }

    static ClassSummary inspect(Path path) throws IOException {
        byte[] bytes = readBounded(path);
        ClassHeader header = readHeader(bytes);
        checkVersion(header);

        try {
            ClassFile classFile = ClassFile.of();
            ClassModel model = classFile.parse(bytes);

            String name = model.thisClass().asInternalName().replace('/', '.');
            List<String> methods = model.methods().stream()
                .map(method -> method.methodName().stringValue())
                .toList();

            return new ClassSummary(name, header.major(), header.minor(), methods);
        } catch (IllegalArgumentException ex) {
            throw new IOException(
                "Unable to parse class file: data may be corrupted "
                    + "or version unsupported by parser",
                ex
            );
        }
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: SafeClassReader <file.class>");
            return;
        }

        try {
            ClassSummary summary = inspect(Path.of(args[0]));
            System.out.println("Class: " + summary.name());
            System.out.println("Version: " + summary.major() + "." + summary.minor());
            summary.methods().forEach(name -> System.out.println("Method: " + name));
        } catch (IOException ex) {
            System.err.println("Failed to read class file: " + ex.getMessage());
        }
    }
}
```

The 16 MiB limit in this example is an application policy, not a JVMS limit. Adjust it based on valid artifact sizes in your system. If you need to process very large files or network streams, use an equivalent bounded-reading mechanism instead of loading unbounded data onto the heap.

`checkVersion` only checks the basic header. It does not replace the parser: the constant pool, attributes, descriptors, and bytecode still need to be checked by the Class-File API. `ClassFile.latestMajorVersion()` varies by runtime; on JDK 27, its value is `71`. Do not hard-code a fixed constant as the threshold for a program running across multiple JDKs.

### Classifying Preview Class Files

`ClassFile.PREVIEW_MINOR_VERSION` has the value `65535`. When major is 56 or higher, minor `65535` marks a class file depending on preview features of the corresponding release.

| Header | Meaning on JDK 27 | Loadable by JDK 27? |
|---|---|---|
| `67.0` | Regular class file from Java 23 | Yes, if structure and bytecode are valid. |
| `67.65535` | Class file using Java 23 preview | No, even with preview enabled on JDK 27. |
| `71.0` | Regular Java 27 class file | Yes, if structure and bytecode are valid. |
| `71.65535` | Class file depending on Java 27 preview | Only when running on JDK 27 with preview enabled. |
| `72.0` | Class file from a release newer than JDK 27 | Not supported by JDK 27; requires a newer runtime. |

`ClassFile.latestMinorVersion()` does not return `65535`, even when preview is enabled. It is a special minor version for preview, not the latest regular minor version. For applications supporting multiple JDKs, use `latestMajorVersion()` and `latestMinorVersion()` to inspect the current runtime, and handle `PREVIEW_MINOR_VERSION` separately.

### Verifying Bytecode After Parsing

Successful parsing means the API can construct a model from the class-file structure. It does not mean all bytecode passes verifier checks. You can use `ClassFile.verify(...)` to obtain verification errors:

```java
import java.lang.classfile.ClassFile;
import java.util.List;

// bytes obtained via readBounded(...) from the previous example.
List<VerifyError> errors = ClassFile.of().verify(bytes);

if (errors.isEmpty()) {
    System.out.println("No verifier errors detected");
} else {
    errors.forEach(error -> System.err.println(error.getMessage()));
}
```

`verify` returns a list of `VerifyError` instances; an empty list means no verifier errors were detected. If the input is malformed or has an unsupported version, the operation may still throw `IllegalArgumentException`. For untrusted files, apply size limits and header checks before calling `verify` just as when parsing.

Format checking and bytecode verification are two separate steps in the JVMS. Format checking validates structure such as attribute lengths, constant pool indices, truncated files, or trailing extra bytes. Verification additionally checks bytecode constraints such as types on the operand stack, local variable types, and branch targets. Being able to read a method's name does not prove its code is safe or can run successfully.

### When the JVM Loads a Class, Exceptions Differ from the Parser API

If an application actually defines or loads a class, the JVM has its own linkage errors:

```java
try {
    // Example illustrating the class-loading path; do not use to inspect untrusted files.
    Class<?> type = Class.forName("example.Plugin", false,
        Thread.currentThread().getContextClassLoader());
} catch (UnsupportedClassVersionError ex) {
    System.err.println("Class file compiled for an incompatible JDK");
} catch (ClassFormatError ex) {
    System.err.println("Malformed class file");
} catch (VerifyError ex) {
    System.err.println("Bytecode failed verification");
} catch (LinkageError ex) {
    System.err.println("Class linkage error: " + ex);
} catch (ClassNotFoundException ex) {
    System.err.println("Class not found: " + ex.getMessage());
}
```

`UnsupportedClassVersionError` is a subclass of `ClassFormatError`, so catch it before `ClassFormatError` if you need a distinct message. `VerifyError` and other linkage errors occur in later stages of loading/linking a class. The snippet above only illustrates JVM error classification; to inspect input artifacts, use the Class-File API without loading or initializing classes.

### Using `javap` for Quick Diagnosis

When you need a quick look at file information from the command line, `javap` is a tool included with the JDK:

```bash
javap -verbose Example.class
```

In the output, look for `minor version`, `major version`, `Constant pool`, `this_class`, `super_class`, `interfaces`, `fields`, `methods`, and attributes. With JDK 27, `major version: 71` corresponds to Java 27. If `javap` reports that the class file version is newer than the tool running, use `javap` from a matching JDK to read the file.

`javap` is well suited for manual inspection and debugging. The Class-File API is well suited when you need to integrate class-file reading, analysis, or transformation into a Java program. There is no need to write a custom byte-by-byte parser for the constant pool and attributes when the standard API already supports these structures.

### API History and Status

| JDK | JEP | Status |
|---|---|---|
| Java 22 | [JEP 457](https://openjdk.org/jeps/457) | Class-File API first preview. |
| Java 23 | [JEP 466](https://openjdk.org/jeps/466) | Second preview; API continued to be refined. |
| Java 24 | [JEP 484](https://openjdk.org/jeps/484) | API finalized and became stable. |
| Java 25–27 | Java SE API | `java.lang.classfile` continues as a public, stable API; `--enable-preview` not required. |

Because the API has been stable since Java 24, new code should use `java.lang.classfile` on JDK 24 or later. If an application must run on JDK 23, the API version in JDK 23 was still in preview with different signatures; maintain separate version-specific implementations rather than taking current examples and blindly enabling preview.

### Compiling and Running

The `SafeClassReader.java` example uses the stable Class-File API from Java 24:

```bash
javac --release 24 SafeClassReader.java
java SafeClassReader path/to/Example.class
```

On JDK 27, replace `24` with `27`. `--enable-preview` is not required; `java.lang.classfile` belongs to the `java.base` module.

### Recommended Error-Handling Workflow

1. Bound the input size before reading into memory; handle `IOException` separately.
2. Verify the file has a complete header and the correct magic number, and read major/minor versions as big-endian.
3. Compare major against `ClassFile.latestMajorVersion()`; recognize minor `65535` separately to account for preview and release-binding rules.
4. Call `ClassFile.of().parse(...)`; handle `IllegalArgumentException` for malformed structures or versions unsupported by the current parser.
5. Keep accesses to `ClassModel`, the constant pool, attributes, and instructions within the same error-handling scope because parsing is lazy.
6. If bytecode checking is needed, call `ClassFile.verify(...)` and handle the `VerifyError` list separately from parse errors.
7. Load a class only when the system genuinely needs to execute it and appropriate trust policies, class-loader isolation, and dependency controls are in place.

### Official References

- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html)
- [ClassFileVersion — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileVersion.html)
- [ClassFileFormatVersion — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileFormatVersion.html)
- [ClassFormatError — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassFormatError.html)
- [UnsupportedClassVersionError — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/UnsupportedClassVersionError.html)
- [JVMS Java SE 27, Chapter 4: The Class File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html)
- [JVMS Java SE 27, Chapter 5: Loading, Linking, and Initializing](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-5.html)
- [JEP 484: Class-File API](https://openjdk.org/jeps/484)
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466)
- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457)
