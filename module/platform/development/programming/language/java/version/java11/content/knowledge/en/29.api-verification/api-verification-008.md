# API Verification: Checking Startup, Linkage, and Resource Loading Errors in Java 11+

## 1. Why can a successfully compiled program fail to run?

A Java service can **compile and pass unit tests** yet fail in deployment with messages such as:

- `Could not find or load main class` immediately upon invoking `java`.
- `NoClassDefFoundError` due to a missing class/dependency when runtime needs it.
- `NoSuchMethodError` or `NoSuchFieldError` because the loaded class has a **different binary API** from what the application compiled against.
- `ExceptionInInitializerError` when static state initialization fails.
- `IllegalStateException: missing ...` when code requires a resource that the JAR failed to package.
- `ServiceConfigurationError` because `META-INF/services/...` is missing, malformed, or the provider class is invalid.
- `FindException`/`ResolutionException` when using module path with an invalid module graph.

**These errors do not share a single cause.** From an **API verification** perspective, at least three questions must be separated:

1. **Startup:** Did the launcher locate the entry point and build the runtime environment?
2. **Linkage/binary compatibility:** Can the JVM load, verify, resolve, and invoke the **actual class, method, and field** inside the final artifact?
3. **Resource/service loading:** Do config files, templates, service-provider descriptors, and module resources exist and **get found by the proper loader/module**?

This lesson uses **currently supported Java 11+ mechanisms**. Examples were compiled with `javac --release 11` and tested on OpenJDK 21; they do not rely on endorsed/ext directories, boot-classpath hacks, obsolete class-loading mechanisms, or removed JVM flags.

### A principle to remember

**"Compile PASS" does not equal "Runtime PASS".** The compiler sees only the dependencies/class files provided at compile time. At runtime, classpath/module path, JAR contents, dependency versions, loader identities, resource access permissions, and the environment may differ. Sometimes the JVM only resolves a method when that code path actually executes; thus **an application can print its startup banner and fail later**.

## 2. Visualizing the stages where errors can occur

A view aligned with the Java Virtual Machine Specification (JVMS):

~~~text
Launch command (java / -jar / -m)
       |
       v
Select main class and build classpath/module graph
       |
       +--> Launcher error: main class/JAR/module does not exist
       |
       v
Loading: find class bytes by binary name and defining ClassLoader
       |
       +--> ClassNotFoundException or NoClassDefFoundError depending on context
       |
       v
Linking: verify, prepare, resolve references as needed
       |
       +--> VerifyError, NoSuchMethodError, IllegalAccessError,
       |    IncompatibleClassChangeError, NoSuchFieldError, ...
       |
       v
Initialization: run static initializer / static field initialization
       |
       +--> ExceptionInInitializerError; subsequent uses may hit
       |    NoClassDefFoundError: Could not initialize class ...
       |
       v
main(...) / program / reflection / ServiceLoader
       |
       +--> Missing resources, ServiceConfigurationError,
       |    runtime config errors, or late linkage failures
~~~

**The diagram is illustrative** and does not claim the JVM must eagerly resolve every reference on a fixed schedule. Exactly when a class is loaded, a reference is resolved, or the verifier runs depends on permitted JVM behavior. Therefore, testing **only main startup** is insufficient to guarantee every API path works.

### Distinguishing "class not found" from "class previously failed initialization"

`NoClassDefFoundError` often relates to a class missing at runtime, yet can also appear because **the class was previously marked as failed initialization**. Read both the **message, cause chain, and first error in logs** rather than relying solely on the error name.

## 3. Diagnostic table for startup, linkage, and resource errors

| Symptom | Category | Primary suspect | Verification step |
| --- | --- | --- | --- |
| `Could not find or load main class` | Launcher/startup | Wrong binary name, classpath missing main | `jar --list`, `java -cp ... fully.qualified.Main` |
| `no main manifest attribute` | Executable JAR | JAR missing `Main-Class` | `jar --describe-module` does not replace manifest; inspect `META-INF/MANIFEST.MF` |
| `ClassNotFoundException` | Dynamic class lookup | `Class.forName`/loader could not find name | Check class name, loader, and artifact |
| `NoClassDefFoundError` | Loading/linkage | Missing runtime class or failed initialization | Read cause, `jdeps --missing-deps`, JAR entries |
| `NoSuchMethodError` | Binary API linkage | Compiled against v1, runtime v2 lacks method descriptor | `javap -p -s` on **runtime JAR** |
| `NoSuchFieldError` | Binary API linkage | Runtime class lacks field referenced in bytecode | `javap -p -s`, dependency version |
| `IncompatibleClassChangeError` | Binary incompatibility | E.g. API changed static/instance or class/interface shape | Compare binaries and JVM linkage |
| `AbstractMethodError` | Binary compatibility | Implementation class lacks method being called | Check interface/implementation versions |
| `IllegalAccessError` | Access/linkage | Invalid bytecode/package/nest/module access | `javap` and runtime/module/class loader |
| `UnsupportedClassVersionError` | Classfile version | Bytecode target newer than running JVM | `java -version`, `javap -verbose`, `javac --release` |
| `VerifyError` / `ClassFormatError` | Verify/classfile | Corrupted bytecode or broken transformer | Clean rebuild; inspect obfuscator/shading |
| `ExceptionInInitializerError` | Class initialization | Static initializer threw an exception | Inspect `getCause()` and root error |
| `UnsatisfiedLinkError` | Native linkage | JNI library missing or native symbol mismatch | Check platform, binary architecture, library path |
| `getResourceAsStream(...) == null` | Resource loading | Wrong path, missing file in JAR, module encapsulation | `jar --list`, Class vs ClassLoader semantics |
| `ServiceConfigurationError` | SPI/provider | Invalid `META-INF/services` or provider instantiation failed | Check descriptor/`uses`/`provides` |
| Module resolution error | JPMS startup | Wrong `--module-path`, missing `requires`/module, split package | `--show-module-resolution`, `jar --describe-module` |

