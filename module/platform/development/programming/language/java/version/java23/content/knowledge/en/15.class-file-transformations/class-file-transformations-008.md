# Verifying Class Files with `ClassFile.verify`

When a class file is compiled, generated automatically, or transformed by a bytecode tool, successfully writing the file to disk does not prove its contents are valid for the JVM. A class file may contain structures or bytecode that violate format constraints. `ClassFile.verify` provides a proactive way to check it via a Java API and returns a list of any verification errors found.

The Class-File API resides in `java.lang.classfile` and became an official API in Java 24 under JEP 484. The API was introduced in preview in Java 22 (JEP 457), continued in Java 23 (JEP 466), and was then finalized. Accordingly, the examples in this lesson use the stable API on JDK 24 and later, specifically JDK 27; `--enable-preview` is not needed, and older preview versions of the API are not used.

## 1. What Does `ClassFile.verify` Do?

`ClassFile.verify` checks a class file and returns a `List<VerifyError>`:

- Empty list: no verification errors were found.
- Non-empty list: each element describes a detected verification error.
- File reading failures are still reported via `IOException`.
- Malformed files or class file versions unsupported by the runtime may cause `IllegalArgumentException` during parsing or verification.

JDK 27 provides three overloads:

| Method | When to Use |
| --- | --- |
| `verify(Path path)` | Directly checks a `.class` file on disk; convenient for CLIs and build pipelines |
| `verify(byte[] bytes)` | Checks bytes currently in memory, such as output from a class file generator or transformer |
| `verify(ClassModel model)` | Checks an already-parsed model, avoiding reading and re-parsing the same data |

Simplest example:

```java
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class VerifyOneClass {
    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java VerifyOneClass <path-to-class-file>");
        }

        Path path = Path.of(args[0]);

        try {
            List<VerifyError> errors = ClassFile.of().verify(path);

            if (errors.isEmpty()) {
                System.out.println("No verification errors found: " + path);
                return;
            }

            System.err.println("Verification errors in " + path + ":");
            for (int i = 0; i < errors.size(); i++) {
                VerifyError error = errors.get(i);
                System.err.printf("%d. %s%n", i + 1, error.getMessage());
            }

            System.exit(1);
        } catch (java.io.IOException ex) {
            System.err.println("Cannot read class file: " + ex.getMessage());
            System.exit(2);
        } catch (IllegalArgumentException ex) {
            System.err.println("Cannot parse or verify class file: "
                    + ex.getMessage());
            System.exit(2);
        }
    }
}
```

Compile and run with JDK 27:

```bash
javac VerifyOneClass.java
java VerifyOneClass build/classes/java/main/com/example/OrderService.class
```

Here, `VerifyError` is an object returned inside the list, not an exception that the program waits to catch one by one. You must inspect the returned list and determine the check outcome based on whether the list is empty.

## 2. Distinguishing Verification Errors from Read and Parse Errors

Not every problematic `.class` file is represented as an item in `VerifyError`. There are three distinct stages:

| Stage | Example | How the API Reports Errors |
| --- | --- | --- |
| Reading file | File does not exist, missing read permission, I/O error | `IOException` from the `verify(Path)` overload |
| Parsing class file | Bad header, truncated structure, invalid data, version beyond runtime capability | May throw `IllegalArgumentException` when parsing or accessing the model |
| Verification | Parsed structure fails verification constraints | `VerifyError` objects in the returned list |

`ClassFile.parse(Path)` constructs a `ClassModel` lazily. Some parts of the class file are analyzed only when an accessor or the verifier needs them. Therefore, `parse` returning a model does not mean the entire content has already been validated; `IllegalArgumentException` can still occur on subsequent access. If your goal is to verify a file on disk, calling `verify(Path)` directly avoids building a parse-then-verify pipeline yourself.

