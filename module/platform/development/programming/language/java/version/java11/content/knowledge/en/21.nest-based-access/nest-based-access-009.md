# Packaging the nest host and all required classes (Java 11+)

## 1. The problem: works in the IDE yet breaks after building a JAR

In Java, a single source file can contain an outermost class and multiple nested classes. They look like one block of source code, yet when compiled, the JVM normally receives **multiple `.class` files**. Starting in **Java 11**, **nest-based access control** (JEP 181) allows classes belonging to the same **nest** to directly access each other's `private` members. The JVM validates access using **metadata in the class files**, not merely names containing `$`.

If a JAR packager or application shrinker drops a `.class` file, especially the **nest host**, the program may start up yet fail when performing private access. This is a packaging and class-loading bug, not a reason to change `private` to `public`.

This lesson shows how to:

1. Identify the **nest host** and **nest members** at the JVM level.
2. Understand why all required class files must be packaged, even when the host is only a "holder" with no directly invoked business methods.
3. Compile for Java 11, create a **JAR containing complete host and members**, and inspect `NestHost`/`NestMembers` with `javap`.
4. Recognize two broken artifact types: **missing host** and **missing member**.
5. Set up testing when using class loaders, Maven/Gradle, shading, shrinking, or multi-release JARs.

**Special Note:** use only Java 11+ mechanisms that still apply. Do not use private-access tricks, internal APIs, or legacy bytecode-release approaches as primary solutions.

## 2. How does nest-based access in Java 11 work?

A **nest** is a set of classes/interfaces sharing a **nest host**. The JVM allows `private` access between **nestmates** when valid membership is verified.

Example in package `lab.nest`:

~~~text
NestBox                      <-- host
├── NestBox$Reader           <-- member
└── NestBox$Vault            <-- member

Launch                       <-- another entry point, not in the nest above
~~~

After compilation:

| Bytecode file | Key attribute | Meaning |
| --- | --- | --- |
| `NestBox.class` | `NestMembers` | Host lists `NestBox$Reader` and `NestBox$Vault` |
| `NestBox$Reader.class` | `NestHost` | Reader declares `NestBox` as host |
| `NestBox$Vault.class` | `NestHost` | Vault declares the same host |
| `Launch.class` | Does not automatically become a member just by sharing a package | Runs the app and calls Reader's public API |

This is a **class file version 55.0** (Java 11) mechanism, defined in JVMS §4.7.28 (NestHost), §4.7.29 (NestMembers), and §5.4.4 (Access Control). A typical host has `NestMembers`; each member has `NestHost` pointing to the host. **Both sides must be consistent** and belong to the appropriate same run-time package.

### Similar names are not enough

You cannot infer nestmates merely because two filenames share the prefix `NestBox$`. The JVM also checks:

- The member's bytecode records the right host.
- The host authorizes that member in `NestMembers`.
- The class and host belong to the **same run-time package** per the JVM.
- The class loader can resolve the exact class identity and class files do not conflict.
- Class loading/linking and the actual method/field access succeed.

Also do not confuse `InnerClasses` with `NestHost`/`NestMembers`: the `InnerClasses` attribute provides information about nested classes, yet **does not replace** metadata for nest-based private access.

### Not a "nest object" in Java source

This is a **JVM rule**, not a Java `Nest` class you instantiate yourself. When you write nested Java classes with normal syntax and compile for Java 11, `javac` generates the corresponding metadata. For ordinary applications, you **do not need to manually write `NestMembers` into bytecode**.

## 3. Why can a host be required even if never called directly?

A special case noted in the **Oracle JDK 11 Release Notes**: a **top-level class or interface** serves solely as a holder containing nested classes, so a packaging tool might think `Outer.class` is "unused" and strip it from the library.

However, two nested classes may access each other's `private` members. When linking those operations, the JVM needs to **read the host** to verify membership. If the host is gone, the JVM cannot confirm access rights from the remaining class files. **A nest host cannot be omitted merely because it has no public business methods invoked directly.**

~~~text
Before packaging:                        Wrongly filtered JAR:
  NestBox.class                            (missing NestBox.class)
  NestBox$Reader.class                     NestBox$Reader.class
  NestBox$Vault.class                      NestBox$Vault.class
  Launch.class                             Launch.class

  Valid NestHost/NestMembers               Reader -> private Vault.prefix()
  JVM verifies private access              JVM must look up NestBox to check nest
                                         -> runtime linkage/access error
