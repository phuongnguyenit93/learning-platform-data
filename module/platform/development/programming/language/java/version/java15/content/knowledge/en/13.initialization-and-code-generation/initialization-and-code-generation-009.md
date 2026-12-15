# Verifying Code-Generation Library Compatibility with the Target Deployment JDK (Java 15+)

## Objectives

A bytecode-generation or transformation library may **compile cleanly** with an application yet still fail at runtime on the deployment JDK: the generated class has too new a *class-file version*, a bytecode reader cannot parse newer structures, class definition lacks `Lookup` privileges, or reflective access is restricted by modules.

This lesson provides an **end-to-end compatibility verification process** in the context of Java 15 and modern JDKs. After this lesson, you will be able to:

1. Distinguish the **JDK version running the application**, the **bytecode version of generated classes**, and the **version of the bytecode-generation/reading library**.
2. Inspect `major_version`/`minor_version` in a `.class` file and understand `UnsupportedClassVersionError` and *preview* bytecode semantics.
3. Audit code-generation libraries (such as ASM, Byte Buddy, or libraries built on them) and transitively packaged dependencies.
4. Recognize the difference between generating **named classes** with `Lookup.defineClass` and **hidden classes** via `Lookup.defineHiddenClass`, standardized since Java 15.
5. Design smoke tests on the **actual deployment runtime and configuration**, rather than trusting compile success alone.
6. Read error messages to pinpoint whether the VM rejected the version, the bytecode parser is too old, the bytecode is invalid, or module access rules were violated.

**Special Note — current knowledge scope:** This lesson uses only mechanisms and APIs still valid in modern Java. Examples run on **JDK 17+** and compile with `javac --release 17`; they do not rely on internal `sun.*` APIs, removed anonymous-class generation techniques, or claim a fixed library version as “latest” for all time.

## 1. “JDK Compatibility” Involves Multiple Verification Layers

You cannot look at a single “Java version” entry in `pom.xml` or `build.gradle` and conclude compatibility. At least **four components** must be distinguished:

| Component | Question to verify | Example |
| --- | --- | --- |
| JDK used to **compile the application** | Which `javac` runs and which `--release` is applied? | `javac --release 17` |
| **Deployment JDK** actually launching the JVM | Which version runs in containers, services, CI, servers, or user machines? | JDK 17, 21, 25… |
| **Code-generation/transformation library** | Does the library version understand the class-file format of the active JDK and needed runtime APIs? | ASM, Byte Buddy, test plugins, agents |
| **Generated classes** | What are the bytecode major/minor versions; do they use preview features or dependencies absent at the target? | `61.0` (Java 17), `65.0` (Java 21) |

There are **two distinct compatibility directions**:

- **The JVM loading generated classes:** `.class` files must have a version and structure the target JVM understands; required dependencies must be present; JVM verifier, linker, and access checks must accept them.
- **Libraries generating/reading/transforming classes:** the library or engine embedded inside a plugin must recognize the class-file format and structures it reads/writes. A JVM may support Java 25 while an older ASM parser rejects Java 25 bytecode. Upgrading the JDK does not automatically upgrade a library's parser.

Third, how classes are defined (via class loaders, `Lookup.defineClass`, or `Lookup.defineHiddenClass`) also involves packages, modules, and access rights; a valid class-file version alone **is not a sufficient condition**.

## 2. Reading Class-File Versions Instead of Guessing

In the JVM `.class` file format, the leading bytes contain:

```text
Offset   Size         Meaning
0        4 bytes      magic = 0xCAFEBABE
4        2 bytes      minor_version (unsigned)
6        2 bytes      major_version (unsigned)
```

These fields are stored in **big-endian** order. Across recent Java SE releases, *major* increments with each feature release.

| Java SE | Class-file major |
| --- | ---: |
| Java 11 | 55 |
| Java 15 | 59 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |
| Java 26 | 70 |

The table above lists useful milestones for reading logs and checking compatibility; it does not imply you must target all of those versions. For instance, **class file `65.0` requires a JVM that understands at least the Java 21 class-file format**; a Java 17 JVM supports up to major `61` and cannot directly load major `65` classes.

When targeting **JDK 17+**, you can read a file's major version and run an initial check using `major <= Runtime.version().feature() + 44`. This formula is handy for ordinary class files in modern releases, yet **does not replace testing on the real VM**, especially regarding invalid bytecode, preview features, module access, and dependencies.