Example distinguishing the cases with separate diagnostics:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class VerifyWithDiagnostics {
    static boolean verify(Path path) {
        try {
            List<VerifyError> errors = ClassFile.of().verify(path);
            if (errors.isEmpty()) {
                System.out.println("PASS " + path);
                return true;
            }

            System.err.println("VERIFY FAILED " + path);
            errors.forEach(error ->
                    System.err.println("  " + error));
            return false;
        } catch (IOException ex) {
            System.err.println("I/O FAILED " + path + ": " + ex.getMessage());
            return false;
        } catch (IllegalArgumentException ex) {
            System.err.println("PARSE/FORMAT FAILED " + path + ": "
                    + ex.getMessage());
            return false;
        }
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass one class file path");
        }
        if (!verify(Path.of(args[0]))) {
            System.exit(1);
        }
    }
}
```

Do not swallow all errors or print `PASS` unless the list is empty. I/O failures, parse failures, and verification failures must all cause the check step to fail, while being reported distinctly so you know whether to fix the file, the reading environment, or the bytecode.

## 3. Verifying Bytes and Models in Memory

When another tool has generated or transformed a class file, the output is usually a `byte[]`. You can verify it directly before writing to disk:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class VerifyClassBytes {
    public static void main(String[] args) throws Exception {
        Path input = Path.of(args[0]);
        byte[] bytes = Files.readAllBytes(input);

        ClassFile classFile = ClassFile.of();

        // Option 1: verify the byte array directly.
        List<VerifyError> byteErrors = classFile.verify(bytes);

        // Option 2: parse into a model, then verify the model.
        ClassModel model = classFile.parse(bytes);
        List<VerifyError> modelErrors = classFile.verify(model);

        if (!byteErrors.isEmpty() || !modelErrors.isEmpty()) {
            throw new IllegalStateException("Class file verification failed");
        }

        System.out.println("Class file passed verification: " + input);
    }
}
```

In practice, choose just one overload matching the data you already have. The example above calls both to illustrate the API; there is no need to verify twice in a production workflow. If you already hold a `ClassModel`, use `verify(model)`. If you only have bytes, use `verify(bytes)`. If the file is on disk, use `verify(path)`.

## 4. How the Class Hierarchy Resolver Affects Verification

Certain verification rules require knowing inheritance and interface implementation relationships in order to determine the types of values on the operand stack. The Class-File API uses `ClassHierarchyResolver` to supply that information.

The default resolver is `ClassHierarchyResolver.defaultResolver()`. It uses reflection with the system class loader to locate and inspect classes. This approach may be unsuitable when:

- Classes under verification reside only in an application class loader or custom class loader.
- A tool is analyzing artifacts prior to deployment and does not want to load classes into the JVM.
- An instrumentation/agent tool does not want the default resolver to load system classes that have not yet been loaded.

When class files and dependencies can be read as resources through a class loader, use `ClassHierarchyResolver.ofResourceParsing(loader)`. This resolver extracts hierarchy information by parsing class file resources rather than loading classes via reflection.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassHierarchyResolver;
import java.lang.classfile.ClassFile.ClassHierarchyResolverOption;
import java.nio.file.Path;
import java.util.List;