**Do not catch all `LinkageError` instances and ignore them to keep a server running.** A `LinkageError` usually means the program is running with incompatible artifacts/APIs. Fix the dependency/deployment rather than "self-healing" by swallowing errors or blindly opening access. Catching `Error` in **intentional tests** to assert symptoms is fine, never as a production recovery strategy.

## 4. Startup: `java -cp`, `java -jar`, and `java -m` are not the same

Three main launch modes in Java 11:

~~~bash
# Main class on classpath
java -cp 'app.jar:lib-v1.jar' demo.app.ApiProbe

# Executable JAR with Main-Class in manifest
java -jar app.jar

# Main class of a named module
java --module-path mods -m demo.resource/demo.resource.Resources
~~~

These commands are **patterns** requiring matching artifacts. On Windows, the classpath separator is typically **`;`** instead of **`:`** on Linux/macOS.

### `java -jar` and the application classpath

Oracle Java 11 launcher docs state clearly: when running `java -jar app.jar`, external classpath settings like `-cp`/`CLASSPATH` **are not used as in main-class mode**. If `app.jar` contains only application classes while dependencies sit in a separate `lib-v1.jar`, running `java -jar app.jar` will miss dependencies.

Valid distribution approaches include:

- Bundling dependencies into an executable/fat JAR using build tools that preserve metadata properly.
- Using `Main-Class` with **manifest `Class-Path`** pointing to adjacent library JARs via valid **relative paths**.
- Launching the main class with an **explicitly** configured classpath.
- Using module path and valid module metadata if the app is a JPMS module.

**There is no `-cp` flag alongside `-jar` that makes `-jar` load arbitrary dependencies you want.** Do not assume JARs in the same directory get loaded without proper launcher/manifest config.

### Launch class name is a binary name

If `ApiProbe.java` declares `package demo.app;`, the launch command must use **`demo.app.ApiProbe`**, not filename `ApiProbe.java` or path `demo/app/ApiProbe.class` in main-class mode. Ensure the entry point has the signature:

~~~java
public static void main(String[] args)
~~~

On JDK 11, this is the standard compatible entry point form. Do not apply launcher changes from much newer JDKs to Java 11 without checking compatibility.

## 5. Building an API v1/v2 scenario to test binary compatibility

A real runnable example uses **two versions of the same API class** and a client app:

~~~text
src-v1/demo/lib/Greeting.java         <-- API version used at compile time
src-v2/demo/lib/Greeting.java         <-- runtime version missing the method
src-app/demo/app/ApiProbe.java        <-- client app
src-app/demo/app/banner.txt           <-- resource to package

build/v1/...    --> lib-v1.jar
build/v2/...    --> lib-v2.jar
build/app/...   --> app.jar
~~~

**Idea:** `app.jar` compiles against v1's `Greeting.greet()`. V2 still supplies `demo.lib.Greeting`, yet **removed `greet()` and replaced it with `salute()`**. The JVM reports no compile error for the v1-built app, yet when runtime uses v2, the bytecode `invokestatic` to `greet()` fails to resolve: **`NoSuchMethodError`**.

### API v1 — `src-v1/demo/lib/Greeting.java`

~~~java
package demo.lib;

public final class Greeting {
    private Greeting() {}

    public static String greet() {
        return "hello-v1";
    }
}
~~~

### API v2 — `src-v2/demo/lib/Greeting.java`

~~~java
package demo.lib;

public final class Greeting {
    private Greeting() {}

    public static String salute() {
        return "hello-v2";
    }
}
~~~

**This is a deliberately binary-breaking change**, not API design advice. Renaming or deleting a method used by existing clients without compatibility support breaks precompiled clients even when the class name remains.

### Application — `src-app/demo/app/ApiProbe.java`

~~~java
package demo.app;