### 2.1. Minor Version 65535 and Preview Features

For major versions corresponding to Java 12 and later, `minor_version` is `0` for standard format or `65535` for class files using **preview features** of that release. A class file marked as preview is loaded by the VM only if:

- The VM is the **exact Java SE release matching that major version**;
- Preview features are enabled at runtime, e.g., `--enable-preview`;
- All other class-file requirements remain valid.

“Newer JDK runs every older preview” is false: preview class files are not forward-compatible across releases. If you want production deployments free of preview dependencies, emit standard class files and verify minor equals `0`.

### 2.2. Commands to Inspect Class Files

After compiling:

```bash
javac --release 17 -encoding UTF-8 GeneratorCompatibilityDemo.java
javap -verbose GeneratorTemplate
```

In `javap -verbose` output, look for:

```text
  minor version: 0
  major version: 61
```

Do not assume every class **generated by a library at runtime** has major `61` merely because application source used `--release 17`. A library can emit bytecode in memory with its **own class-file target**, independent of the application's `.class` files. You must inspect the **actual bytecode** produced by the library or the outcome of defining classes on the target runtime.

## 3. Cross-Checking Code-Generation Library Versions and Dependencies

Examples of relevant library categories:

- **ASM:** operates directly on class files to read, transform, or emit bytecode.
- **Byte Buddy:** provides a high-level API to create, modify, and instrument classes; it maintains its own *Java version compatibility* documentation.
- **Testing, proxy, or instrumentation frameworks:** may use ASM/Byte Buddy indirectly (even when those library names never appear in application code).
- **Build and compiler plugins:** may bundle their own bytecode engine on the plugin classpath, separate from the application's runtime dependencies.

**Do not treat library version numbers written in an old article as permanent truth.** Instead:

1. Identify **which JDK version is actually deployed**.
2. Read the compatibility matrix and release notes **for the exact library version locked in your dependency lockfile**. Check both the minimum JDK *required to run the library* and the maximum class-file version *the library can parse/emit*.
3. Trace transitive dependencies bringing bytecode engines into the application or plugins. A build plugin bundling an older parser can behave differently from the version you declared directly.
4. Check the specific modes in use: generating subclasses/proxies, reading classes compiled by a newer JDK, transformers/agents, mocking final classes, hidden classes, etc. “Supports Java 21” does not automatically cover every integration mode and configuration.

Example commands to inspect Maven dependencies (require the corresponding plugin, run inside an actual project):

```bash
mvn -version
mvn dependency:tree
```