public class VerifyWithApplicationLoader {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java VerifyWithApplicationLoader <class-file>");
        }

        ClassLoader loader = Thread.currentThread().getContextClassLoader();
        if (loader == null) {
            loader = ClassLoader.getSystemClassLoader();
        }

        ClassHierarchyResolver resolver =
                ClassHierarchyResolver.ofResourceParsing(loader);

        ClassFile classFile = ClassFile.of(
                ClassHierarchyResolverOption.of(resolver));

        List<VerifyError> errors = classFile.verify(Path.of(args[0]));
        if (errors.isEmpty()) {
            System.out.println("No verification errors found.");
        } else {
            errors.forEach(error -> System.err.println(error.getMessage()));
            System.exit(1);
        }
    }
}
```

If the application has its own class loader, pass the loader that can locate class resources for the relevant types. If the hierarchy lives in another artifact repository, you can build a custom `ClassHierarchyResolver` from that repository's metadata or use the `ofResourceParsing(Function<ClassDesc, InputStream>)` overload to map descriptors to class file streams.

Do not default to `ofClassLoading(loader)` for untrusted files. That method obtains hierarchy information via reflection on classes loaded by the loader. When you only need to verify artifacts before running them, resource parsing provides better control over class loading.

## 5. Scanning a Directory of Class Files

In a build pipeline, you often need to verify every `.class` file in an output directory rather than invoking a program per file. The following example walks a directory, counts passing and failing files, and distinguishes verification errors from read/parse errors:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class VerifyClassDirectory {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java VerifyClassDirectory <classes-directory>");
        }

        Path root = Path.of(args[0]);
        ClassFile classFile = ClassFile.of();
        int passed = 0;
        int failed = 0;

        try (Stream<Path> paths = Files.walk(root)) {
            for (Path path : paths
                    .filter(Files::isRegularFile)
                    .filter(p -> p.toString().endsWith(".class"))
                    .toList()) {
                try {
                    List<VerifyError> errors = classFile.verify(path);
                    if (errors.isEmpty()) {
                        passed++;
                    } else {
                        failed++;
                        System.err.println("VERIFY FAILED: " + path);
                        errors.forEach(error ->
                                System.err.println("  " + error.getMessage()));
                    }
                } catch (IOException | IllegalArgumentException ex) {
                    failed++;
                    System.err.println("UNREADABLE/INVALID: " + path
                            + " - " + ex.getMessage());
                }
            }
        }

        System.out.printf("Passed: %d, failed: %d%n", passed, failed);
        if (failed != 0) {
            System.exit(1);
        }
    }
}
```

Run the program:

```bash
javac VerifyClassDirectory.java
java VerifyClassDirectory build/classes/java/main
```

In a build pipeline, you can run this step after `javac` or after an instrumentation/transformation tool. Proceed with packaging or releasing only when the failure count is 0. Log the file path alongside the error message so you can trace back to the offending artifact.

## 6. Using `verify` After Generating or Transforming a Class File

The Class-File API can build or transform class files without automatically performing full consistency verification. Builders validate values representable within the format, but passing representable sequences or structures does not guarantee that relationships among elements, bytecode, and stack maps are all valid.

Therefore, when a generator or transformer tool produces a `byte[]`, call `verify` before writing the result or passing the file further down the pipeline:

```java
import java.lang.classfile.ClassFile;
import java.util.List;

static byte[] verifyBeforeWrite(ClassFile classFile, byte[] transformedBytes) {
    List<VerifyError> errors = classFile.verify(transformedBytes);
    if (!errors.isEmpty()) {
        String details = errors.stream()
                .map(VerifyError::getMessage)
                .reduce((left, right) -> left + System.lineSeparator() + right)
                .orElse("Unknown verification error");
        throw new IllegalStateException(
                "Transformed class file is not valid:" + System.lineSeparator()
                        + details);
    }
    return transformedBytes;
}
```

This acts as a quality gate for tool-generated artifacts. If verification fails, check common causes:

- Bytecode places incompatible data types on the operand stack or in local variables.
- Control branches and stack map frames are incompatible.
- Constructors or object initialization paths violate JVM rules.
- Hierarchy information required for verification is missing from the resolver.
- A transformation changed instructions without updating corresponding dependent structures.

After fixing the issue, re-run verification on the exact final bytes to be written out. Do not verify only the pre-transform model and assume the post-transform bytes remain valid.

## 7. `ClassFile.verify` Does Not Replace Link and Runtime Checks

Verification is one part of class file checking, not a guarantee that the entire application will run properly. The JVM also performs linking and resolution according to class loaders, modules, and the actual runtime environment.