~~~

In Java 11+, **the right conclusion is not "every name with `$` is automatically a nestmate,"** but rather **"every class needed for linking and nestmate checking must be supplied properly at runtime."**

### What is the scope of "all required classes"?

The set of classes to package includes:

- The **host** with its corresponding `NestMembers`.
- **Members actually used**, including those invoked by uncommon paths, reflection, or frameworks.
- **Dependencies** that bytecode may load/reference, not just classes inside the nest.
- **Consistent metadata** from the same matching build, not taking the host from one version and a member from another.
- **Matching package paths and class loaders** aligned with how the runtime loads classes.

When using `Class.getNestMembers()`, Java must load/check the listed members per its contract; a missing class can cause `getNestMembers()` to throw `LinkageError` even if business logic has not yet called that member. Therefore, the lowest-risk approach for ordinary libraries/applications is to **package the entire class-file output of the module**, rather than hand-picking a few classes that appear needed at startup.

## 4. Complete Java 11 example: two nestmates reading private method and field

The example has **two source files** and **four class files** after compilation:

~~~text
src/
└── lab/
    └── nest/
        ├── NestBox.java
        └── Launch.java
~~~

### File `src/lab/nest/NestBox.java`

~~~java
package lab.nest;

public class NestBox {
    public static final class Vault {
        private static String prefix() {
            return "CODE";
        }
        private static int secret = 73;
    }
    public static final class Reader {
        public static String read() {
            return Vault.prefix() + "-" + Vault.secret;
        }
    }
}
~~~

`NestBox` is the **host**. `Vault` and `Reader` are two nested classes in the same nest. `Vault.prefix()` and `Vault.secret` are both `private`, yet `Reader.read()` can access them directly thanks to nest-based access.

**Why is `secret` not `final`?** A `private static final int` assigned a compile-time constant may be inlined by the compiler. Using `private static int` ensures the bytecode executes `getstatic` to clearly show **accessing a private field via a nestmate**.

### File `src/lab/nest/Launch.java`

~~~java
package lab.nest;

import java.util.Arrays;
import java.util.stream.Collectors;

public class Launch {
    public static void main(String[] args) {
        System.out.println("value=" + NestBox.Reader.read());
        System.out.println("host=" + NestBox.Reader.class.getNestHost().getName());
        System.out.println("mates=" + NestBox.Vault.class.isNestmateOf(NestBox.Reader.class));
        String members = Arrays.stream(NestBox.class.getNestMembers())
                .map(Class::getSimpleName)
                .sorted()
                .collect(Collectors.joining(","));
        System.out.println("members=" + members);
    }
}
~~~

`Launch` uses the public `java.lang.Class` APIs added in Java 11:

- `getNestHost()`: identifies the nest host at runtime.
- `isNestmateOf(other)`: determines whether two classes belong to the same nest.
- `getNestMembers()`: lists the host and members.

We sort names using `sorted()` because the JDK **does not guarantee the order of members after the host** in the returned array; that keeps test stdout stable.

**The two files above form a runnable program**, with no external library dependencies. Directory/package names and filenames are mandatory because they determine binary names.

## 5. Compiling properly for the Java 11 target

In a Bash/Linux/macOS terminal, in the directory containing `src`:

~~~bash
mkdir -p out
javac --release 11 -d out \
  src/lab/nest/NestBox.java \
  src/lab/nest/Launch.java
~~~

In PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 11 -d out src/lab/nest/NestBox.java src/lab/nest/Launch.java
~~~

`--release 11` makes `javac` use Java 11-compatible APIs, syntax, and bytecode. `-d out` places compiled output into the output directory by package. The class files must be:

~~~text
out/
└── lab/
    └── nest/
        ├── Launch.class
        ├── NestBox.class
        ├── NestBox$Reader.class
        └── NestBox$Vault.class
~~~

Important: **a single `NestBox.java` can produce three class files**, not just `NestBox.class`. Build-script authors must not assume "one source file = one `.class` file" and drop the nested files.

### Test the output classes directly