With Gradle, when the project has a Gradle wrapper:

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
```

The commands above only provide **dependency/toolchain evidence**; they do not run bytecode-generation checks themselves. If a library sits on a **build plugin** classpath or is *shaded/relocated* inside a JAR, the runtime dependency tree alone may miss the actual parser version. Inspect plugin documentation and artifact contents when needed.

**Official up-to-date version references:**

- [ASM — Release/Versions](https://asm.ow2.io/versions.html)
- [Byte Buddy — Java version compatibility](https://github.com/raphw/byte-buddy#java-version-compatibility)

When auditing a project, rely on the **locked release and its accompanying release notes**; do not bump versions blindly without checking API changes or runtime requirements.

## 4. Characteristic Errors When Libraries or Bytecode Are Incompatible

| Symptom | Common root cause | What to check |
| --- | --- | --- |
| `UnsupportedClassVersionError` when the JVM loads/defines a class | Class-file major/minor is unsupported by the runtime | Check actual bytecode, running JDK, and preview flags |
| Parser reports “unsupported class file major version” from a library | The bytecode-reading library does not yet support that version | Compatibility matrix of the actual ASM/Byte Buddy/plugin version |
| `ClassFormatError` | Invalid class-file structure | Header fields, constant pool, attributes, generator output |
| `VerifyError` | Bytecode or stack map frames fail the verifier | How the generator computes frames, operand stack, control flow |
| `NoClassDefFoundError` or linkage error | Generated class's dependency is missing at runtime or linkage failed | Classpath/module path, package, loader, dependencies |
| `IllegalAccessError` | Generated bytecode attempts to access an inaccessible member/class | `public/private`, nestmates, module exports, loader identity |
| `InaccessibleObjectException` during deep reflection | Package is not `opens` to the caller | Module descriptor, suitable `Lookup`, API design |
| `IllegalAccessException` during `Lookup.defineHiddenClass` | `Lookup` lacks full privilege access | How lookup was obtained, package/module of class bytes |
| `IllegalArgumentException` during `defineHiddenClass` | E.g., bytecode class is in a different package than lookup class | Package rules and API preconditions |

An error message containing *class version* **is not enough** to know whether the JVM or an external library threw it. Check the exception class, stack trace, and package names in the failing stack.

Never fix `VerifyError` by mechanically lowering the class-file major version; the verifier also checks bytecode structures and stack map frames. Editing two header bytes to “downgrade the version” **does not magically turn code using newer JDK features into older-JDK-compatible bytecode**.

## 5. Java 15: Hidden Classes Replace Outdated Runtime Techniques

Java 15 standardized the API:

```java
MethodHandles.lookup().defineHiddenClass(bytecode, true)
```

via **JEP 371 — Hidden Classes**. This is the proper mechanism when a runtime needs to create helper classes **without requiring nominal lookup by binary name**, such as in certain code-generation models.

Points to verify:

- `Lookup.defineHiddenClass(...)` requires a lookup with proper privileges; the bytecode class must belong to the **same package** as the lookup class, per the API specification.
- A hidden class has a real `Class<?>` and its methods can be invoked with a suitable `MethodHandle`, yet it cannot be looked up by name via `Class.forName(hidden.getName())` like an ordinary class.
- `Class.isHidden()` checks this property of the generated class.
- `ClassOption.NESTMATE` (if used) can alter nest relationships, yet does not remove module access rules or turn an unprivileged `Lookup` into a full-privilege one.
- A class file with a valid major version can still fail definition due to lookup access errors, malformed structure, or invalid bytecode.

Distinguish this from `Lookup.defineClass(byte[])`, which defines a **named class**, appropriate when a project needs to load classes by binary name. Do not treat the two APIs as interchangeable in terms of class identity or lookup.

**Do not follow old guides relying on `sun.misc.Unsafe.defineAnonymousClass`:** that internal API was removed in JDK 17. For code generation on modern Java, use appropriate public APIs or compatible, maintained libraries; never base a solution on “internal JVM access”.

## 6. Self-Check Program: Class Header and Hidden Class Definition Capability

The program below is a **smoke test requiring neither ASM nor Byte Buddy**. It checks the same principles you should apply to bytes produced by a real library:

1. Read a compiled class file and inspect magic/minor/major.
2. Perform an initial check that the class file matches the runtime version.
3. Define a hidden class via the standard Java 15 API and invoke its static method.
4. **Modify the header on an in-memory copy** to create a *negative test case* with a major version newer than the runtime; verify the JVM rejects it with `UnsupportedClassVersionError`.

**Important:** The last step is a test **simulating an unsupported class-file version**, not a way to generate, upgrade, or downgrade bytecode in an application. A real test for an external library must consume **bytecode emitted by that library itself**.

### 6.1. Complete Source File

Create `GeneratorCompatibilityDemo.java` in a dedicated directory:

```java
import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class GeneratorCompatibilityDemo {
    private static byte[] templateBytes() throws IOException {
        try (InputStream in = GeneratorTemplate.class
                .getResourceAsStream("GeneratorTemplate.class")) {
            if (in == null) {
                throw new IOException("GeneratorTemplate.class not found");
            }
            return in.readAllBytes();
        }
    }

    private static int u2(byte[] data, int index) {
        return ((data[index] & 0xff) << 8) | (data[index + 1] & 0xff);
    }

    private static int u4(byte[] data, int index) {
        return (u2(data, index) << 16) | u2(data, index + 2);
    }

    private static void check(String name, boolean success) {
        if (!success) {
            throw new AssertionError(name + " failed");
        }
        System.out.println(name + "=PASS");
    }

    public static void main(String[] args) throws Throwable {
        byte[] original = templateBytes();
        int minor = u2(original, 4);
        int major = u2(original, 6);
        int runtimeMajor = Runtime.version().feature() + 44;

        check("magic", u4(original, 0) == 0xCAFEBABE);
        System.out.println("compiledMajor=" + major);
        System.out.println("compiledMinor=" + minor);
        check("targetSupported", major <= runtimeMajor && minor == 0);

        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(original, true);
        Class<?> generated = hiddenLookup.lookupClass();
        check("hiddenDefined", generated.isHidden());

        int answer = (int) hiddenLookup.findStatic(
                generated, "answer", MethodType.methodType(int.class))
                .invokeExact();
        check("generatedMethod", answer == 42);

        byte[] tooNew = original.clone();
        int unsupportedMajor = runtimeMajor + 1;
        tooNew[6] = (byte) (unsupportedMajor >>> 8);
        tooNew[7] = (byte) unsupportedMajor;
        check("futureHeader", u2(tooNew, 6) > runtimeMajor);

        boolean rejected = false;
        try {
            MethodHandles.lookup().defineHiddenClass(tooNew, false);
        } catch (UnsupportedClassVersionError expected) {
            rejected = true;
        }
        check("futureRejected", rejected);
    }
}