import demo.lib.Greeting;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class ApiProbe {
    private static String read(InputStream stream) throws Exception {
        if (stream == null) {
            throw new IllegalStateException(
                    "missing demo/app/banner.txt");
        }
        try (InputStream in = stream) {
            return new String(
                    in.readAllBytes(), StandardCharsets.UTF_8).trim();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("resourceRelative="
                + read(ApiProbe.class.getResourceAsStream("banner.txt")));
        System.out.println("resourceAbsolute="
                + read(ApiProbe.class.getResourceAsStream(
                        "/demo/app/banner.txt")));
        System.out.println("resourceLoader="
                + read(ApiProbe.class.getClassLoader().getResourceAsStream(
                        "demo/app/banner.txt")));
        System.out.println("api=" + Greeting.greet());
    }
}
~~~

File **`src-app/demo/app/banner.txt`** has exact content:

~~~text
ready
~~~

This program intentionally **reads resources before calling the API**. Thus the same client demonstrates that resource packaging errors and API linkage errors are **two separate categories**: the app missing its resource fails before touching `Greeting.greet()`; the app with its resource running against API v2 fails when calling the method.

`InputStream.readAllBytes()` exists since Java 9 and `StandardCharsets.UTF_8` is standard; the code compiles with `--release 11` and needs no external Java libraries.

## 6. Compiling and packaging JARs accurately

In Bash on Linux/macOS, from the directory holding the three `src-*` folders above:

~~~bash
mkdir -p build/v1 build/v2 build/app

javac --release 11 -d build/v1 \
  src-v1/demo/lib/Greeting.java

javac --release 11 -d build/v2 \
  src-v2/demo/lib/Greeting.java

# App compiles against v1, NOT v2.
javac --release 11 -cp build/v1 -d build/app \
  src-app/demo/app/ApiProbe.java

# javac does NOT automatically copy .txt resources; packaging must copy separately.
cp src-app/demo/app/banner.txt build/app/demo/app/banner.txt

jar --create --file lib-v1.jar -C build/v1 .
jar --create --file lib-v2.jar -C build/v2 .
jar --create --file app.jar --main-class demo.app.ApiProbe \
  -C build/app .
~~~

**Distinguish compile dependencies from runtime dependencies.** `javac -cp build/v1` only exposes v1 APIs to the compiler when building the app. It **does not embed `Greeting.class` into `app.jar`**. The runtime must receive the exact library you intend to distribute.

**Exact stdout verified on OpenJDK 21, compiler target 11:**

~~~bash
java -cp 'app.jar:lib-v1.jar' demo.app.ApiProbe
~~~

~~~text
resourceRelative=ready
resourceAbsolute=ready
resourceLoader=ready
api=hello-v1
~~~

Thus the class, resource, and v1 method all loaded successfully. The program emits no other output unless paths/JARs are misconfigured.

### Checking JAR inventory

~~~bash
jar --list --file app.jar
jar --list --file lib-v1.jar
jar --list --file lib-v2.jar
~~~

Entries that must appear:

~~~text
app.jar:
  demo/app/ApiProbe.class
  demo/app/banner.txt

lib-v1.jar:
  demo/lib/Greeting.class

lib-v2.jar:
  demo/lib/Greeting.class
~~~

**Identical entry names do not prove identical binary APIs.** Both v1 and v2 JARs contain `demo/lib/Greeting.class`, yet the method signatures inside differ. `jar --list` is a **file presence check**, not a substitute for `javap` or runtime smoke tests.

## 7. Reproducing four failure modes that compile-time tests can miss

### Case A — runtime API v2, `NoSuchMethodError`

~~~bash
java -cp 'app.jar:lib-v2.jar' demo.app.ApiProbe
~~~

**Actual key output:**

~~~text
resourceRelative=ready
resourceAbsolute=ready
resourceLoader=ready
Exception in thread "main" java.lang.NoSuchMethodError:
  'java.lang.String demo.lib.Greeting.greet()'
~~~

The message was **wrapped/shortened** for readability. The app read all three resources yet crashed when the JVM resolved the method compiled against v1. **Fix:** the runtime must supply a `Greeting` with the exact **binary descriptor** expected by the client, or the client must be rebuilt and verified against the compatible v2 API; never shuffle the classpath randomly until it happens to work.

### Case B — completely missing library

~~~bash
java -cp app.jar demo.app.ApiProbe
~~~

**Actual meaningful output:**

~~~text
resourceRelative=ready
resourceAbsolute=ready
resourceLoader=ready
java.lang.NoClassDefFoundError: demo/lib/Greeting
Caused by: java.lang.ClassNotFoundException: demo.lib.Greeting
~~~

The app still enters `main()` and reads resources, yet upon calling `Greeting.greet()` the JVM cannot locate the class definition. This is a post-startup **linkage/loading failure**, not "main class does not exist".

Running **`java -jar app.jar`** in this example also lacks the library because the JAR has no manifest `Class-Path` pointing to `lib-v1.jar`. Do not infer that every `java -jar` fails with external libraries: valid manifest `Class-Path` entries or specialized launcher packaging can resolve dependencies.

### Case C — missing resource in JAR

Create a JAR intentionally packaging only the class without `banner.txt`:

~~~bash
jar --create --file app-no-resource.jar \
  --main-class demo.app.ApiProbe \
  -C build/app demo/app/ApiProbe.class

java -cp 'app-no-resource.jar:lib-v1.jar' demo.app.ApiProbe
~~~

**Verified error excerpt:**

~~~text
Exception in thread "main" java.lang.IllegalStateException:
  missing demo/app/banner.txt
~~~

This is a **fail-fast error raised by our own code** when `getResourceAsStream(...)` returns `null`; Java does not automatically throw `IllegalStateException` for every missing resource. Without a `null` check before using the stream, the failure can turn into a `NullPointerException` later and become harder to diagnose.

### Case D — launcher cannot find main class

~~~bash
java -cp lib-v1.jar demo.app.ApiProbe
~~~

**Actual result:**

~~~text
Error: Could not find or load main class demo.app.ApiProbe
Caused by: java.lang.ClassNotFoundException: demo.app.ApiProbe
~~~

`lib-v1.jar` contains `Greeting.class` yet **does not contain `demo/app/ApiProbe.class`**. This is an **entry-point/classpath** error, unlike Case B (where main ran and then failed on a dependency at a call site).

### Result comparison table

| Runtime setup | Resource | API call | Result |
| --- | --- | --- | --- |
| `app.jar + lib-v1.jar` | Present | `Greeting.greet` present | PASS, `api=hello-v1` |
| `app.jar + lib-v2.jar` | Present | `greet` missing in v2 | `NoSuchMethodError` |
| `app.jar` only | Present | `Greeting` missing | `NoClassDefFoundError` |
| `app-no-resource.jar + lib-v1.jar` | Missing | Not reached | App's `IllegalStateException` |
| `lib-v1.jar` only with main `ApiProbe` | No main class | Never reaches app | Launcher cannot find main |

**Errors can surface late.** The JVM may defer resolving a method/class reference until that code path executes. To verify APIs, tests must **actually invoke the endpoints/methods to be guaranteed** rather than checking `java -version`, starting a container, or running a shallow health check.

## 8. Checking binary APIs with `javap` and dependencies with `jdeps`

### `javap`: see which members a class actually has

~~~bash
javap -p -s -classpath lib-v1.jar demo.lib.Greeting
javap -p -s -classpath lib-v2.jar demo.lib.Greeting
~~~

Both versions share the binary name `demo.lib.Greeting`, yet signatures differ:

~~~text
v1:
  public static java.lang.String greet();
  descriptor: ()Ljava/lang/String;

v2:
  public static java.lang.String salute();
  descriptor: ()Ljava/lang/String;
~~~

Check **name + parameter types + return type in the bytecode descriptor**, plus static/instance kind and access level. `javap -s` prints descriptors; `-p` prints non-public members too for diagnostics. **`NoSuchMethodError`** occurs when the referenced method descriptor is absent from the runtime class. Changing a field/method from static to instance or changing class/interface shape can trigger **`IncompatibleClassChangeError`** instead of just `NoSuchMethodError`.

### `jdeps`: find missing class-level dependencies

~~~bash
jdeps --missing-deps app.jar
~~~

**Verified result, shortened:**

~~~text
app.jar -> not found
demo.app.ApiProbe -> demo.lib.Greeting   not found
~~~

This output indicates `app.jar` references `demo.lib.Greeting`, which **`jdeps` could not find in the modules/classpath given to it**. When supplying v1 properly:

~~~bash
jdeps --class-path lib-v1.jar app.jar
~~~

`jdeps` analyzes dependencies at the class/module level, yet **is not a full binary compatibility checker or detector of all reflection/resource paths**. If v2 supplies `Greeting.class` with the same name, `jdeps` may report no missing classes even though `greet()` vanished. You need **`javap` or an appropriate binary compatibility checker**, and above all a **runtime smoke test**.

### Checking bytecode version

~~~bash
javap -verbose -classpath app.jar demo.app.ApiProbe
java -version
~~~

In `javap -verbose` output, Java 11 class files have **`major version: 55`**. If you build on JDK 21 and forget `--release 11`, the classfile target may be newer than the target runtime. `UnsupportedClassVersionError` means the JVM does not support the loaded class file version — **not fixed by renaming Java source packages**. Build with `--release 11` when Java 11 is the runtime contract, and run tests on the **lowest supported runtime**.

### Seeing where classes are loaded from

You can enable Unified Logging:

~~~bash
java -Xlog:class+load=info:file=class-load.log:uptime,level,tags \
  -cp 'app.jar:lib-v2.jar' demo.app.ApiProbe
~~~

`class-load.log` helps pinpoint which JAR/module loaded a class in a given environment. Check **classpath order**, duplicate JARs, plugins/custom classloaders, and fat-JAR relocations. Class logs can be large and reveal internal layout; enable only during authorized diagnostics with a cleanup policy.

**Do not treat identical class names as identical class identity** under custom ClassLoaders: identity is defined by binary name **and defining class loader**. Classpath collisions within one loader and the same class name defined by multiple loaders are two distinct cases to separate.

## 9. Class loading vs class initialization: the first static error and subsequent ones

Some `NoClassDefFoundError` occurrences happen **not because a `.class` file is missing**, but because the class failed during static initialization.

Create **`InitProbe.java`**:

~~~java
public class InitProbe {
    static class Broken {
        static final String DATA = load();

        static String load() {
            throw new IllegalStateException("invalid config");
        }
    }

    public static void main(String[] args) {
        for (int attempt = 1; attempt <= 2; attempt++) {
            try {
                System.out.println(Broken.DATA);
            } catch (LinkageError error) {
                System.out.println("attempt" + attempt + "="
                        + error.getClass().getSimpleName());
                if (error.getCause() != null) {
                    System.out.println("cause" + attempt + "="
                            + error.getCause().getClass().getSimpleName());
                }
            }
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 11 InitProbe.java
java InitProbe
~~~

**Verified stdout on OpenJDK 21:**

~~~text
attempt1=ExceptionInInitializerError
cause1=IllegalStateException
attempt2=NoClassDefFoundError
cause2=ExceptionInInitializerError
~~~

**Explanation:**

- On the first attempt, `Broken.DATA` triggers initialization; `load()` throws `IllegalStateException`, and the JVM reports **`ExceptionInInitializerError`**.
- The class is marked as initialization-failed. Subsequent usage attempts in the same JVM yield **`NoClassDefFoundError`** with a message like "Could not initialize class", tied to `ExceptionInInitializerError`.
- Reading the **first error** reveals the config root cause. If you look only at the second `NoClassDefFoundError` log and start adding JARs, you will be fixing the wrong problem.

Catching `LinkageError` here is solely for **test illustration**. In a production server, never swallow critical initialization failures and continue serving requests as if nothing happened. Fix the root cause and restart the process per operational procedures.

## 10. Loading resources: `Class.getResourceAsStream` vs `ClassLoader.getResourceAsStream`

Given package `demo.app` and resource `demo/app/banner.txt`:

~~~java
// Relative to ApiProbe's package:
ApiProbe.class.getResourceAsStream("banner.txt");

// Absolute from classpath/module root:
ApiProbe.class.getResourceAsStream("/demo/app/banner.txt");

// ClassLoader accepts path relative to classpath root, WITHOUT leading slash:
ApiProbe.class.getClassLoader()
        .getResourceAsStream("demo/app/banner.txt");
~~~

**All three approaches found `ready` in the verified classpath fixture.**

### Crucial path rules

- `Class.getResourceAsStream("banner.txt")`: without a leading `/`, searches **relative to the class's package**.
- `Class.getResourceAsStream("/demo/app/banner.txt")`: with a leading `/`, uses an **absolute resource name**.
- `ClassLoader.getResourceAsStream("demo/app/banner.txt")`: accepts a `/`-separated path **from the root**, without a leading slash unlike `Class`.
- These methods can return **`null`** if not found/not permitted; **always check for null** before reading.
- Use **`InputStream` + UTF-8** or an appropriately encoded reader. Do not use `File`/`Paths.get(resourceUrl.toURI())` for arbitrary resources inside JARs because resource URLs can use the `jar:` scheme and are **not regular OS files**.
- Use `try-with-resources` to close streams.
- Check **case sensitivity**, `/` separators, and actual entry paths inside the JAR. Existing in the project tree is insufficient unless copied into the artifact.
- Avoid duplicate resource filenames across multiple JARs; lookup order in some configurations may not be what you expect.

### Fail-fast helper for missing resources

~~~java
static String requiredText(Class<?> owner, String relativeName)
        throws Exception {
    try (InputStream in = owner.getResourceAsStream(relativeName)) {
        if (in == null)
            throw new IllegalStateException(
                    "Required resource missing: " + relativeName);
        return new String(
                in.readAllBytes(), StandardCharsets.UTF_8);
    }
}
~~~

This is an **illustrative snippet to place inside a class with imports**; it is not a standalone runnable program. If a resource is required configuration, fail startup with a clear cause. For optional resources, handle fallbacks deliberately without hiding permission errors or corrupted schemas.

### Config file exists in `src/main/resources` yet is missing from the JAR?

Maven/Gradle normally copy resources when following standard conventions, yet custom assembly/shading/exclude rules can omit them. **Inspect the final artifact**:

~~~bash
jar --list --file app.jar
jar --list --file app.jar | grep 'demo/app/banner.txt'
~~~

Do not rely solely on files in the local source tree or IDE output. Test the **actual distributed JAR** with the same command/launcher used in production.

## 11. Named modules (JPMS): class found, resource invisible

Since Java 9 and still applicable in Java 11+, **named modules** enforce resource encapsulation. For non-`.class` resources inside a named module's package, `ClassLoader.getResourceAsStream(...)` generally finds them only if that package is **unconditionally `opens`-ed**; whereas `Class.getResourceAsStream(...)` searches within the module subject to caller-based access rules.

**This can create a seemingly baffling case:** for the same file in a module, module code reads it via `Class.getResourceAsStream` yet `ClassLoader.getResourceAsStream` returns `null`.

Example **verified with `javac --release 11` on OpenJDK 21**:

~~~text
modsrc/
  demo.resource/
    module-info.java
    demo/resource/Resources.java
    demo/resource/config.txt
~~~

### `modsrc/demo.resource/module-info.java`

~~~java
module demo.resource {
    exports demo.resource;
}
~~~

Package `demo.resource` is only `exports`-ed, **not `opens`-ed**. `exports` grants access to public types under JPMS; **it does not open non-class resources for general ClassLoader lookup**.

### `modsrc/demo.resource/demo/resource/Resources.java`

~~~java
package demo.resource;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public class Resources {
    private static String read(InputStream in) throws Exception {
        if (in == null) return "missing";
        try (InputStream stream = in) {
            return new String(
                    stream.readAllBytes(), StandardCharsets.UTF_8).trim();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("namedModule="
                + Resources.class.getModule().isNamed());
        System.out.println("classLookup="
                + read(Resources.class.getResourceAsStream("config.txt")));
        System.out.println("loaderLookup="
                + read(Resources.class.getClassLoader().getResourceAsStream(
                        "demo/resource/config.txt")));
        System.out.println("moduleLookup="
                + read(Resources.class.getModule().getResourceAsStream(
                        "demo/resource/config.txt")));
    }
}
~~~

`config.txt` contains:

~~~text
module-ready
~~~

### Compiling and running with module path

~~~bash
mkdir -p mods

javac --release 11 --module-source-path modsrc -d mods \
  modsrc/demo.resource/module-info.java \
  modsrc/demo.resource/demo/resource/Resources.java

cp modsrc/demo.resource/demo/resource/config.txt \
  mods/demo.resource/demo/resource/config.txt

java --module-path mods -m demo.resource/demo.resource.Resources
~~~

**Exact stdout from the test:**

~~~text
namedModule=true
classLookup=module-ready
loaderLookup=missing
moduleLookup=module-ready
~~~

### Accurate conclusions from the output

- The class resides in a named module and can read **its own** resource via `Class.getResourceAsStream`.
- ClassLoader resource lookup cannot see non-class resources in a package that is not unconditionally `opens`-ed, even though the file sits at the exact output path.
- `Module.getResourceAsStream` called from code inside the same module locates the resource.
- **It is not a missing file**: the same file exists and Class/Module lookups read it.

**Do not blindly add `opens` to all packages just to make `null` disappear.** If the code owns the module, use the appropriate `Class`/`Module` lookup, or design resource placement and exports/opens per legitimate needs. `opens package` enables deep reflection and module-level resource access, carrying encapsulation impacts to weigh carefully.

### Module startup differs from classpath startup

In JPMS, errors include unresolvable modules/graphs, split packages, missing `requires`, or misdeclared providers. Use:

~~~bash
java --show-module-resolution \
  --module-path mods \
  -m demo.resource/demo.resource.Resources

jar --describe-module --file some-module.jar
jdeps --module-path mods --module demo.resource
~~~

These are **diagnostic patterns**; `some-module.jar` must be replaced with an actual file. `--show-module-resolution` shows the resolved module graph; `jar --describe-module` inspects module descriptors. **ClassLoader search on the module path is not like classpath scanning**, and JPMS enforces its own reading/encapsulation rules.

## 12. `ServiceLoader`: descriptors or providers can disappear during JAR packaging

Besides config resources, a common packaging failure is an undiscovered **Service Provider Interface (SPI)**.

### On the classpath

Example interface `demo.spi.Greeter`, implementation `demo.impl.GreeterImpl`:

~~~java
// demo/spi/Greeter.java
package demo.spi;
public interface Greeter {
    String message();
}
~~~

~~~java
// demo/impl/GreeterImpl.java
package demo.impl;
import demo.spi.Greeter;

public class GreeterImpl implements Greeter {
    public String message() {
        return "service-ready";
    }
}
~~~

~~~java
// demo/cli/ServiceProbe.java
package demo.cli;
import demo.spi.Greeter;
import java.util.ServiceLoader;

public final class ServiceProbe {
    public static void main(String[] args) {
        int count = 0;
        for (Greeter provider : ServiceLoader.load(Greeter.class)) {
            count++;
            System.out.println("provider=" + provider.message());
        }
        System.out.println("providerCount=" + count);
    }
}
~~~

Place the descriptor in the JAR at **`META-INF/services/demo.spi.Greeter`**, contents:

~~~text
demo.impl.GreeterImpl
~~~

**Verified:**

- If the class, provider, **and descriptor** are in the JAR: `provider=service-ready`, `providerCount=1`.
- If the **descriptor** is omitted while the implementation class remains: `providerCount=0`. This is not a class loading error; the provider **was simply not discovered**.
- If the descriptor points to `missing.impl.DoesNotExist`: `ServiceConfigurationError: Provider missing.impl.DoesNotExist not found` when `ServiceLoader` attempts to load the provider.

**`ServiceConfigurationError` extends `Error` and is not synonymous with `LinkageError`.** Do not lump all SPI failures under `ClassNotFoundException`. Providers can also fail during instantiation/initialization or violate API contracts; inspect the cause and exact provider name.

### In named modules

JPMS favors declarations inside `module-info.java`:

~~~java
module example.services {
    uses demo.spi.Greeter;
    provides demo.spi.Greeter with demo.impl.GreeterImpl;
}
~~~

This is an **illustrative syntax snippet**, not a complete standalone sample module since source classes for the module are required. When providers reside in other modules, `uses`, `provides`, and `requires`/exports must be designed along the module graph. Do not rely on an old classpath descriptor instead of defining the module graph when running in named-module mode.

**After shading/fat-JAR builds:** multiple JARs may contain `META-INF/services/*`. A misconfigured merge tool can keep only the last provider's descriptor, drop other providers, or fail to rewrite class names after relocation. Inspect the **final JAR** and actually call `ServiceLoader.load` in integration tests.

## 13. Diagnostic tools: in what order should they be used?

### Step 1 — capture the exact execution environment

Record the **full command** (`java`, `-cp`/`-jar`/`-m`, JVM flags), working directory, JDK vendor/build, OS/architecture, environment/container image, artifact SHA-256, and dependency lockfile. Never log passwords/tokens present in JVM command lines or environment variables.

~~~bash
java -version
java --list-modules
~~~

`java --list-modules` reveals modules available in the current runtime; in custom `jlink` images, needed modules may have been omitted. An application compiled on a full JDK is not guaranteed to run on a stripped runtime image if a required module is absent.

### Step 2 — verify the artifact

~~~bash
jar --list --file app.jar
jar --list --file lib-v1.jar
javap -p -s -classpath lib-v1.jar demo.lib.Greeting
~~~

Verify main class, `META-INF/MANIFEST.MF`, resource entries, service descriptors, and API classes/methods/fields. Never infer from filenames/JAR names; a v2 JAR might have been renamed "v1" or collided with another dependency.

### Step 3 — analyze dependencies

~~~bash
jdeps --missing-deps app.jar
jdeps --class-path lib-v1.jar app.jar
~~~

`jdeps` detects static class/module references, yet **cannot know every class name built via string reflection**, resource paths, or providers emerging only at runtime. If `jdeps` looks clean yet `ServiceLoader` fails, continue inspecting descriptors and class initialization.

### Step 4 — trace class loading and API linkage

~~~bash
java -Xlog:class+load=info:file=classes.log:uptime,level,tags \
  -cp 'app.jar:lib-v1.jar' demo.app.ApiProbe
~~~

If `NoSuchMethodError` occurs, compare the **runtime class origin and signature** using `javap -s`. If `NoClassDefFoundError` occurs, inspect the initial cause and distinguishing error messages like `Could not initialize class`.

### Step 5 — run resource/SPI checks using the exact deployment launcher

Read a **required config** via the proper `Class`/`ClassLoader` path; fail clearly with the path if null. Call `ServiceLoader.load(...).iterator()` and assert at least one provider when required. Run after shading, packaging, and against the final artifact — not just from the IDE.

### Step 6 — verify on the lowest supported runtime

If the module targets Java 11:

~~~bash
javac --release 11 -d build/app src-app/demo/app/ApiProbe.java
~~~

This command needs `-cp build/v1` as in section 6 because the client has an external API dependency; this is an **incomplete compile-dependency sample**. Real build configurations must always provide complete compile dependencies alongside `--release 11`, and then **run integration tests on Java 11** if Java 11 is in the support matrix.

`javac --release 11` checks compilation APIs and target bytecode, **without replacing tests on the real runtime**. Native libraries, module resolution, class loaders, metadata, and version skew may fail only at runtime.

## 14. What cases should automated tests cover?

| Test case | PASS condition | Error to catch |
| --- | --- | --- |
| Main class on runtime classpath | Process exit code 0 | Wrong classpath/main |
| Executable JAR | `java -jar` and dependencies valid | Wrong manifest/main/Class-Path |
| Named module | `java -m` resolves graph cleanly | Missing module/`requires`/split packages |
| Expected API v1 | Real method/field calls succeed | `NoSuchMethodError`/`NoSuchFieldError` |
| Incompatible API v2 | Negative test fails as expected | Test suite misses binary break |
| Runtime missing dependency | Detects `NoClassDefFoundError` | Silent missing dependency |
| Required resource | UTF-8 content loads from **final JAR** | Excluded resource/wrong path |
| Intentionally omitted resource | Fails fast with clear message | Vague NPE or silent fallback |
| Service descriptor | `ServiceLoader` finds right providers | SPI metadata lost after shading |
| Broken provider | Test catches `ServiceConfigurationError` | Unverified provider |
| Static initializer failure | Captures original exception chain | Seeing only subsequent `NoClassDefFoundError` |
| Java 11 bytecode | `major version 55` for target 11 | `UnsupportedClassVersionError` |
| Custom runtime image | Needed modules present in image | Startup/module resolution failure |
| Real launcher/container | Same classpath/module path/user/workdir | Works in IDE, fails in deployment |

**Never intentionally break production to "test".** Run these negative cases in build/CI/staging using JARs intentionally stripped of resources or given mismatched APIs. Pipelines must assert process exit status and expected error kinds; avoid matching brittle stderr text across all JDK vendors/versions.

### Minimal smoke test proposal

1. Verify JAR entries and manifest in the final artifact.
2. Boot using the **exact production command** inside the corresponding container image.
3. Load **required configuration** and perform a real call to a critical API.
4. Discover **mandatory SPI providers** and check name/type/version.
5. Run health/functional checks ensuring core endpoints return accurate output.
6. If using the module path, verify module resolution and Class/Module resource access.
7. Fail the build/deploy on missing resources/dependencies or runtime linkage errors.
8. Log sufficient exception cause chains for investigation without leaking secrets or customer data.

**A `200 OK` on a shallow health endpoint does not prove** database drivers, crypto providers, serialization adapters, or rarely used API paths will avoid binary compatibility errors later. Exercise critical business flows in staging to trigger loading/initialization early.

## 15. Misconceptions that lengthen debugging time

| Misconception | Reality |
| --- | --- |
| "Compile succeeded means it can deploy." | Runtime dependencies and resources can differ from compile paths. |
| "Class name is in the JAR so the method must exist." | v1/v2 classes sharing a binary name can have different descriptors. |
| "`NoClassDefFoundError` always means a missing file." | It may mean a prior class initialization failed. |
| "`ClassNotFoundException` and `NoClassDefFoundError` are identical." | Checked dynamic lookup differs from `LinkageError` when the JVM resolves a compiled reference. |
| "`java -jar` still uses `-cp` like main-class mode." | `-jar` uses JAR manifest/distribution semantics and ignores external classpath settings. |
| "File is in the project so `getResourceAsStream` will find it." | The build must package the resource into the right JAR/runtime view. |
| "`Class.getResourceAsStream` behaves identically with and without a slash." | Package-relative lookup differs from absolute names. |
| "`ClassLoader.getResourceAsStream` accepts a leading slash." | `ClassLoader` uses root-relative names without a leading slash. |
| "Module exports make resources public." | JPMS resource encapsulation/`opens` follows separate rules. |
| "No provider found means the implementation code is missing." | `META-INF/services`/module `provides` may be missing or wrong. |
| "Clean `jdeps` means all reflection/resources are covered." | `jdeps` misses dynamic strings and runtime service lookups. |
| "Turning on `-Xlog:class+load` and sharing logs publicly is fine." | Logs can expose internal structure; require access control/cleanup. |
| "Adding `--add-opens` to every package fixes all startup errors." | It does not fix classpaths, binary ABI, missing resources, or module graphs, and weakens encapsulation. |
| "Swallowing every `LinkageError` keeps the server alive." | Masks incompatible artifacts/runtimes, causing unpredictable failures. |
| "Shading just renames file paths." | Bytecode references, service descriptors, and resource relocations must all be updated consistently. |

## 16. Checklist for verifying APIs/packages on Java 11+

- [ ] Use the exact same **source commit and artifact checksum** for testing and deployment.
- [ ] Compile with `--release 11` when Java 11 is the baseline; test on the lowest supported runtime.
- [ ] Classpath, module path, and launcher `-cp/-jar/-m` match the deployment model.
- [ ] JAR includes main class and proper manifest entries when running `-jar`.
- [ ] API classes reside in the right runtime JAR; no dangerous version skew or duplicate classes.
- [ ] Inspect **method/field descriptors** with `javap`, not just `.class` presence.
- [ ] `jdeps --missing-deps` reports no static missing dependencies; dynamic references tested separately.
- [ ] Critical APIs are actually **invoked in integration tests**, not just loading `main`.
- [ ] Static initializers reading config/initializing dependencies have proper error handling and cause logging.
- [ ] Required resources sit inside the final JAR with right path/case/encoding and fail fast if missing.
- [ ] `Class.getResourceAsStream`/`ClassLoader`/`Module` follow exact resource lookup semantics.
- [ ] Named modules have proper module graph, `requires`/`uses`/`provides`, and resource access permissions.
- [ ] `META-INF/services` properly merged/relocated when creating fat JARs.
- [ ] Smoke tests run inside a container/runtime equivalent to production.
- [ ] Use `-Xlog:class+load` selectively when debugging, keeping logs free of sensitive leaks.
- [ ] Avoid workarounds opening all packages or ignoring `LinkageError` to hide binary breaks.
- [ ] Negative tests for missing classes/resources/APIs/providers run **in CI/staging**, never impacting production.

**Conclusion:** Java 11+ API verification must pass three layers: **the launcher finds the entry point**, **the JVM links the binary API**, and **the class/module loader locates required resources and providers**. Inspect the **final artifact** directly with `jar`, `javap`, `jdeps`, runtime smoke tests, and resource checks. **Startup**, **linkage**, and **resource loading** errors can show similar symptoms yet need distinct checks; accurate classification fixes the root cause instead of blindly tweaking JVM flags or dependency versions.

## Official and current documentation

- [Oracle Java SE 11 — java launcher](https://docs.oracle.com/en/java/javase/11/tools/java.html): `-cp`, `-jar`, `-m`, and entry point selection.
- [Java SE 11 JVMS `5 — Loading, Linking, Initializing](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html): timing and errors of class loading/linking/initialization.
- [Oracle Java SE 11 — LinkageError](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/LinkageError.html): binary incompatibility error hierarchy.
- [Oracle Java SE 11 — NoClassDefFoundError](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/NoClassDefFoundError.html): missing definition when needed by JVM/class loader.
- [Oracle Java SE 11 — ExceptionInInitializerError](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/ExceptionInInitializerError.html): failed static initializer and cause.
- [Oracle Java SE 11 — Class](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Class.html): `getResourceAsStream` and class-scoped lookup.
- [Oracle Java SE 11 — ClassLoader](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/ClassLoader.html): class/resource lookup and path naming.
- [Oracle Java SE 11 — Module](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Module.html): `getResourceAsStream` and JPMS resource encapsulation.
- [Oracle Java SE 11 — ServiceLoader](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/ServiceLoader.html): provider discovery via descriptors/modules.
- [Oracle Java SE 11 — JAR File Specification](https://docs.oracle.com/en/java/javase/11/docs/specs/jar/jar.html): manifest `Main-Class`/`Class-Path`, resource/JAR structure.
- [Oracle Java SE 11 — jdeps](https://docs.oracle.com/en/java/javase/11/tools/jdeps.html): static dependency analysis.
- [Oracle Java SE 11 — javap](https://docs.oracle.com/en/java/javase/11/tools/javap.html): signatures/descriptors/bytecode inspection.
- [Oracle Java SE 11 — jar](https://docs.oracle.com/en/java/javase/11/tools/jar.html): `--list`/`--create`/`--describe-module`.
- [Oracle Java SE 25 — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): module resource encapsulation still applies.
- [Oracle Java SE 25 — ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): SPI remains a supported API.
- [Oracle Java SE 25 — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): behavior of classpath, JARs, and modules in current JDKs.

This lesson uses only **currently applicable Java 11+ knowledge**. Three verification groups were executed on OpenJDK 21 with `javac --release 11`: executable JAR with API v1/v2 and missing resource, static initialization failure, and JPMS resource visibility; plus ServiceLoader tests with valid/missing/invalid descriptors. Error excerpts in the lesson were shortened where helpful for readability, while stdout from passing programs reflects actual observed test output.