~~~bash
java -cp out lab.nest.Launch
~~~

If the command above runs yet `java -jar ...` fails, inspect the **JAR packaging step, classpath, or class loader** before modifying business code.

### Clean builds matter

`javac -d out` does not necessarily delete stale class files left over from earlier compiles. If you refactor nested classes or move packages, **clean the output directory in the build pipeline** before creating the artifact; use the corresponding clean command of your build system. Do not mix host/members from different source versions.

## 6. Creating an executable JAR containing all classes

Use JDK `jar`:

~~~bash
jar --create --file nest-app.jar --main-class lab.nest.Launch -C out .
java -jar nest-app.jar
~~~

`--main-class` sets the entry point in the JAR manifest. `-C out .` instructs it to include the **entire contents of `out`** in the archive, preserving package paths. This avoids accidentally keeping only `Launch.class` and nested classes while forgetting the host.

**Exact verified stdout** on JDK 24 after compiling with `javac --release 11`:

~~~text
value=CODE-73
host=lab.nest.NestBox
mates=true
members=NestBox,Reader,Vault
~~~

Explanation:

1. `value=CODE-73` indicates `Reader` directly called `Vault.prefix()` and read `Vault.secret` (both private) successfully.
2. `host=lab.nest.NestBox` confirms `Reader.getNestHost()` identifies the right host.
3. `mates=true` indicates `Vault` and `Reader` share the same JVM-recognized host.
4. `members=NestBox,Reader,Vault` are the names of the host and two members, sorted to avoid depending on runtime return order.

### Inspecting JAR contents after building

~~~bash
jar --list --file nest-app.jar
~~~

The relevant entries observed in testing:

~~~text
META-INF/
META-INF/MANIFEST.MF
lab/
lab/nest/
lab/nest/Launch.class
lab/nest/NestBox$Reader.class
lab/nest/NestBox$Vault.class
lab/nest/NestBox.class
~~~

**Do not rely on entry order** in another JAR. When writing CI assertions, check that the four `.class` files exist rather than comparing the full listing as a rigid string.

Merely seeing `NestBox.class` in `jar --list` is also **not enough**; if that class file was accidentally taken from a different version, metadata can still conflict with the released members.

## 7. Inspecting real nest metadata with `javap -v`

`javap` reads bytecode. Run:

~~~bash
javap -v -classpath nest-app.jar lab.nest.NestBox
javap -v -classpath nest-app.jar 'lab.nest.NestBox$Reader'
javap -v -classpath nest-app.jar 'lab.nest.NestBox$Vault'
~~~

In the very long output, the notable parts (abbreviated) are:

~~~text
NestBox.class:
    major version: 55
    NestMembers:
      lab/nest/NestBox$Reader
      lab/nest/NestBox$Vault

NestBox$Reader.class:
    major version: 55
    NestHost: class lab/nest/NestBox

NestBox$Vault.class:
    major version: 55
    NestHost: class lab/nest/NestBox
~~~

`NestHost` resides on the member and points toward the host; `NestMembers` on the host confirms which classes are treated as members. **The JVM verifies that relationship; filenames do not decide permissions on their own.**

Single quotes around names with `$` are important in Bash/PowerShell so the shell does not treat `$Reader` as a variable name. If using Windows `cmd.exe`, use quoting appropriate for that shell.

### Bytecode for private access

~~~bash
javap -c -p -classpath nest-app.jar 'lab.nest.NestBox$Reader'
~~~

In `read()`'s bytecode, testing shows these instructions (abbreviated excerpt):

~~~text
invokestatic ... // Method lab/nest/NestBox$Vault.prefix:()Ljava/lang/String;
getstatic    ... // Field lab/nest/NestBox$Vault.secret:I
~~~

Those are direct operations on a **private method and field belonging to another class**. The Java 11 compiler did not need to generate a private-access bridge the way older compiler targets did. That is precisely why **the nest relationship must remain intact when running the JAR**.

## 8. Counterexample: JAR missing the nest host

Create a test artifact intentionally containing `Launch.class`, `NestBox$Reader.class`, and `NestBox$Vault.class`, yet **missing** `NestBox.class`:

~~~bash
jar --create --file missing-host.jar --main-class lab.nest.Launch \
  -C out lab/nest/Launch.class \
  -C out 'lab/nest/NestBox$Reader.class' \
  -C out 'lab/nest/NestBox$Vault.class'

java -jar missing-host.jar
~~~

**This is a counterexample—never ship such an artifact.** `Reader` and `Vault` can be loaded, yet when `Reader.read()` needs to access `Vault.prefix()` (private), the JVM must resolve the nest host. Since `NestBox.class` is absent, that check fails.

**Verified result on JDK 24:** `java` exits with a non-zero error code. The main exception is `IllegalAccessError` when `Reader` accesses `Vault`'s private method; the message also indicates **`NoClassDefFoundError: lab/nest/NestBox`** during host resolution.

The message below is abbreviated for readability, **not verbatim stderr**:

~~~text
java.lang.IllegalAccessError: class lab.nest.NestBox$Reader
  tried to access private method lab.nest.NestBox$Vault.prefix()
...
Nest host resolution failed:
  java.lang.NoClassDefFoundError: lab/nest/NestBox
~~~

Do not hardcode a single exception type across all JDKs/code paths: class-loading, nestmate-validation, or private-access errors can manifest differently. **The root cause to fix here is the missing host class file**, not the `private` syntax in Java source.

## 9. Counterexample: JAR has host yet is missing a member

Create another artifact: containing `NestBox.class` and `NestBox$Reader.class`, yet missing `NestBox$Vault.class`:

~~~bash
jar --create --file missing-vault.jar --main-class lab.nest.Launch \
  -C out lab/nest/Launch.class \
  -C out lab/nest/NestBox.class \
  -C out 'lab/nest/NestBox$Reader.class'

java -jar missing-vault.jar
~~~

**During verification**, `Reader.read()` could not load `Vault`, resulting in the error:

~~~text
java.lang.NoClassDefFoundError: lab/nest/NestBox$Vault
Caused by: java.lang.ClassNotFoundException: lab/nest/NestBox$Vault
~~~

These lines are the meaningful part of stderr, not the full output. To reproduce, create the two source files from section 4 and compile before building the counterexamples. **Do not pick a broken JAR as a release output.**

### Why can errors surface late?

Class loading/resolution can occur when a code path is exercised. If the program has not yet called a method needing `Vault`, `main` progressing through a few steps does not prove the entire JAR is valid. However, `Class.getNestMembers()` is designed to retrieve/verify the members recorded by the host and can throw **`LinkageError`** when a member is missing or invalid.

Therefore, artifact tests should include **both executing real private operations and checking `getNestMembers()`**. Do not treat a `java -version` command or a startup banner succeeding as sufficient package verification.

## 10. Class loader, package, and module identity

To the JVM, a run-time package is not determined solely by the package name in source code. It also depends on the **defining class loader**. If two classes share the name `lab.nest` yet are defined by two different loaders, they may not belong to the same run-time package for nestmate access checks.

~~~text
AppClassLoader:
  lab.nest.NestBox
  lab.nest.NestBox$Vault

PluginClassLoader:
  lab.nest.NestBox$Reader
~~~

This is a **risk-scenario diagram**, not a recommended configuration. In a plugin system or custom class loader, the host may be missing from the loader defining the member, or matching class names with different identities may be loaded accidentally. In that case `getNestHost()`/`isNestmateOf()` and private operations may behave unexpectedly, or even lead to access/linkage errors.

### Runtime package and module boundaries

- Keep host/members under exact **binary names**, belonging to the same runtime package when the JVM performs nest checks.
- With JPMS, module location/readability/exports/opens also govern cross-module access. Nest-based access is **not** a shortcut for any caller to cross module boundaries.
- Do not duplicate the same class name across multiple JARs on the classpath and rely accidentally on resolution order.
- Do not mix `NestBox.class` from build A with `NestBox$Reader.class` from build B.
- Do not change `private` to `public` to mask class-loader bugs. Diagnose identity and how bytecode files are distributed.

When debugging, you can inspect:

~~~java
Class<?> reader = NestBox.Reader.class;
Class<?> vault = NestBox.Vault.class;

boolean sameNest = reader.isNestmateOf(vault);
Class<?> host = reader.getNestHost();
ClassLoader readerLoader = reader.getClassLoader();
ClassLoader hostLoader = host.getClassLoader();
~~~