class GeneratorTemplate {
    public static int answer() {
        return 42;
    }
}
```

The code consists of one public class with `main` and a package-private `GeneratorTemplate` class in the **unnamed package** to keep the example compact and satisfy the same-package requirement of `Lookup.defineHiddenClass`. In real projects, place helper classes and class-defining code in the **appropriate package/module**; merely copying bytecode of a class from a different package than the lookup will fail.

### 6.2. Compile and Run

From the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 GeneratorCompatibilityDemo.java
java GeneratorCompatibilityDemo
```

`--release 17` pins the bytecode of both source classes to **major 61** and restricts APIs to Java 17 compatibility. Running requires JDK/JRE **17 or newer**. Even when run on a newer JDK, the source classes still compile to `61.0` thanks to `--release 17`.

**Exact stdout:**

```text
magic=PASS
compiledMajor=61
compiledMinor=0
targetSupported=PASS
hiddenDefined=PASS
generatedMethod=PASS
futureHeader=PASS
futureRejected=PASS
```

The check can be re-run on any JDK version 17 or higher. On that JDK, `runtimeMajor` is computed from `Runtime.version().feature()`. It synthesizes a header higher than the runtime limit to verify the *negative path* without hardcoding a version rejected by only certain JDKs.

**Explaining the output:**

- `magic=PASS` confirms the first four bytes are `0xCAFEBABE`.
- `compiledMajor=61` and `compiledMinor=0` indicate the class was compiled for Java 17 without preview markers.
- `targetSupported=PASS` is a preliminary version filter, **not proof of valid bytecode**. The subsequent `defineHiddenClass` call checks whether the JVM can actually define the class.
- `hiddenDefined=PASS` proves the public API created a hidden class; `generatedMethod=PASS` confirms invoking the method succeeded.
- `futureHeader=PASS` confirms the copied header exceeds the runtime's major limit. `futureRejected=PASS` verifies the expected `UnsupportedClassVersionError`.

Never ship “header-byte patching” code to production. This is strictly a scoped mini-test verifying runtime rejection of unsupported input.

## 7. Testing Real Libraries Instead of Simulated Bytecode

When applying this to Byte Buddy, ASM, or a real code-generation framework, replace `original` in the example with **actual bytes output by your generator**. Each library exposes its own API for obtaining class bytes; consult the API and documentation of the exact version you are using to retrieve them.

### 7.1. Checks Before Defining Classes

In a **dedicated test**, perform:

1. Run your code-generation logic with production-representative parameters.
2. Capture the exact generated class byte array.
3. Verify `CA FE BA BE`, major/minor versions, and expected `target JDK`.
4. If using a bytecode reading/transformation library, feed target class bytecode to the parser of your **locked library version**.
5. Define/load the class on the target JVM using a valid class loader or `Lookup`.
6. Invoke a concrete method and assert behavior; for transformers, inspect the real transformed class.

Note: passing class bytes to `Lookup.defineHiddenClass` is only suitable when you **actually want a hidden class**. If your library intentionally creates named classes for other code to reference by binary name, test using the library's **real class-definition mechanism** rather than forcing hidden classes just to pass a smoke test.

### 7.2. Testing Dependencies and Bytecode Across Environments

Testing on a developer machine with a newer JDK **does not substitute** for testing on the production JVM. To verify actual versions:

```bash
java -version
javac -version
```

In Maven/Gradle, check the actual toolchains and Java launchers configured in CI and deployment artifacts/containers, not just shell environment variables. When using Docker, note that the **build-stage** image may have a different JDK than the **runtime-stage** image.