| Check | `ClassFile.verify` | Must Check at Another Step |
| --- | --- | --- |
| Class file structure and verification constraints | Yes, within the scope of the verifier and provided hierarchy resolver | Parse/format errors can still occur before or during verification |
| Type validity of bytecode, stack, and local variables | Yes, this is the focus of verification | Behavioral testing is still required |
| Finding every class on the runtime classpath | Not guaranteed | Check classpath/module path and deployment environment |
| Ensuring referenced fields/methods exist and are accessible at link time | Not guaranteed | JVM resolution, linkage tests, and binary compatibility checks |
| Ensuring static initializers or methods execute successfully | No | Integration tests / runtime tests |
| Ensuring business logic is correct and free of vulnerabilities | No | Tests, reviews, and appropriate security checks |

For example, the constant pool may contain a method reference with a syntactically valid name and descriptor, yet that method no longer exists in the deployed version of a library. Verification does not imply every symbolic reference has been resolved successfully. The JVM may detect linkage errors only when the class or method is actually used.

Therefore, pair `ClassFile.verify` with dependency checks, binary compatibility checks, and application execution tests. An empty error list simply means the verifier found no errors in the class file under the provided verification context.

## 8. Notes on Class Hierarchy and Class File Versions

`ClassFile.latestMajorVersion()` returns the newest major version supported by the current runtime. On JDK 27, a Java 27 class file has major version `71`, corresponding to `ClassFile.JAVA_27_VERSION`.

```java
import java.lang.classfile.ClassFile;

System.out.println("Runtime supports class major version up to: "
        + ClassFile.latestMajorVersion());
System.out.println("Java 27 class major version: "
        + ClassFile.JAVA_27_VERSION); // 71
```

Do not hard-code `71` as a universal limit for every machine running your tool. If the tool runs on multiple JDKs, use `latestMajorVersion()` to see what that runtime supports. A class file newer than the runtime may fail to parse/verify and lead to `IllegalArgumentException`.

In addition, the default resolver may fail to locate the hierarchy of classes present only in an application loader. In that case, an error or failure caused by missing hierarchy information does not necessarily prove the bytecode itself is wrong; configure a resolver suited to your application's class loader or artifact repository and re-verify.

## 9. Class File Verification Workflow in Projects

1. **Choose the input:** use `verify(Path)` for files on disk, `verify(byte[])` for bytes in memory, or `verify(ClassModel)` when a model is already available.
2. **Choose the right runtime:** run the verifier on a JDK that supports the target class file version; check `latestMajorVersion()` when handling artifacts from multiple JDKs.
3. **Configure the hierarchy resolver:** use the default resolver when the system class loader has all classes; use `ofResourceParsing` or a custom resolver for applications with custom class loaders or instrumentation.
4. **Handle the three outcomes separately:** `VerifyError` list, `IOException`, and `IllegalArgumentException` should be reported differently.
5. **Place verification after transforms:** verify the final bytes before writing, packaging, or releasing.
6. **Combine with runtime checks:** run linkage tests, integration tests, and compatibility tests to catch resolution or behavioral issues that verification alone cannot conclude.

## 10. Version Status and References

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | JEP 457 | Class-File API first preview |
| Java 23 | JEP 466 | Second preview |
| Java 24 | JEP 484 | Official API; `ClassFile.verify` requires no preview flag |
| Java 25–27 | Java SE API | Stable API; examples in this lesson cross-reference JDK 27 |

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — introduced the API in JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — continued preview in JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — finalized the API in JDK 24.
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — the three `verify` overloads, return values, and exceptions.
- [ClassFile package — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — consistency checks, lazy parsing, and the purpose of `ClassFile.verify`.
- [ClassHierarchyResolver — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassHierarchyResolver.html) — default resolver, resource parsing, and custom resolvers.
- [ClassFile.ClassHierarchyResolverOption — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ClassHierarchyResolverOption.html) — configuring a resolver for verification and stack map generation.
- [JVM Specification, Chapter 4: The `class` File Format](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-4.html) — class file structure, static/structural constraints, and verification.

`ClassFile.verify` is a useful check step after compilation or bytecode transformation because it gives your program structured verification results instead of waiting for the class to be loaded in the application. Use it as an artifact quality gate, configure a hierarchy resolver appropriate for your environment, and continue testing linkage, dependencies, and runtime behavior.