**Illustrative code in a package containing `NestBox`**, not a standalone program. Distinct `Class<?>` objects do not become the same type merely because `getName()` matches. `ClassLoader` of a class loaded by the bootstrap loader can be `null`, which by itself is not an error.

## 11. Build tools, shading, and shrinkers

### Maven / Gradle

Standard JAR plugins pick up all `.class` files from the output directory. However, custom exclude/filter/assembly rules can drop classes. When building for Java 11:

1. Clean build output to avoid stale bytecode.
2. Compile with `--release 11` (or valid source/target per requirement).
3. Verify the output directory **contains both host and nested member files**.
4. Inspect the **final JAR**, not just IDE output.
5. Actually run the exact artifact that will be deployed.

**Do not write an exclude pattern like "exclude all `*$*.class`":** the `$` character commonly appears in names of nested, local, or anonymous classes. Do not look only for public Java classes at the package root and conclude the JAR is complete.

### Fat JARs, shadowing, relocation, and obfuscation

Shading tools may change package or binary names. Renaming a **ZIP file entry** without synchronously updating the **constant pool, `NestHost`, and `NestMembers`** is incorrect.

For example, changing:

~~~text
lab/nest/NestBox$Reader.class
       to
relocated/nest/NestBox$Reader.class
~~~

while leaving `NestHost: lab/nest/NestBox` in the new bytecode causes the nest relationship not to match the relocated class.

**Proper approach:** use a transformer/shrinker that supports Java 11 nest metadata, configure consistent keep rules and relocations, and then inspect the **post-transformation** artifact with `javap -v` and a private-access smoke test. If a build tool strips the host because it sees no direct reference, adjust keep rules to account for metadata and reflective loading paths.

### Thin JARs and external dependencies

Not **every** dependency of a program must be bundled into a single JAR. A thin JAR can run with a complete classpath/module path. However, for **members within a nest**, avoid splitting host/members across independent loaders, avoid missing artifacts, and keep class-file metadata/versions aligned. When `java -jar` is used, do not assume every dependency sitting somewhere in a directory is automatically on the classpath; configure the manifest/module/runtime launcher properly.

### Multi-release JARs

A multi-release JAR can hold class variants for different JDKs. For class files belonging to a nest, preserve the host and members **within each selected runtime view** and do not pair a class file from one version with metadata from another version. Test on Java 11 and the designated deployment JDKs.

## 12. CI testing: do not stop at "the JAR file exists"

| Check | Tool | Pass criterion |
| --- | --- | --- |
| Compiler target | `javac --release 11` | No APIs/class files newer than Java 11 used |
| Class-file version | `javap -v` | `major version: 55` for Java 11 output |
| Host present | `jar --list --file ...` | Contains `NestBox.class` |
| Members present | `jar --list --file ...` | Contains `NestBox$Reader.class` and `NestBox$Vault.class` |
| Nest metadata | `javap -v` | Host has `NestMembers`; members have right `NestHost` |
| Runtime membership | `getNestHost()`, `isNestmateOf()` | Right host, `mates` is true |
| Reflective membership | `getNestMembers()` | Loads/verifies list with no linkage error |
| Real private access | `java -jar nest-app.jar` | `value=CODE-73`, exit code 0 |
| Negative test missing host | `java -jar missing-host.jar` | Detects access/linkage failure |
| Negative test missing member | `java -jar missing-vault.jar` | Detects missing class |
| Post-shading/shrinking build | Repeat tests on final JAR | Metadata and class inventory remain consistent |
| Real runtime class loader | Integration test with launcher/plugin framework | No loader and runtime-package mismatch |

**`jdeps` is useful** for analyzing class/module dependencies, yet it does not on its own prove nestmate relationships or all reflective class-loading paths. Combine **static file/attribute checks + runtime tests**.

When automation checks source/class files, use the exact path of the newly built artifact; do not accidentally check a stale `nest-app.jar`. In CI, you can take the sha256 of the final artifact and use that exact file for testing and deployment.

## 13. Distinguishing common errors