`javac --release 17` succeeding ensures compatibility for **source code compiled by javac** and Java 17 public APIs; it does not constrain classes emitted dynamically at runtime by generators or plugins. If you depend on a newer library whose runtime API requires Java 21, compiling your application with a lower class-file major version will not let JDK 17 run that library.

## 8. Aspects Beyond Major Version Often Overlooked

### 8.1. Stack Map Frames and the Verifier

For modern class files, the verifier requires valid operand stacks, local variables, control flow, and stack map frames per the applicable format. A buggy bytecode generator can emit a class with a **valid major version** that still triggers `VerifyError`. Test conditional branches, try/catch blocks, constructors, generic bridge methods, interface methods, and complex instrumented methods actually used by your application.

### 8.2. Modules and Reflective Access

Since Java 9, JPMS controls `exports` and `opens`. A framework manipulating private fields/methods may need the target module to open its package to the framework. In modern Java, **strong encapsulation** causes reflective calls into JDK internals to fail.

If you see `InaccessibleObjectException`, do not conclude the bytecode is too new. Inspect the module and package being accessed. `--add-opens` can serve as a diagnostic tool or scoped compatibility workaround, yet should not be the long-term solution when a project can use public APIs and clean module boundaries.

### 8.3. Class Loaders, Nests, and Packages

A dynamically generated class may run on the classpath yet fail to interact with package-private members in a different class-loader setup. In Java, a **runtime package** depends on both package name and class loader; matching package names alone is not enough.

When generating hidden classes with `ClassOption.NESTMATE`, verify the exact nest host and lookup privileges; it does not open modules or grant private access across all classes in a module. In particular, when using `privateLookupIn` across module boundaries, the resulting lookup has restricted modes and does not automatically carry sufficient privileges to call `defineHiddenClass`.

### 8.4. Preview Bytecode and New Class-File Features

If an application uses preview features of a JDK, class files may carry minor `65535`. Even if major does not exceed the runtime, a mismatched VM version or missing preview flag will reject them. A bytecode analysis library must also understand the associated attributes and structures.

Newer Java releases also bring updates to classfile attributes or verification rules. Hence “the library recognizes the major version” **is not enough** to conclude it supports every class-file feature introduced in that release.

## 9. QA Criteria Before Shipping a Code-Generation Library to Production

| Item | Verification method | PASS criterion |
| --- | --- | --- |
| Actual runtime | `java -version` in container/service/CI | Matches the chosen version |
| Compiler / toolchain | `javac -version`, `--release`, Maven/Gradle config | Clear target bytecode |
| Library compatibility | Compatibility matrix and release notes for locked version | Supports the target JDK and class-file target |
| Transitive / shaded dependencies | Dependency tree, build plugin classpath, artifact inspection if needed | No unexpected old parser/engine |
| Generated major/minor | Inspect actual bytecode headers; `javap -verbose` if on disk | Within target VM limits; preview handled explicitly |
| Load / define | Invoke class-definition API in real environment | No version, format, verification, or linkage errors |
| Access / modules | Use proper `Lookup`, package, and module setup | No access errors or improper package opens |
| Behavior | Invoke generated methods and verify outputs | Correct values and side effects |
| Lowest supported JDK | Run tests on the minimum supported runtime | No overly new APIs or classfiles |
| Upcoming target JDK | CI matrix on newer supported JDKs | No outdated parsers or behavioral regressions |
| Real delivery path | Run artifact as in production (module path, classpath, container) | No differences in dependencies, launcher, or agents |

Never label a library “compatible” merely because both the application and generator compile. A proper test suite must walk through **generate bytes → load/define class → invoke method → assert result** on the real runtime.

### CI Organization Tips

- Pin specific toolchains/Java launchers for tests on each target JDK; do not rely on whatever JDK happens to be default on the build machine.
- Run both a minimal class-generation smoke test and a structurally complex test (branches, exception handlers, interfaces, or constructors).
- Lock dependency versions, including build plugins and instrumentation agents if present.
- When supporting multiple JDKs, run a matrix across the **lowest JDK** and **actual deployment JDKs**; avoid claiming support for newer Java releases merely because the project compiles on an older Java version.
- Log JDK version, library names/versions, classfile major/minor, and failure stack traces. Avoid dumping bytecode containing sensitive data to broadly accessible locations.
- Test the final artifact/container exactly as users run it, especially when build and deploy use separate images.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `--release 17` forces **every generator** to emit major `61` | Generators can configure their own target | Inspect actual bytecode produced by the generator |
| Assuming an older ASM parser supports a new version just because the JVM does | Parser reports unsupported class-file version | Upgrade/verify parser/plugin versions against release notes |
| Seeing `UnsupportedClassVersionError` and patching the two major bytes | Does not remove new features or bytecode constructs | Regenerate the class for a valid target using supported tools |
| Testing bytecode on build machine JDK while deploying an older JDK | Production runtime rejects classes | Test on the exact deployment image/JDK |
| Ignoring `minor=65535` | Preview class files are rejected | Use matching JDK release with `--enable-preview` or disable preview |
| Using legacy `sun.misc.Unsafe.defineAnonymousClass` | Internal API has been removed | Use `Lookup.defineHiddenClass` or supported APIs |
| Ignoring `Lookup` privileges and packages | `IllegalAccessException`/`IllegalArgumentException` | Use a properly privileged lookup in the same runtime package |
| Ignoring module `opens` for deep reflection | `InaccessibleObjectException` | Design public APIs or tightly scoped opens |
| Testing only empty classes without branches/exceptions | Bytecode may have broken stack map frames | Add tests defining and executing representative code paths |
| Asserting exact exception message strings | Messages vary across VMs and libraries | Assert exception type, conditions, and behavior |
| Checking only runtime dependencies | Misses build plugins or shaded bytecode engines | Check both build plugins and final artifacts |
| Thinking a valid bytecode version guarantees full compatibility | Linkage, API, class loader, or module errors can still occur | Run end-to-end smoke tests on the target runtime |

## 11. Self-Check Exercises

**Exercise 1.** An application is compiled with `--release 17`, yet a library generates classes with major `65`. What happens when running on JVM 17?

**Answer:** JVM 17 supports class files up to major `61`; attempting to load/define a major `65` class fails with a version error, typically `UnsupportedClassVersionError`. `--release 17` on application code does not control the runtime generator.

**Exercise 2.** JVM 25 understands major `69` class files. Will a plugin using an older bytecode parser necessarily read major `69` classes?

**Answer:** No. **JVM** support and **bytecode parser** support are two separate layers. Check the plugin/engine version against actual release notes and run a test reading the corresponding classes.

**Exercise 3.** A class file has major `61` and minor `65535`. Is running on JDK 21 with `--enable-preview` enough?

**Answer:** No. That is a preview class file for **Java 17**, which can only be loaded on the Java 17 release with preview enabled; JDK 21 does not load preview classfiles from a different release.

**Exercise 4.** Why should a smoke test invoke a method on the generated class rather than only checking its header?

**Answer:** Valid major/minor headers do not guarantee valid bytecode, verifier acceptance, linkage, class loaders, or access permissions. Invoking a concrete method also verifies actual runtime behavior.

**Exercise 5.** To define a hidden class in another module using a `Lookup` without full privilege access, can you simply change the package name inside the bytecode?

**Answer:** No. `defineHiddenClass` checks lookup privileges, modules, and the package of the class bytes; you must use a valid context/lookup rather than trying to bypass checks by altering header/name bytes.

## Key Takeaways

**Verifying code-generation library compatibility with the deployment JDK takes more than a “green build”.** Pin down the **actual JDK**, the **generator/parser in use**, the output's **class-file major/minor**, and **class definition/access privileges**. Java 15 provides `Lookup.defineHiddenClass` for generating hidden classes; avoid removed internal anonymous-class APIs. Verify **real bytecode on real JDKs**, in production-like configurations, by loading/defining and invoking behavior with clear expectations.

### Official Documentation and Version Verification Sources

- [Java Virtual Machine Specification — Chapter 4: Class File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html)
- [Oracle JDK 17 — MethodHandles.Lookup.defineHiddenClass](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#defineHiddenClass(byte%5B%5D,boolean,java.lang.invoke.MethodHandles.Lookup.ClassOption...))
- [OpenJDK JEP 371 — Hidden Classes (Java 15)](https://openjdk.org/jeps/371)
- [Oracle JDK 17 Release Notes — Removal of Unsafe::defineAnonymousClass](https://www.oracle.com/java/technologies/javase/17-relnote-issues.html)
- [ASM — Official version history](https://asm.ow2.io/versions.html)
- [Byte Buddy — Java version compatibility table](https://github.com/raphw/byte-buddy#java-version-compatibility)