| Symptom | Possible cause | Inspection and fix |
| --- | --- | --- |
| `NoClassDefFoundError: NestBox$Vault` | Directly used member is missing | Check JAR entries and classpath |
| `ClassNotFoundException` in `Class.forName` | Loader cannot find requested binary name | Check package path / loader / artifact |
| `IllegalAccessError` when Reader calls private Vault | Nest validation failed, possibly missing host or mismatched metadata | Check host `NestMembers`, member `NestHost`, and runtime loader |
| `NoClassDefFoundError: NestBox` in host-resolution cause | Host was stripped or cannot be loaded | Restore host from matching build |
| `LinkageError` from `getNestMembers()` | A nest member cannot be loaded/verified | Keep all members, check bytecode transformations |
| `isNestmateOf` returns false | Two classes do not share a valid host | Cross-check with `getNestHost` and `javap` |
| `getNestHost()` returns member itself | Host could not be verified, or class is a singleton nest | Check metadata and original source |
| `UnsupportedClassVersionError` | Running JDK is older than class-file target | Deploy an appropriate Java 11+ runtime |
| Runs in IDE yet breaks in JAR | JAR missing host/member, duplicate shaded classes, different launcher | Inspect the post-packaging artifact |
| Error occurs only in plugin environment | Class loader/runtime package differs | Check loaders and module layout |
| Runtime private-access error after obfuscation | Metadata or references rewritten inconsistently | Fix transformer and re-test final artifact |

**Do not fix by changing visibility in source**, adding reflection bypasses, or altering JVM security. Those solutions destroy encapsulation, hide release bugs, and can break further on newer runtimes.

## 14. Release checklist for a library using nest-based access

1. [ ] Clearly identify the **host** and all **members** via compiler output and `javap`.
2. [ ] Package all related class files completely, even if the host only acts as a holder.
3. [ ] Do not exclude files containing `$` or delete the host merely because it is "not called directly."
4. [ ] Use clean builds, avoiding stale class files and mixed versions.
5. [ ] Preserve exact package directories, binary names, and class loaders.
6. [ ] Verify `NestMembers` and `NestHost` still match after packaging/obfuscation.
7. [ ] Use `--release 11` when the module requires Java 11; verify major version 55.
8. [ ] Do not rely accidentally on classpath ordering or duplicate classes.
9. [ ] If using shading, the transformer must support nest metadata.
10. [ ] If using class loaders or modules, test in an equivalent deployment environment.
11. [ ] Inspect the JAR with `jar --list` and `javap -v`.
12. [ ] Run `java -jar`/actual entry point on the final artifact; check exit code.
13. [ ] Exercise `getNestHost()`, `getNestMembers()`, `isNestmateOf()`, and real private access in QA.
14. [ ] Have negative tests for missing host/member to ensure the pipeline catches defects before release.
15. [ ] Do not change `private` to `public` or use legacy tricks to mask packaging bugs.

**Conclusion:** Java 11 nest-based access allows classes in the same nest to directly access `private` members, yet this mechanism depends on **exact class files, metadata, and runtime identity**. **The nest host must ship alongside the required members**, even when the host has no business methods invoked directly. Inspect the **actual JAR**, not just source code or IDE output.

## Official documentation that still applies

- [OpenJDK JEP 181 — Nest-Based Access Control](https://openjdk.org/jeps/181): Java 11's nestmate mechanism.
- [Oracle JDK 11 Release Notes — JEP 181 and packaging](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html): requirement to keep the top-level host when members access private members.
- [Java SE 11 JVMS §4.7.28 — NestHost](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.28): metadata on members.
- [Java SE 11 JVMS §4.7.29 — NestMembers](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.29): metadata on host.
- [Java SE 11 JVMS §5.4.4 — Access Control](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.4): private nestmate access checks.
- [Oracle Java SE 11 — `Class`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Class.html): `getNestHost()`, `getNestMembers()`, `isNestmateOf()`.
- [Oracle Java SE 25 — `Class`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): API remains supported.
- [Oracle Java SE 25 — jar tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html): `--create`, `--file`, `--list`, `-C`, `--main-class`.
- [Oracle Java SE 25 — javap tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): `-v`, `-p`, `-c`.

This lesson uses only standard **Java 11+ mechanisms that still apply**. Execution results and illustrative errors were verified with Java 11 class files on JDK 24, without assuming exception messages must be identical across all environments.